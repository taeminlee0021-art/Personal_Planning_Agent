from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import database as db
from app.errors import ConflictError, NotFoundError
from app.inputs import SupplementDayInput, SupplementInput, SupplementIntakeInput
from app.main import create_app
from app.storage_service import DatabasePlanningService

KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 24, 9, 0, tzinfo=KST)
TODAY = NOW.date()
PROMPT = "영양제 기록"


@pytest.fixture
def database(tmp_path):
    value = db.Database(tmp_path / "supplements.db")
    yield value
    value.close()


def add(service, *names):
    """Adds the names in order and returns their ids."""
    for name in names:
        state = service.add_supplement(SupplementInput(name=name))
    return [item["id"] for item in state["supplements"]]


def names(state, *, archived=False):
    return [item["name"] for item in state["supplements"] if (item["archived_on"] is not None) == archived]


def summary(state, identifier):
    row = next(item for item in state["summary"] if item["supplement_id"] == identifier)
    return (row["taken_days"], row["taken_dizzy_days"], row["skipped_days"], row["skipped_dizzy_days"])


def test_list_can_be_saved_and_rejects_duplicates(database):
    service = DatabasePlanningService(database, now=NOW)
    assert service.get_supplement_state() == {"today": "2026-12-24", "supplements": [], "days": [], "summary": []}
    service.add_supplement(SupplementInput(name="  마그네슘  "))
    state = service.add_supplement(SupplementInput(name="Omega 3"))
    assert names(state) == ["마그네슘", "Omega 3"]
    with pytest.raises(ConflictError, match="이미 목록"):
        service.add_supplement(SupplementInput(name="omega 3"))
    for bad in ("", "   ", "가" * 61):
        with pytest.raises(ValidationError):
            SupplementInput(name=bad)
    with pytest.raises(ValidationError):
        SupplementIntakeInput(taken="yes")
    with pytest.raises(ValidationError):
        SupplementDayInput(dizzy="no")


def test_daily_checks_are_per_day_and_reversible(database):
    service = DatabasePlanningService(database, now=NOW)
    magnesium, iron = add(service, "마그네슘", "철분")
    yesterday = TODAY - timedelta(days=1)
    service.set_supplement_intake(magnesium, SupplementIntakeInput(taken=True))
    service.set_supplement_intake(magnesium, SupplementIntakeInput(taken=True))  # a repeated tick is harmless
    service.set_supplement_intake(iron, SupplementIntakeInput(taken=True))
    state = service.set_supplement_intake(iron, SupplementIntakeInput(record_date=yesterday, taken=True))
    assert state["days"] == [
        {"record_date": "2026-12-24", "taken_ids": [magnesium, iron], "dizzy": None},
        {"record_date": "2026-12-23", "taken_ids": [iron], "dizzy": None},
    ]
    state = service.set_supplement_intake(iron, SupplementIntakeInput(taken=False))
    assert state["days"][0]["taken_ids"] == [magnesium]
    with pytest.raises(ConflictError, match="미래"):
        service.set_supplement_intake(iron, SupplementIntakeInput(record_date=TODAY + timedelta(days=1), taken=True))
    with pytest.raises(NotFoundError):
        service.set_supplement_intake(999, SupplementIntakeInput(taken=True))


def test_summary_compares_dizzy_days_with_and_without_each_supplement(database):
    magnesium, iron = add(DatabasePlanningService(database, now=datetime(2026, 12, 20, 9, 0, tzinfo=KST)),
                          "마그네슘", "철분")
    service = DatabasePlanningService(database, now=NOW)
    # 20th-23rd: magnesium every day, iron on the 20th and 22nd, and exactly those two days were dizzy.
    for offset, (took_iron, dizzy) in enumerate([(True, True), (False, False), (True, True), (False, False)]):
        day = date(2026, 12, 20) + timedelta(days=offset)
        service.set_supplement_intake(magnesium, SupplementIntakeInput(record_date=day, taken=True))
        if took_iron:
            service.set_supplement_intake(iron, SupplementIntakeInput(record_date=day, taken=True))
        state = service.set_supplement_day(SupplementDayInput(record_date=day, dizzy=dizzy))
    assert summary(state, iron) == (2, 2, 2, 0)
    assert summary(state, magnesium) == (4, 2, 0, 0)
    # A ticked day without an answer is left out of the counts.
    state = service.set_supplement_intake(iron, SupplementIntakeInput(taken=True))
    assert summary(state, iron) == (2, 2, 2, 0)
    # An answered day without a tick is a "not taken" day, even before the supplement was listed.
    state = service.set_supplement_day(SupplementDayInput(record_date=date(2026, 12, 19), dizzy=True))
    assert summary(state, iron) == (2, 2, 3, 1)
    assert summary(state, magnesium) == (4, 2, 1, 1)
    # Taking an answer back removes that day from the comparison.
    state = service.set_supplement_day(SupplementDayInput(record_date=date(2026, 12, 20), dizzy=None))
    assert summary(state, iron) == (1, 1, 3, 1)
    # Days after it was removed from the list keep counting as "not taken".
    service.delete_supplement(iron)
    later = DatabasePlanningService(database, now=NOW + timedelta(days=2))
    state = later.set_supplement_day(SupplementDayInput(dizzy=False))  # about the 25th
    assert summary(state, iron) == (1, 1, 4, 1)


def test_removing_keeps_history_and_adding_again_restores_it(database):
    service = DatabasePlanningService(database, now=NOW)
    magnesium, typo = add(service, "마그네슘", "오타")
    yesterday = TODAY - timedelta(days=1)
    service.set_supplement_intake(magnesium, SupplementIntakeInput(taken=True))

    state = service.delete_supplement(typo)  # never taken: gone for good
    assert [item["id"] for item in state["supplements"]] == [magnesium]
    state = service.delete_supplement(magnesium)  # taken once: archived together with its checks
    assert names(state) == [] and names(state, archived=True) == ["마그네슘"]
    assert state["supplements"][0]["archived_on"] == "2026-12-24"
    assert state["days"][0]["taken_ids"] == [magnesium]
    with pytest.raises(ConflictError, match="다시 추가"):
        service.set_supplement_intake(magnesium, SupplementIntakeInput(record_date=yesterday, taken=True))

    state = service.add_supplement(SupplementInput(name="마그네슘"))
    assert [(item["id"], item["archived_on"]) for item in state["supplements"]] == [(magnesium, None)]
    assert state["days"][0]["taken_ids"] == [magnesium]
    with pytest.raises(NotFoundError):
        service.delete_supplement(typo)


def test_daily_prompt_is_settled_only_by_the_record_done_button(database, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_SUPPLEMENT_PROMPT", True)
    service = DatabasePlanningService(database, now=NOW)

    def today_prompts(target=service):
        return [item["status"] for item in target.list_today_items() if item["title"] == PROMPT]

    assert today_prompts() == ["TODO"]
    assert today_prompts() == ["TODO"]  # loading again does not add a second one
    magnesium, = add(service, "마그네슘")
    service.set_supplement_intake(magnesium, SupplementIntakeInput(taken=True))
    assert today_prompts() == ["TODO"]  # ticking alone does not finish the day
    done = service.set_supplement_today_status(True)
    assert (done["title"], done["status"]) == (PROMPT, "COMPLETED")
    assert today_prompts() == ["COMPLETED"]
    # Answering about yesterday has nothing to do with today's prompt.
    service.set_supplement_day(SupplementDayInput(dizzy=True))
    service.set_supplement_day(SupplementDayInput(dizzy=None))
    assert today_prompts() == ["COMPLETED"]
    assert service.set_supplement_today_status(False)["status"] == "TODO"
    assert today_prompts() == ["TODO"]

    # The next day starts open again even though yesterday was answered.
    tomorrow = DatabasePlanningService(database, now=NOW + timedelta(days=1))
    tomorrow.set_supplement_day(SupplementDayInput(dizzy=False))
    assert today_prompts(tomorrow) == ["TODO"]


def test_dizziness_is_answered_from_the_next_day(database):
    service = DatabasePlanningService(database, now=NOW)
    magnesium, = add(service, "마그네슘")
    service.set_supplement_intake(magnesium, SupplementIntakeInput(taken=True))
    for day in (None, TODAY):
        with pytest.raises(ConflictError, match="다음 날부터"):
            service.set_supplement_day(SupplementDayInput(record_date=day, dizzy=True) if day
                                       else SupplementDayInput(record_date=TODAY, dizzy=False))
    with pytest.raises(ConflictError, match="미래"):
        service.set_supplement_day(SupplementDayInput(record_date=TODAY + timedelta(days=1), dizzy=True))
    assert all(item["dizzy"] is None for item in service.get_supplement_state()["days"])

    # Without a date the answer is about yesterday.
    state = service.set_supplement_day(SupplementDayInput(dizzy=False))
    assert {item["record_date"]: item["dizzy"] for item in state["days"]} == {
        "2026-12-24": None, "2026-12-23": False}
    # The next day, the 24th can be answered and joins the comparison.
    tomorrow = DatabasePlanningService(database, now=NOW + timedelta(days=1))
    state = tomorrow.set_supplement_day(SupplementDayInput(dizzy=True))
    assert {item["record_date"]: item["dizzy"] for item in state["days"]} == {
        "2026-12-24": True, "2026-12-23": False}
    assert summary(state, magnesium) == (1, 1, 1, 0)
    # An answer can be taken back on any day, including one saved by an older version for today.
    state = tomorrow.set_supplement_day(SupplementDayInput(record_date=date(2026, 12, 25), dizzy=None))
    assert len(state["days"]) == 2


def test_supplement_api(tmp_path, monkeypatch):
    monkeypatch.setattr("app.storage_service.DAILY_SUPPLEMENT_PROMPT", True)
    app = create_app(tmp_path / "supplements-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.get("/api/supplements").json()["supplements"] == []
        assert client.post("/api/supplements", json={"name": ""}).status_code == 422
        assert client.post("/api/supplements", json={"name": "철분", "dose": "1"}).status_code == 422
        created = client.post("/api/supplements", json={"name": "철분"})
        assert created.status_code == 201, created.text
        identifier = created.json()["supplements"][0]["id"]
        duplicate = client.post("/api/supplements", json={"name": "철분"})
        assert duplicate.status_code == 409 and "이미 목록" in duplicate.json()["error"]["message"]

        assert client.put(f"/api/supplements/{identifier}/intake", json={"taken": "true"}).status_code == 422
        assert client.put(f"/api/supplements/{identifier}/intake",
                          json={"taken": True, "record_date": "2026-12-25"}).status_code == 409
        assert client.put("/api/supplements/999/intake", json={"taken": True}).status_code == 404
        ticked = client.put(f"/api/supplements/{identifier}/intake", json={"taken": True})
        assert ticked.status_code == 200 and ticked.json()["days"][0]["taken_ids"] == [identifier]

        assert client.put("/api/supplements/day", json={}).status_code == 422
        same_day = client.put("/api/supplements/day", json={"record_date": "2026-12-24", "dizzy": True})
        assert same_day.status_code == 409 and "다음 날부터" in same_day.json()["error"]["message"]
        ticked_before = client.put(f"/api/supplements/{identifier}/intake",
                                   json={"taken": True, "record_date": "2026-12-23"})
        assert ticked_before.status_code == 200
        answered = client.put("/api/supplements/day", json={"dizzy": True})  # about yesterday
        assert answered.status_code == 200, answered.text
        assert answered.json()["days"] == [
            {"record_date": "2026-12-24", "taken_ids": [identifier], "dizzy": None},
            {"record_date": "2026-12-23", "taken_ids": [identifier], "dizzy": True}]
        assert answered.json()["summary"] == [{"supplement_id": identifier, "taken_days": 1, "taken_dizzy_days": 1,
                                               "skipped_days": 0, "skipped_dizzy_days": 0}]
        cleared = client.put("/api/supplements/day", json={"dizzy": None})
        assert cleared.json()["days"][1]["dizzy"] is None

        assert client.put("/api/supplements/today/status", json={}).status_code == 422
        done = client.put("/api/supplements/today/status", json={"completed": True})
        assert done.status_code == 200 and (done.json()["title"], done.json()["status"]) == ("영양제 기록", "COMPLETED")
        assert client.put("/api/supplements/today/status", json={"completed": False}).json()["status"] == "TODO"

        removed = client.delete(f"/api/supplements/{identifier}")
        assert removed.status_code == 200 and removed.json()["supplements"][0]["archived_on"] == "2026-12-24"
        assert client.delete("/api/supplements/999").status_code == 404
