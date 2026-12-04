from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app import database as db
from app.inputs import MealEntryInput
from app.main import create_app
from app.storage_service import DatabasePlanningService

KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 3, 21, 30, tzinfo=KST)  # Thursday
PROMPT = "식단 기록"


def prompts(service):
    return [item for item in service.list_today_items() if item["title"] == PROMPT]


def test_daily_meal_log_prompt_completes_only_explicitly(tmp_path, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_DIET_PROMPT", True)
    database = db.Database(tmp_path / "diet-prompt.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        prompt = prompts(service)[0]
        assert prompt["status"] == "TODO" and prompt["recurrence_id"] is None

        # One saved meal does not finish the day.
        service.save_meal_entry(MealEntryInput(meal_type="LUNCH", food_name="닭가슴살 200g"))
        assert prompts(service)[0]["status"] == "TODO"

        done = service.set_diet_today_status(True)
        assert done["id"] == prompt["id"] and done["status"] == "COMPLETED"
        assert prompts(service)[0]["status"] == "COMPLETED"

        reopened = service.set_diet_today_status(False)
        assert reopened["status"] == "TODO" and reopened["completion_count"] == 0
        assert len(prompts(service)) == 1
    finally:
        database.close()


def test_meal_log_prompt_is_created_for_elapsed_days_of_the_week(tmp_path, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_DIET_PROMPT", True)
    database = db.Database(tmp_path / "diet-prompt-week.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        days = sorted(item["item_date"] for item in service.list_week_today_items() if item["title"] == PROMPT)
        assert days == ["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"]
    finally:
        database.close()


def test_diet_status_api(tmp_path, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_DIET_PROMPT", True)
    app = create_app(tmp_path / "diet-prompt-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.put("/api/body/meals/today/status", json={"completed": 1}).status_code == 422
        finished = client.put("/api/body/meals/today/status", json={"completed": True})
        assert finished.status_code == 200 and finished.json()["status"] == "COMPLETED"
        today = [item for item in client.get("/api/today-items").json() if item["title"] == PROMPT]
        assert len(today) == 1 and today[0]["status"] == "COMPLETED"
        reopened = client.put("/api/body/meals/today/status", json={"completed": False})
        assert reopened.json()["status"] == "TODO"
