from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app import database as db
from app.errors import ConflictError
from app.inputs import InjectionRecordInput, InjectionShiftInput
from app.main import create_app
from app.storage_service import DatabasePlanningService

KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 10, 21, 0, tzinfo=KST)
PROMPT = "마운자로 맞는 날"


def prompts(service):
    return [item for item in service.list_today_items() if item["title"] == PROMPT]


def test_next_day_is_two_weeks_after_the_latest_injection(tmp_path):
    database = db.Database(tmp_path / "injections.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        empty = service.get_injection_state()
        assert (empty["records"], empty["next_due_date"], empty["upcoming_dates"]) == ([], None, [])
        with pytest.raises(ConflictError):
            service.shift_injection_due(InjectionShiftInput(weeks=1))

        state = service.record_injection(InjectionRecordInput())
        assert state["records"] == [{"id": 1, "injected_on": "2026-12-10", "gap_days": None}]
        assert state["next_due_date"] == "2026-12-24" and state["postponed_weeks"] == 0
        assert state["upcoming_dates"] == ["2026-12-24", "2027-01-07", "2027-01-21"]

        with pytest.raises(ConflictError):
            service.record_injection(InjectionRecordInput(injected_on=date(2026, 12, 10)))
        with pytest.raises(ConflictError):
            service.record_injection(InjectionRecordInput(injected_on=date(2026, 12, 11)))
    finally:
        database.close()


def test_postponing_moves_every_later_day_and_can_be_taken_back(tmp_path):
    database = db.Database(tmp_path / "injections-shift.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        service.record_injection(InjectionRecordInput())
        postponed = service.shift_injection_due(InjectionShiftInput(weeks=1))
        assert postponed["next_due_date"] == "2026-12-31" and postponed["postponed_weeks"] == 1
        assert postponed["upcoming_dates"] == ["2026-12-31", "2027-01-14", "2027-01-28"]
        again = service.shift_injection_due(InjectionShiftInput(weeks=1))
        assert again["next_due_date"] == "2027-01-07" and again["postponed_weeks"] == 2

        # An older record filled in later keeps the current plan.
        backfilled = service.record_injection(InjectionRecordInput(injected_on=date(2026, 11, 26)))
        assert [(item["injected_on"], item["gap_days"]) for item in backfilled["records"]] == [
            ("2026-12-10", 14), ("2026-11-26", None)]
        assert backfilled["next_due_date"] == "2027-01-07"

        service.shift_injection_due(InjectionShiftInput(weeks=-1))
        back = service.shift_injection_due(InjectionShiftInput(weeks=-1))
        assert back["next_due_date"] == "2026-12-24" and back["postponed_weeks"] == 0
        with pytest.raises(ConflictError):
            service.shift_injection_due(InjectionShiftInput(weeks=-1))
    finally:
        database.close()


def test_a_new_injection_restarts_the_count_and_deleting_it_restores_the_previous_one(tmp_path):
    database = db.Database(tmp_path / "injections-reset.db")
    try:
        early = DatabasePlanningService(database, now=datetime(2026, 11, 26, 9, 0, tzinfo=KST))
        early.record_injection(InjectionRecordInput())
        early.shift_injection_due(InjectionShiftInput(weeks=1))  # planned for 2026-12-17

        service = DatabasePlanningService(database, now=datetime(2026, 12, 17, 20, 0, tzinfo=KST))
        state = service.record_injection(InjectionRecordInput())
        assert state["records"][0] == {"id": 2, "injected_on": "2026-12-17", "gap_days": 21}
        assert state["next_due_date"] == "2026-12-31" and state["postponed_weeks"] == 0

        restored = service.delete_injection(2)
        assert [item["injected_on"] for item in restored["records"]] == ["2026-11-26"]
        assert restored["next_due_date"] == "2026-12-10"
        cleared = service.delete_injection(1)
        assert (cleared["records"], cleared["next_due_date"]) == ([], None)
    finally:
        database.close()


def test_today_prompt_follows_the_plan(tmp_path):
    database = db.Database(tmp_path / "injections-prompt.db")
    try:
        DatabasePlanningService(database, now=NOW).record_injection(InjectionRecordInput())

        before = DatabasePlanningService(database, now=datetime(2026, 12, 23, 9, 0, tzinfo=KST))
        assert prompts(before) == []

        due = DatabasePlanningService(database, now=datetime(2026, 12, 24, 9, 0, tzinfo=KST))
        assert [item["status"] for item in prompts(due)] == ["TODO"]

        # Postponing on the day removes the reminder; taking it back restores it.
        due.shift_injection_due(InjectionShiftInput(weeks=1))
        assert prompts(due) == []
        due.shift_injection_due(InjectionShiftInput(weeks=-1))
        assert [item["status"] for item in prompts(due)] == ["TODO"]

        state = due.record_injection(InjectionRecordInput())
        assert state["next_due_date"] == "2027-01-07"
        assert [item["status"] for item in prompts(due)] == ["COMPLETED"]

        # Removing that record reopens the reminder for the still-planned day.
        due.delete_injection(state["records"][0]["id"])
        assert [item["status"] for item in prompts(due)] == ["TODO"]
    finally:
        database.close()


def test_an_overdue_plan_keeps_reminding_only_today(tmp_path):
    database = db.Database(tmp_path / "injections-overdue.db")
    try:
        DatabasePlanningService(database, now=NOW).record_injection(InjectionRecordInput())
        late = DatabasePlanningService(database, now=datetime(2026, 12, 26, 9, 0, tzinfo=KST))  # Saturday
        assert [item["status"] for item in prompts(late)] == ["TODO"]
        week = [item["item_date"] for item in late.list_week_today_items() if item["title"] == PROMPT]
        assert week == ["2026-12-26"]
    finally:
        database.close()


def test_injection_api(tmp_path):
    app = create_app(tmp_path / "injections-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.get("/api/body/injections").json()["next_due_date"] is None
        assert client.post("/api/body/injections/shift", json={"weeks": 1}).status_code == 409
        created = client.post("/api/body/injections", json={"injected_on": "2026-12-08"})
        assert created.status_code == 201 and created.json()["next_due_date"] == "2026-12-22"
        assert client.post("/api/body/injections", json={"injected_on": "2026-12-08"}).status_code == 409
        assert client.post("/api/body/injections", json={"injected_on": "2026-12-31"}).status_code == 409
        assert client.post("/api/body/injections/shift", json={"weeks": 2}).status_code == 422
        shifted = client.post("/api/body/injections/shift", json={"weeks": 1})
        assert shifted.status_code == 200 and shifted.json()["next_due_date"] == "2026-12-29"
        record_id = shifted.json()["records"][0]["id"]
        removed = client.delete(f"/api/body/injections/{record_id}")
        assert removed.status_code == 200 and removed.json()["records"] == []
        assert client.delete(f"/api/body/injections/{record_id}").status_code == 404
