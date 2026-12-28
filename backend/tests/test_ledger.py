from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import database as db
from app.errors import ConflictError
from app.inputs import LedgerEntryInput
from app.main import create_app
from app.storage_service import DatabasePlanningService

KST = ZoneInfo("Asia/Seoul")
BEFORE = datetime(2026, 12, 24, 23, 50, tzinfo=KST)
PAYDAY = datetime(2026, 12, 25, 0, 5, tzinfo=KST)
NOW = datetime(2026, 12, 26, 21, 30, tzinfo=KST)
PROMPT = "가계부 쓰기"


def prompts(service):
    return [item for item in service.list_today_items() if item["title"] == PROMPT]


def test_entries_default_to_today_and_list_newest_first(tmp_path):
    database = db.Database(tmp_path / "ledger.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        salary = service.save_ledger_entry(LedgerEntryInput(
            entry_date=date(2026, 12, 25), entry_type="INCOME", place="월급", amount=3_000_000))
        lunch = service.save_ledger_entry(LedgerEntryInput(
            entry_type="EXPENSE", place="  점심 김치찌개  ", amount=9000, necessity="ESSENTIAL"))
        assert lunch["entry_date"] == "2026-12-26"
        assert (lunch["place"], lunch["amount"], lunch["necessity"]) == ("점심 김치찌개", 9000, "ESSENTIAL")
        assert salary["necessity"] is None
        assert [item["id"] for item in service.list_ledger_entries()] == [lunch["id"], salary["id"]]

        saving = service.save_ledger_entry(LedgerEntryInput(
            entry_date=date(2026, 12, 25), entry_type="SAVING", place="적금", amount=500_000))
        assert (saving["entry_type"], saving["necessity"]) == ("SAVING", None)
        service.delete_ledger_entry(saving["id"])

        edited = service.save_ledger_entry(LedgerEntryInput(
            entry_type="EXPENSE", place="점심", amount=12000, necessity="FLEXIBLE"), lunch["id"])
        assert (edited["entry_date"], edited["amount"], edited["necessity"]) == ("2026-12-26", 12000, "FLEXIBLE")
        assert edited["created_at"] == lunch["created_at"]

        service.delete_ledger_entry(lunch["id"])
        assert [item["id"] for item in service.list_ledger_entries()] == [salary["id"]]
    finally:
        database.close()


def test_expense_needs_a_level_and_income_must_not_have_one():
    with pytest.raises(ValidationError):
        LedgerEntryInput(entry_type="EXPENSE", place="택시", amount=15000)
    with pytest.raises(ValidationError):
        LedgerEntryInput(entry_type="INCOME", place="월급", amount=100, necessity="ESSENTIAL")
    with pytest.raises(ValidationError):
        LedgerEntryInput(entry_type="SAVING", place="주식", amount=100, necessity="FLEXIBLE")
    with pytest.raises(ValidationError):
        LedgerEntryInput(entry_type="TRANSFER", place="이체", amount=100)
    with pytest.raises(ValidationError):
        LedgerEntryInput(entry_type="RESISTED", place="운동화", amount=100, necessity="AVOIDABLE")
    with pytest.raises(ValidationError):
        LedgerEntryInput(entry_type="EXPENSE", place="택시", amount=0, necessity="AVOIDABLE")
    with pytest.raises(ValidationError):
        LedgerEntryInput(entry_type="EXPENSE", place="택시", amount=1500.5, necessity="AVOIDABLE")


def test_daily_prompt_opens_on_the_start_date_and_completes_only_explicitly(tmp_path, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_LEDGER_PROMPT", True)
    database = db.Database(tmp_path / "ledger-prompt.db")
    try:
        early = DatabasePlanningService(database, now=BEFORE)
        assert early.get_ledger_settings() == {"start_date": "2026-12-25", "active": False}
        assert prompts(early) == []
        with pytest.raises(ConflictError):
            early.set_ledger_today_status(True)

        service = DatabasePlanningService(database, now=PAYDAY)
        assert service.get_ledger_settings()["active"] is True
        prompt = prompts(service)[0]
        assert prompt["status"] == "TODO" and prompt["recurrence_id"] is None

        # Writing entries alone does not finish the day.
        service.save_ledger_entry(LedgerEntryInput(entry_type="INCOME", place="월급", amount=3_000_000))
        assert prompts(service)[0]["status"] == "TODO"

        done = service.set_ledger_today_status(True)
        assert done["id"] == prompt["id"] and done["status"] == "COMPLETED"
        assert prompts(service)[0]["status"] == "COMPLETED"

        reopened = service.set_ledger_today_status(False)
        assert reopened["status"] == "TODO" and reopened["completion_count"] == 0
        assert len(prompts(service)) == 1
    finally:
        database.close()


def test_start_date_can_be_moved_for_a_preview(tmp_path, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_LEDGER_PROMPT", True)
    monkeypatch.setenv("LEDGER_START_DATE", "2026-12-01")
    database = db.Database(tmp_path / "ledger-preview.db")
    try:
        service = DatabasePlanningService(database, now=datetime(2026, 12, 3, 9, 0, tzinfo=KST))
        assert service.get_ledger_settings() == {"start_date": "2026-12-01", "active": True}
        assert len(prompts(service)) == 1
        monkeypatch.setenv("LEDGER_START_DATE", "not-a-date")
        assert service.get_ledger_settings()["start_date"] == "2026-12-25"
    finally:
        database.close()


def test_ledger_api_validates_and_persists(tmp_path, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_LEDGER_PROMPT", True)
    app = create_app(tmp_path / "ledger-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.get("/api/ledger/settings").json() == {"start_date": "2026-12-25", "active": True}
        assert client.get("/api/ledger").json() == []
        expense = {"entry_type": "EXPENSE", "place": "편의점", "amount": 4800, "necessity": "AVOIDABLE"}
        assert client.post("/api/ledger", json={**expense, "necessity": None}).status_code == 422
        assert client.post("/api/ledger", json={**expense, "amount": -1}).status_code == 422
        assert client.post("/api/ledger", json={**expense, "amount": "4800"}).status_code == 422
        assert client.post("/api/ledger", json={**expense, "place": "   "}).status_code == 422
        assert client.post("/api/ledger", json={**expense, "necessity": "MAYBE"}).status_code == 422
        created = client.post("/api/ledger", json=expense)
        assert created.status_code == 201
        entry = created.json()
        assert entry["entry_date"] == "2026-12-26"
        updated = client.put(f"/api/ledger/{entry['id']}", json={
            "entry_date": "2026-12-25", "entry_type": "INCOME", "place": "중고 판매", "amount": 30000, "necessity": None})
        assert updated.status_code == 200
        assert (updated.json()["entry_type"], updated.json()["necessity"]) == ("INCOME", None)

        assert client.put("/api/ledger/today/status", json={"completed": "yes"}).status_code == 422
        finished = client.put("/api/ledger/today/status", json={"completed": True})
        assert finished.status_code == 200 and finished.json()["status"] == "COMPLETED"
        today = [item for item in client.get("/api/today-items").json() if item["title"] == PROMPT]
        assert len(today) == 1 and today[0]["status"] == "COMPLETED"

        assert client.delete(f"/api/ledger/{entry['id']}").status_code == 204
        assert client.delete(f"/api/ledger/{entry['id']}").status_code == 404


def test_ledger_status_is_refused_before_the_start_date(tmp_path, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_LEDGER_PROMPT", True)
    app = create_app(tmp_path / "ledger-early.db", now=BEFORE)
    with TestClient(app) as client:
        assert client.get("/api/ledger/settings").json()["active"] is False
        assert client.put("/api/ledger/today/status", json={"completed": True}).status_code == 409
        assert [item for item in client.get("/api/today-items").json() if item["title"] == PROMPT] == []


def test_asset_snapshots_keep_one_total_per_date(tmp_path):
    from app.inputs import AssetSnapshotInput
    database = db.Database(tmp_path / "assets.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        november = service.save_asset_snapshot(AssetSnapshotInput(
            snapshot_date=date(2026, 11, 25), amount=48_000_000))
        december = service.save_asset_snapshot(AssetSnapshotInput(
            snapshot_date=date(2026, 12, 25), amount=50_500_000))
        replaced = service.save_asset_snapshot(AssetSnapshotInput(
            snapshot_date=date(2026, 12, 25), amount=3_200_000_000))
        assert replaced["id"] == december["id"] and replaced["amount"] == 3_200_000_000
        assert replaced["created_at"] == december["created_at"]
        assert [(item["snapshot_date"], item["amount"]) for item in service.list_asset_snapshots()] == [
            ("2026-11-25", 48_000_000), ("2026-12-25", 3_200_000_000)]

        with pytest.raises(ConflictError):
            service.save_asset_snapshot(AssetSnapshotInput(snapshot_date=date(2027, 1, 25), amount=1))
        with pytest.raises(ValidationError):
            AssetSnapshotInput(snapshot_date=date(2026, 12, 25), amount=-1)
        service.delete_asset_snapshot(november["id"])
        assert len(service.list_asset_snapshots()) == 1
    finally:
        database.close()


def test_travel_fund_is_kept_next_to_the_total(tmp_path):
    from app.inputs import AssetSnapshotInput
    database = db.Database(tmp_path / "travel.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        plain = service.save_asset_snapshot(AssetSnapshotInput(
            snapshot_date=date(2026, 11, 25), amount=48_000_000))
        assert plain["travel_amount"] == 0
        saved = service.save_asset_snapshot(AssetSnapshotInput(
            snapshot_date=date(2026, 12, 25), amount=50_000_000, travel_amount=1_200_000))
        assert (saved["amount"], saved["travel_amount"]) == (50_000_000, 1_200_000)
        again = service.save_asset_snapshot(AssetSnapshotInput(
            snapshot_date=date(2026, 12, 25), amount=50_000_000, travel_amount=1_500_000))
        assert again["id"] == saved["id"] and again["travel_amount"] == 1_500_000
        assert [item["travel_amount"] for item in service.list_asset_snapshots()] == [0, 1_500_000]
        for bad in (-1, 1_000_000_000_001, "1000"):
            with pytest.raises(ValidationError):
                AssetSnapshotInput(snapshot_date=date(2026, 12, 25), amount=1, travel_amount=bad)
    finally:
        database.close()


def test_older_asset_table_gains_the_travel_column_and_keeps_rows(tmp_path):
    import sqlite3
    from app.inputs import AssetSnapshotInput
    path = tmp_path / "old-assets.db"
    connection = sqlite3.connect(path)
    connection.executescript("""
        CREATE TABLE asset_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT, snapshot_date DATE NOT NULL UNIQUE,
            amount BIGINT NOT NULL, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL,
            CHECK (amount >= 0 AND amount <= 1000000000000));
        INSERT INTO asset_snapshots (snapshot_date, amount, created_at, updated_at)
        VALUES ('2026-11-25', 48000000, '2026-11-25 00:00:00', '2026-11-25 00:00:00');
    """)
    connection.commit()
    connection.close()
    database = db.Database(path)
    try:
        service = DatabasePlanningService(database, now=NOW)
        assert [(item["amount"], item["travel_amount"]) for item in service.list_asset_snapshots()] == [
            (48_000_000, 0)]
        service.save_asset_snapshot(AssetSnapshotInput(
            snapshot_date=date(2026, 11, 25), amount=48_000_000, travel_amount=300_000))
        assert service.list_asset_snapshots()[0]["travel_amount"] == 300_000
    finally:
        database.close()
    # Opening the migrated file again must not try to add the column twice.
    db.Database(path).close()


def test_payday_asset_prompt_completes_when_the_total_is_saved(tmp_path, monkeypatch):
    from app.inputs import AssetSnapshotInput
    monkeypatch.setattr("app.storage_service.DAILY_LEDGER_PROMPT", True)
    database = db.Database(tmp_path / "assets-prompt.db")
    try:
        def asset_prompts(target):
            return [item for item in target.list_today_items() if item["title"] == "자산 기록"]

        ordinary = DatabasePlanningService(database, now=NOW)  # the 26th
        assert asset_prompts(ordinary) == []

        service = DatabasePlanningService(database, now=PAYDAY)
        assert [item["status"] for item in asset_prompts(service)] == ["TODO"]
        saved = service.save_asset_snapshot(AssetSnapshotInput(snapshot_date=date(2026, 12, 25), amount=50_000_000))
        assert [item["status"] for item in asset_prompts(service)] == ["COMPLETED"]
        service.delete_asset_snapshot(saved["id"])
        assert [item["status"] for item in asset_prompts(service)] == ["TODO"]
    finally:
        database.close()


def test_asset_api(tmp_path):
    app = create_app(tmp_path / "assets-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.get("/api/ledger/assets").json() == []
        body = {"snapshot_date": "2026-12-25", "amount": 50_000_000}
        assert client.put("/api/ledger/assets", json={**body, "amount": "50000000"}).status_code == 422
        assert client.put("/api/ledger/assets", json={**body, "snapshot_date": "2027-01-25"}).status_code == 409
        saved = client.put("/api/ledger/assets", json=body)
        assert saved.status_code == 200 and saved.json()["amount"] == 50_000_000
        assert saved.json()["travel_amount"] == 0
        assert client.put("/api/ledger/assets", json={**body, "travel_amount": "1"}).status_code == 422
        again = client.put("/api/ledger/assets", json={**body, "amount": 51_000_000, "travel_amount": 800_000})
        assert again.json()["travel_amount"] == 800_000
        assert again.json()["id"] == saved.json()["id"]
        assert [item["amount"] for item in client.get("/api/ledger/assets").json()] == [51_000_000]
        assert client.delete(f"/api/ledger/assets/{saved.json()['id']}").status_code == 204
        assert client.delete(f"/api/ledger/assets/{saved.json()['id']}").status_code == 404


def test_resisted_purchases_are_stored_without_a_level(tmp_path):
    database = db.Database(tmp_path / "resisted.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        skipped = service.save_ledger_entry(LedgerEntryInput(
            entry_type="RESISTED", place="  새 운동화  ", amount=129_000))
        assert (skipped["entry_type"], skipped["place"], skipped["amount"], skipped["necessity"]) == (
            "RESISTED", "새 운동화", 129_000, None)
        assert skipped["entry_date"] == "2026-12-26"
        edited = service.save_ledger_entry(LedgerEntryInput(
            entry_type="EXPENSE", place="새 운동화", amount=129_000, necessity="AVOIDABLE"), skipped["id"])
        assert (edited["id"], edited["entry_type"]) == (skipped["id"], "EXPENSE")
    finally:
        database.close()


def test_goal_year_follows_the_ledger_start_day(monkeypatch):
    from app.storage_service import ledger_goal_period
    first = (date(2026, 12, 25), date(2027, 12, 24))
    assert ledger_goal_period(date(2026, 12, 13)) == first  # before the ledger opens
    assert ledger_goal_period(date(2026, 12, 25)) == first
    assert ledger_goal_period(date(2027, 12, 24)) == first
    assert ledger_goal_period(date(2027, 12, 25)) == (date(2027, 12, 25), date(2028, 12, 24))
    assert ledger_goal_period(date(2029, 3, 1)) == (date(2028, 12, 25), date(2029, 12, 24))
    monkeypatch.setenv("LEDGER_START_DATE", "2028-02-29")
    assert ledger_goal_period(date(2029, 6, 1)) == (date(2029, 2, 28), date(2030, 2, 27))


def test_goal_is_empty_until_set_and_is_replaced(tmp_path):
    from app.inputs import LedgerGoalInput
    database = db.Database(tmp_path / "goal.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        assert service.get_ledger_goal() == {
            "target_amount": None, "period_start": "2026-12-25", "period_end": "2027-12-24"}
        assert service.save_ledger_goal(LedgerGoalInput(target_amount=3_000_000))["target_amount"] == 3_000_000
        assert service.save_ledger_goal(LedgerGoalInput(target_amount=5_000_000_000))["target_amount"] == 5_000_000_000
        assert service.get_ledger_goal()["target_amount"] == 5_000_000_000
        for wrong in (0, -1, 1_000_000_000_001, 1000.5):
            with pytest.raises(ValidationError):
                LedgerGoalInput(target_amount=wrong)
    finally:
        database.close()


def test_goal_api(tmp_path):
    app = create_app(tmp_path / "goal-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.get("/api/ledger/goal").json() == {
            "target_amount": None, "period_start": "2026-12-25", "period_end": "2027-12-24"}
        assert client.put("/api/ledger/goal", json={"target_amount": "3000000"}).status_code == 422
        assert client.put("/api/ledger/goal", json={"target_amount": 0}).status_code == 422
        saved = client.put("/api/ledger/goal", json={"target_amount": 3_000_000})
        assert saved.status_code == 200 and saved.json()["target_amount"] == 3_000_000
        assert client.get("/api/ledger/goal").json()["target_amount"] == 3_000_000
        skipped = client.post("/api/ledger", json={"entry_type": "RESISTED", "place": "배달 야식", "amount": 23_000})
        assert skipped.status_code == 201 and skipped.json()["necessity"] is None
        assert client.post("/api/ledger", json={
            "entry_type": "RESISTED", "place": "배달 야식", "amount": 23_000, "necessity": "AVOIDABLE"}).status_code == 422


def test_older_type_check_is_widened_and_keeps_rows(tmp_path):
    import sqlite3
    path = tmp_path / "ledger-old.db"
    database = db.Database(path)
    service = DatabasePlanningService(database, now=NOW)
    kept = [service.save_ledger_entry(LedgerEntryInput(entry_type="INCOME", place="월급", amount=3_000_000)),
            service.save_ledger_entry(LedgerEntryInput(entry_type="SAVING", place="적금", amount=500_000))]
    removed = service.save_ledger_entry(LedgerEntryInput(entry_type="INCOME", place="지울 기록", amount=1))
    service.delete_ledger_entry(removed["id"])
    database.close()

    # Put back the table exactly as the 2026-12-10 release created it.
    connection = sqlite3.connect(path)
    connection.execute("DROP INDEX ix_ledger_entries_entry_date")
    connection.execute("ALTER TABLE ledger_entries RENAME TO ledger_entries_new")
    connection.execute("""CREATE TABLE ledger_entries (
        id INTEGER NOT NULL, entry_date DATE NOT NULL, entry_type VARCHAR(10) NOT NULL,
        place VARCHAR(120) NOT NULL, amount INTEGER NOT NULL, necessity VARCHAR(12),
        created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL,
        PRIMARY KEY (id AUTOINCREMENT),
        CHECK (entry_type IN ('EXPENSE', 'INCOME', 'SAVING')),
        CHECK (amount > 0 AND amount <= 1000000000),
        CHECK (necessity IS NULL OR necessity IN ('ESSENTIAL', 'FLEXIBLE', 'AVOIDABLE'))
    )""")
    # That release had no category column, so the rebuild also has to cope with adding it first.
    old_columns = "id, entry_date, entry_type, place, amount, necessity, created_at, updated_at"
    connection.execute(f"INSERT INTO ledger_entries ({old_columns}) SELECT {old_columns} FROM ledger_entries_new")
    connection.execute("DROP TABLE ledger_entries_new")
    connection.execute("CREATE INDEX ix_ledger_entries_entry_date ON ledger_entries (entry_date)")
    connection.execute("UPDATE sqlite_sequence SET seq = ? WHERE name = 'ledger_entries'", (removed["id"],))
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("INSERT INTO ledger_entries (entry_date, entry_type, place, amount, created_at, updated_at) "
                           "VALUES ('2026-12-26', 'RESISTED', 'x', 1, '2026-12-26', '2026-12-26')")
    connection.commit()
    connection.close()

    reopened = db.Database(path)
    try:
        service = DatabasePlanningService(reopened, now=NOW)
        assert sorted(service.list_ledger_entries(), key=lambda item: item["id"]) == kept
        skipped = service.save_ledger_entry(LedgerEntryInput(entry_type="RESISTED", place="새 운동화", amount=129_000))
        # Ids are never reused, even for the row deleted before the rebuild.
        assert skipped["id"] == removed["id"] + 1
        bill = service.save_ledger_entry(LedgerEntryInput(entry_type="CARD_BILL", place="11월 카드값", amount=800_000))
        assert bill["id"] == skipped["id"] + 1
        with reopened.engine.connect() as check:
            names = {row[1] for row in check.exec_driver_sql("PRAGMA index_list('ledger_entries')")}
            tables = {row[0] for row in check.exec_driver_sql("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert "ix_ledger_entries_entry_date" in names and "ledger_entries_previous" not in tables
    finally:
        reopened.close()

    again = db.Database(path)  # a second start finds nothing left to migrate
    try:
        assert len(DatabasePlanningService(again, now=NOW).list_ledger_entries()) == 4
    finally:
        again.close()


def test_postgresql_type_check_is_replaced_by_name(monkeypatch):
    from types import SimpleNamespace
    statements = []

    class Connection:
        dialect = SimpleNamespace(identifier_preparer=SimpleNamespace(quote=lambda name: f'"{name}"'))

        def __enter__(self):
            return self

        def __exit__(self, *error):
            return False

        def exec_driver_sql(self, statement):
            statements.append(statement)

    reflected = [
        {"name": "ledger_entries_entry_type_check", "sqltext":
            "entry_type::text = ANY (ARRAY['EXPENSE'::character varying, 'INCOME'::character varying, "
            "'SAVING'::character varying]::text[])"},
        {"name": "ledger_entries_amount_check", "sqltext": "amount > 0 AND amount <= 1000000000"},
        {"name": "ledger_entries_necessity_check", "sqltext": "necessity IS NULL OR necessity::text = ANY (...)"},
    ]
    database = object.__new__(db.Database)
    database.engine = SimpleNamespace(begin=Connection)
    database.is_sqlite = False
    monkeypatch.setattr(db, "inspect", lambda engine: SimpleNamespace(
        get_table_names=lambda: ["ledger_entries"], get_check_constraints=lambda table: reflected))
    database._migrate_ledger_entry_types()
    assert statements == [
        'ALTER TABLE ledger_entries DROP CONSTRAINT "ledger_entries_entry_type_check"',
        "ALTER TABLE ledger_entries ADD CONSTRAINT ck_ledger_entries_entry_type "
        "CHECK (entry_type IN ('EXPENSE', 'INCOME', 'SAVING', 'RESISTED', 'CARD_BILL'))"]

    statements.clear()  # the 2026-12-13 check knows RESISTED but not CARD_BILL: replaced again
    reflected[0] = {"name": "ck_ledger_entries_entry_type", "sqltext":
                    "entry_type::text = ANY (ARRAY['EXPENSE', 'INCOME', 'SAVING', 'RESISTED']::text[])"}
    database._migrate_ledger_entry_types()
    assert statements == [
        'ALTER TABLE ledger_entries DROP CONSTRAINT "ck_ledger_entries_entry_type"',
        "ALTER TABLE ledger_entries ADD CONSTRAINT ck_ledger_entries_entry_type "
        "CHECK (entry_type IN ('EXPENSE', 'INCOME', 'SAVING', 'RESISTED', 'CARD_BILL'))"]

    statements.clear()  # already widened: nothing to do
    reflected[0] = {"name": "ck_ledger_entries_entry_type", "sqltext":
                    "entry_type::text = ANY (ARRAY['EXPENSE', 'INCOME', 'SAVING', 'RESISTED', 'CARD_BILL']::text[])"}
    database._migrate_ledger_entry_types()
    assert statements == []


def test_card_bill_is_stored_without_a_necessity_or_category(tmp_path):
    database = db.Database(tmp_path / "ledger-card.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        bill = service.save_ledger_entry(LedgerEntryInput(
            entry_type="CARD_BILL", place="  11월 사용분 카드값  ", amount=850_000))
        assert (bill["entry_type"], bill["place"], bill["amount"], bill["necessity"], bill["category"]) == (
            "CARD_BILL", "11월 사용분 카드값", 850_000, None, None)
        # It can be turned into an ordinary expense later, and back.
        expense = service.save_ledger_entry(LedgerEntryInput(
            entry_type="EXPENSE", place="카드값", amount=850_000, necessity="ESSENTIAL", category="ETC"), bill["id"])
        assert (expense["id"], expense["entry_type"]) == (bill["id"], "EXPENSE")
    finally:
        database.close()
    for extra in ({"necessity": "ESSENTIAL"}, {"category": "ETC"}):
        with pytest.raises(ValidationError):
            LedgerEntryInput(entry_type="CARD_BILL", place="카드값", amount=100, **extra)
