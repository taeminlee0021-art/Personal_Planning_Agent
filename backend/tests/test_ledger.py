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
        again = client.put("/api/ledger/assets", json={**body, "amount": 51_000_000})
        assert again.json()["id"] == saved.json()["id"]
        assert [item["amount"] for item in client.get("/api/ledger/assets").json()] == [51_000_000]
        assert client.delete(f"/api/ledger/assets/{saved.json()['id']}").status_code == 204
        assert client.delete(f"/api/ledger/assets/{saved.json()['id']}").status_code == 404
