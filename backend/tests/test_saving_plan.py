from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import database as db
from app.errors import ConflictError, NotFoundError
from app.inputs import LedgerEntryInput, SavingPlanCycleInput, SavingPlanInput, SavingPlanItemInput
from app.main import create_app
from app.storage_service import DatabasePlanningService, pay_cycle_start

KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 26, 21, 30, tzinfo=KST)
JANUARY = datetime(2027, 1, 25, 8, 0, tzinfo=KST)
DECEMBER_CYCLE = date(2026, 12, 25)


@pytest.fixture
def database(tmp_path):
    value = db.Database(tmp_path / "saving-plan.db")
    yield value
    value.close()


def plan(*items):
    return SavingPlanInput(items=[SavingPlanItemInput(name=name, amount=amount) for name, amount in items])


def test_pay_cycle_starts_on_the_25th():
    assert pay_cycle_start(date(2026, 12, 25)) == date(2026, 12, 25)
    assert pay_cycle_start(date(2026, 12, 24)) == date(2026, 11, 25)
    assert pay_cycle_start(date(2027, 1, 3)) == date(2026, 12, 25)
    assert pay_cycle_start(date(2027, 3, 31)) == date(2027, 3, 25)


def test_expense_category_is_saved_and_only_expenses_take_one(database):
    service = DatabasePlanningService(database, now=NOW)
    lunch = service.save_ledger_entry(LedgerEntryInput(
        entry_type="EXPENSE", place="점심", amount=9_000, necessity="ESSENTIAL", category="FOOD"))
    assert lunch["category"] == "FOOD"
    moved = service.save_ledger_entry(LedgerEntryInput(
        entry_type="EXPENSE", place="점심", amount=9_000, necessity="ESSENTIAL", category="SOCIAL"), lunch["id"])
    assert moved["category"] == "SOCIAL"
    # An expense without a category stays valid: older records and an older client have none.
    plain = service.save_ledger_entry(LedgerEntryInput(
        entry_type="EXPENSE", place="편의점", amount=2_000, necessity="AVOIDABLE"))
    assert plain["category"] is None
    assert service.save_ledger_entry(LedgerEntryInput(
        entry_type="INCOME", place="월급", amount=3_800_000))["category"] is None
    for entry_type in ("INCOME", "SAVING", "RESISTED"):
        with pytest.raises(ValidationError):
            LedgerEntryInput(entry_type=entry_type, place="x", amount=1, category="FOOD")
    with pytest.raises(ValidationError):
        LedgerEntryInput(entry_type="EXPENSE", place="x", amount=1, necessity="ESSENTIAL", category="RENT")


def test_older_ledger_table_gains_the_category_column_and_keeps_rows(tmp_path):
    import sqlite3
    path = tmp_path / "old-ledger.db"
    connection = sqlite3.connect(path)
    connection.executescript("""
        CREATE TABLE ledger_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT, entry_date DATE NOT NULL, entry_type VARCHAR(10) NOT NULL,
            place VARCHAR(120) NOT NULL, amount INTEGER NOT NULL, necessity VARCHAR(12),
            created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL,
            CONSTRAINT ck_ledger_entries_entry_type CHECK (entry_type IN ('EXPENSE', 'INCOME', 'SAVING', 'RESISTED')),
            CHECK (amount > 0 AND amount <= 1000000000));
        INSERT INTO ledger_entries (entry_date, entry_type, place, amount, necessity, created_at, updated_at)
        VALUES ('2026-12-25', 'EXPENSE', '저녁', 12000, 'FLEXIBLE', '2026-12-25 10:00:00', '2026-12-25 10:00:00');
    """)
    connection.commit()
    connection.close()
    opened = db.Database(path)
    try:
        service = DatabasePlanningService(opened, now=NOW)
        old, = service.list_ledger_entries()
        assert (old["place"], old["amount"], old["necessity"], old["category"]) == ("저녁", 12_000, "FLEXIBLE", None)
        fixed = service.save_ledger_entry(LedgerEntryInput(
            entry_type="EXPENSE", place="저녁", amount=12_000, necessity="FLEXIBLE", category="FOOD"), old["id"])
        assert fixed["category"] == "FOOD"
    finally:
        opened.close()
    # Opening the migrated file again must not try to add the column twice.
    db.Database(path).close()


def test_plan_is_replaced_as_a_whole_and_validated(database):
    service = DatabasePlanningService(database, now=NOW)
    assert service.get_saving_plan() == {"current_cycle_start": "2026-12-25", "items": [], "cycles": []}
    state = service.save_saving_plan(plan(("  주택청약  ", 20_000), ("MMF 통장", 1_200_000)))
    assert [(item["name"], item["amount"]) for item in state["items"]] == [("주택청약", 20_000), ("MMF 통장", 1_200_000)]
    state = service.save_saving_plan(plan(("MMF 통장", 1_000_000), ("세이프박스", 300_000), ("주택청약", 20_000)))
    assert [item["name"] for item in state["items"]] == ["MMF 통장", "세이프박스", "주택청약"]
    assert service.save_saving_plan(plan())["items"] == []
    with pytest.raises(ValidationError):
        plan(("적금", 10_000), ("적금", 20_000))
    for bad in (0, -1, 1_000_000_000_001, "1000"):
        with pytest.raises(ValidationError):
            SavingPlanItemInput(name="적금", amount=bad)
    with pytest.raises(ValidationError):
        SavingPlanItemInput(name="   ", amount=1)
    with pytest.raises(ValidationError):
        plan(*[(f"항목 {index}", 1) for index in range(31)])


def test_cycle_copies_the_plan_and_keeps_it_when_the_plan_changes(database):
    service = DatabasePlanningService(database, now=NOW)
    with pytest.raises(ConflictError, match="먼저"):
        service.start_saving_cycle(SavingPlanCycleInput(cycle_start=DECEMBER_CYCLE))
    service.save_saving_plan(plan(("주택청약", 20_000), ("MMF 통장", 1_200_000)))
    state = service.start_saving_cycle(SavingPlanCycleInput(cycle_start=DECEMBER_CYCLE))
    checks = state["cycles"][0]["checks"]
    assert state["cycles"][0]["cycle_start"] == "2026-12-25"
    assert [(item["name"], item["amount"], item["completed"], item["completed_on"]) for item in checks] == [
        ("주택청약", 20_000, False, None), ("MMF 통장", 1_200_000, False, None)]
    with pytest.raises(ConflictError, match="이미"):
        service.start_saving_cycle(SavingPlanCycleInput(cycle_start=DECEMBER_CYCLE))
    with pytest.raises(ConflictError, match="25일"):
        service.start_saving_cycle(SavingPlanCycleInput(cycle_start=date(2026, 12, 1)))
    with pytest.raises(ConflictError, match="아직"):
        service.start_saving_cycle(SavingPlanCycleInput(cycle_start=date(2027, 1, 25)))

    state = service.set_saving_check(checks[1]["id"], True)
    assert [(item["completed"], item["completed_on"]) for item in state["cycles"][0]["checks"]] == [
        (False, None), (True, "2026-12-26")]
    # Editing the plan afterwards leaves the started cycle as it was.
    state = service.save_saving_plan(plan(("MMF 통장", 1_500_000)))
    assert [(item["name"], item["amount"], item["completed"]) for item in state["cycles"][0]["checks"]] == [
        ("주택청약", 20_000, False), ("MMF 통장", 1_200_000, True)]

    january = DatabasePlanningService(database, now=JANUARY)
    state = january.start_saving_cycle(SavingPlanCycleInput(cycle_start=date(2027, 1, 25)))
    assert state["current_cycle_start"] == "2027-01-25"
    assert [cycle["cycle_start"] for cycle in state["cycles"]] == ["2027-01-25", "2026-12-25"]
    assert [(item["name"], item["amount"]) for item in state["cycles"][0]["checks"]] == [("MMF 통장", 1_500_000)]
    # A missed earlier cycle can still be started.
    state = january.start_saving_cycle(SavingPlanCycleInput(cycle_start=date(2026, 11, 25)))
    assert [cycle["cycle_start"] for cycle in state["cycles"]] == ["2027-01-25", "2026-12-25", "2026-11-25"]


def test_checks_can_be_undone_and_a_cycle_deleted(database):
    service = DatabasePlanningService(database, now=NOW)
    service.save_saving_plan(plan(("주택청약", 20_000)))
    check = service.start_saving_cycle(SavingPlanCycleInput(cycle_start=DECEMBER_CYCLE))["cycles"][0]["checks"][0]
    service.set_saving_check(check["id"], True)
    later = DatabasePlanningService(database, now=datetime(2026, 12, 30, 9, 0, tzinfo=KST))
    # Ticking again keeps the first day; unticking clears it.
    assert later.set_saving_check(check["id"], True)["cycles"][0]["checks"][0]["completed_on"] == "2026-12-26"
    undone = later.set_saving_check(check["id"], False)["cycles"][0]["checks"][0]
    assert (undone["completed"], undone["completed_on"]) == (False, None)
    with pytest.raises(NotFoundError):
        service.set_saving_check(999, True)
    assert service.delete_saving_cycle(DECEMBER_CYCLE)["cycles"] == []
    with pytest.raises(NotFoundError):
        service.delete_saving_cycle(DECEMBER_CYCLE)
    # After deleting, the cycle can be started again from the current plan.
    assert len(service.start_saving_cycle(SavingPlanCycleInput(cycle_start=DECEMBER_CYCLE))["cycles"]) == 1


def test_ticking_writes_savings_to_the_ledger_and_unticking_removes_them(database):
    service = DatabasePlanningService(database, now=NOW)
    service.save_saving_plan(plan(("주택청약", 20_000), ("MMF 통장", 1_200_000)))
    first, second = service.start_saving_cycle(
        SavingPlanCycleInput(cycle_start=DECEMBER_CYCLE))["cycles"][0]["checks"]
    assert first["ledger_entry_id"] is None and service.list_ledger_entries() == []

    ticked = service.set_saving_check(first["id"], True)["cycles"][0]["checks"][0]
    [entry] = service.list_ledger_entries()
    assert ticked["ledger_entry_id"] == entry["id"]
    assert (entry["entry_date"], entry["entry_type"], entry["place"], entry["amount"]) == (
        "2026-12-26", "SAVING", "주택청약", 20_000)
    assert (entry["necessity"], entry["category"]) == (None, None)
    # Ticking again does not write a second row.
    service.set_saving_check(first["id"], True)
    assert len(service.list_ledger_entries()) == 1
    # The review counts it as savings for the cycle.
    service.save_ledger_entry(LedgerEntryInput(
        entry_date=date(2026, 12, 26), entry_type="EXPENSE", place="점심", amount=9_000, necessity="ESSENTIAL"))
    assert service.ledger_review_payload(DECEMBER_CYCLE)["totals"]["saving"] == 20_000

    # Unticking removes only the row that tick wrote.
    manual = service.save_ledger_entry(LedgerEntryInput(
        entry_date=date(2026, 12, 26), entry_type="SAVING", place="주택청약", amount=20_000))
    undone = service.set_saving_check(first["id"], False)["cycles"][0]["checks"][0]
    assert undone["ledger_entry_id"] is None
    assert [item["id"] for item in service.list_ledger_entries() if item["entry_type"] == "SAVING"] == [manual["id"]]

    # Deleting the ledger row by hand keeps the tick and drops the link; unticking is then harmless.
    linked = service.set_saving_check(second["id"], True)["cycles"][0]["checks"][1]["ledger_entry_id"]
    service.delete_ledger_entry(linked)
    kept = service.get_saving_plan()["cycles"][0]["checks"][1]
    assert (kept["completed"], kept["ledger_entry_id"]) == (True, None)
    service.set_saving_check(second["id"], False)
    assert [item["id"] for item in service.list_ledger_entries() if item["entry_type"] == "SAVING"] == [manual["id"]]


def test_a_late_tick_is_dated_inside_its_own_cycle_and_deleting_a_cycle_removes_its_rows(database):
    service = DatabasePlanningService(database, now=NOW)
    service.save_saving_plan(plan(("주택청약", 20_000), ("MMF 통장", 1_200_000)))
    first, second = service.start_saving_cycle(
        SavingPlanCycleInput(cycle_start=DECEMBER_CYCLE))["cycles"][0]["checks"]
    service.set_saving_check(first["id"], True)
    february = DatabasePlanningService(database, now=datetime(2027, 2, 3, 9, 0, tzinfo=KST))
    late = february.set_saving_check(second["id"], True)["cycles"][0]["checks"][1]
    assert late["completed_on"] == "2027-02-03"
    dates = {item["place"]: item["entry_date"] for item in february.list_ledger_entries()}
    assert dates == {"주택청약": "2026-12-26", "MMF 통장": "2027-01-24"}

    other = february.save_ledger_entry(LedgerEntryInput(
        entry_date=date(2027, 1, 10), entry_type="SAVING", place="적금", amount=100_000))
    february.delete_saving_cycle(DECEMBER_CYCLE)
    assert [item["id"] for item in february.list_ledger_entries()] == [other["id"]]


def test_older_checks_table_gains_the_ledger_link_and_keeps_rows(tmp_path):
    import sqlite3
    path = tmp_path / "old-checks.db"
    first = db.Database(path)
    service = DatabasePlanningService(first, now=NOW)
    service.save_saving_plan(plan(("주택청약", 20_000)))
    check = service.start_saving_cycle(SavingPlanCycleInput(cycle_start=DECEMBER_CYCLE))["cycles"][0]["checks"][0]
    first.close()
    connection = sqlite3.connect(path)
    connection.execute("ALTER TABLE saving_plan_checks DROP COLUMN ledger_entry_id")
    connection.commit()
    connection.close()

    reopened = db.Database(path)
    try:
        service = DatabasePlanningService(reopened, now=NOW)
        kept = service.get_saving_plan()["cycles"][0]["checks"][0]
        assert (kept["id"], kept["name"], kept["ledger_entry_id"]) == (check["id"], "주택청약", None)
        assert service.set_saving_check(check["id"], True)["cycles"][0]["checks"][0]["ledger_entry_id"] is not None
    finally:
        reopened.close()


def test_saving_plan_and_category_api(tmp_path):
    app = create_app(tmp_path / "saving-plan-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.get("/api/ledger/saving-plan").json() == {
            "current_cycle_start": "2026-12-25", "items": [], "cycles": []}
        assert client.put("/api/ledger/saving-plan", json={"items": [{"name": "적금", "amount": "1000"}]}).status_code == 422
        assert client.put("/api/ledger/saving-plan", json={"items": [{"name": "적금", "amount": 1, "kind": "x"}]}).status_code == 422
        assert client.post("/api/ledger/saving-plan/cycles", json={"cycle_start": "2026-12-25"}).status_code == 409
        saved = client.put("/api/ledger/saving-plan", json={"items": [
            {"name": "주택청약", "amount": 20000}, {"name": "MMF 통장", "amount": 1200000}]})
        assert saved.status_code == 200, saved.text
        assert [item["name"] for item in saved.json()["items"]] == ["주택청약", "MMF 통장"]

        started = client.post("/api/ledger/saving-plan/cycles", json={"cycle_start": "2026-12-25"})
        assert started.status_code == 201, started.text
        check = started.json()["cycles"][0]["checks"][0]
        assert client.post("/api/ledger/saving-plan/cycles", json={"cycle_start": "2026-12-25"}).status_code == 409
        assert client.post("/api/ledger/saving-plan/cycles", json={"cycle_start": "2026-12-26"}).status_code == 409
        assert client.put(f"/api/ledger/saving-plan/checks/{check['id']}", json={"completed": "yes"}).status_code == 422
        assert client.put("/api/ledger/saving-plan/checks/999", json={"completed": True}).status_code == 404
        ticked = client.put(f"/api/ledger/saving-plan/checks/{check['id']}", json={"completed": True})
        assert ticked.status_code == 200 and ticked.json()["cycles"][0]["checks"][0]["completed_on"] == "2026-12-26"
        assert client.delete("/api/ledger/saving-plan/cycles/2026-11-25").status_code == 404
        assert client.delete("/api/ledger/saving-plan/cycles/not-a-date").status_code == 422
        assert client.delete("/api/ledger/saving-plan/cycles/2026-12-25").json()["cycles"] == []

        expense = client.post("/api/ledger", json={
            "entry_type": "EXPENSE", "place": "버스", "amount": 1500, "necessity": "ESSENTIAL", "category": "TRANSPORT"})
        assert expense.status_code == 201 and expense.json()["category"] == "TRANSPORT"
        assert client.get("/api/ledger").json()[0]["category"] == "TRANSPORT"
        assert client.post("/api/ledger", json={
            "entry_type": "EXPENSE", "place": "버스", "amount": 1500, "necessity": "ESSENTIAL", "category": "BUS"}).status_code == 422
        assert client.post("/api/ledger", json={
            "entry_type": "INCOME", "place": "월급", "amount": 1500, "category": "FOOD"}).status_code == 422
