from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import APIConnectionError
from sqlalchemy.exc import OperationalError

from app.inputs import ManualPlanInput
from app.main import create_app
from app.models import Proposal
from app.planning import KST
from app.tools import NAMES

NOW = datetime(2026, 9, 7, 8, tzinfo=KST)
START = datetime(2026, 9, 7, 19, tzinfo=KST)
SECRET = "sk-test-private-value-never-return"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("OPENAI_MODEL", "")
    monkeypatch.setenv("APP_INTERNAL_TOKEN", "")
    monkeypatch.setenv("PLANNING_DATABASE_PATH", "")
    app = create_app(tmp_path / "api.db", now=NOW)
    with TestClient(app) as client:
        yield client


def task(client, **changes):
    response = client.post("/api/tasks", json={"title": "Exercise", "estimated_minutes": 60,
                                             "weekly_target_count": 3, **changes})
    assert response.status_code == 201, response.text
    return response.json()


def event(**changes):
    return {"title": "Appointment", "start_datetime": START.isoformat(),
            "end_datetime": (START + timedelta(hours=1)).isoformat(), **changes}


def db_snapshot(client):
    service = client.app.state.service
    return [service.get_tasks(), service.list_schedules(), service.get_preferences(), service.list_plans()]


def test_tasks_crud_full_fields_and_partial_update(client):
    row = task(client, description="Practice", due_date="2026-09-10", category="health", priority="HIGH")
    assert row["status"] == "TODO"
    assert row["category"] == "health" and row["description"] == "Practice"
    assert client.get(f"/api/tasks/{row['id']}").json() == row
    changed = client.put(f"/api/tasks/{row['id']}", json={"title": "Walk", "due_date": None})
    assert changed.status_code == 200
    assert changed.json()["due_date"] is None
    assert changed.json()["estimated_minutes"] == 60
    completed = client.put(f"/api/tasks/{row['id']}", json={"status": "COMPLETED"})
    assert completed.json()["status"] == "COMPLETED"
    deleted = client.delete(f"/api/tasks/{row['id']}")
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get("/api/tasks").json() == []
    assert client.get(f"/api/tasks/{row['id']}").status_code == 404


def test_task_start_date_api_and_date_order(client):
    row = task(client, start_date="2026-09-08", due_date="2026-09-10")
    assert row["start_date"] == "2026-09-08"
    assert client.post(f"/api/today-items/from-task/{row['id']}", json={}).status_code == 409
    assert client.put(f"/api/tasks/{row['id']}", json={"start_date": "2026-09-11"}).status_code == 422
    assert client.get(f"/api/tasks/{row['id']}").json()["start_date"] == "2026-09-08"
    assert client.put(f"/api/tasks/{row['id']}", json={"start_date": None}).json()["start_date"] is None
    assert client.post("/api/tasks", json={
        "title": "Bad dates", "estimated_minutes": 30,
        "start_date": "2026-09-11", "due_date": "2026-09-10",
    }).status_code == 422


@pytest.mark.parametrize("body", [
    {"title": "", "estimated_minutes": 60},
    {"title": "Task", "estimated_minutes": 0},
    {"title": "Task", "estimated_minutes": 121},
    {"title": "Task", "estimated_minutes": 30, "status": "PLANNED"},
    {"title": "Task", "estimated_minutes": 30, "priority": "URGENT"},
    {"title": "Task", "estimated_minutes": 30, "weekly_target_count": 8},
    {"title": "Task", "estimated_minutes": 30, "api_key": SECRET},
    {"title": "Task", "estimated_minutes": 30, "id": 100},
])
def test_invalid_task_request_has_no_write_or_input_echo(client, body):
    response = client.post("/api/tasks", json=body)
    assert response.status_code == 422
    assert SECRET not in response.text
    assert client.get("/api/tasks").json() == []


@pytest.mark.parametrize("body", [{}, {"title": None}, {"estimated_minutes": None}, {"created_at": SECRET}])
def test_invalid_update_preserves_task(client, body):
    row = task(client)
    response = client.put(f"/api/tasks/{row['id']}", json=body)
    assert response.status_code == 422
    assert client.get(f"/api/tasks/{row['id']}").json() == row
    assert SECRET not in response.text


@pytest.mark.parametrize("method,path,body", [
    ("get", "/api/tasks/999", None),
    ("put", "/api/tasks/999", {"title": "New"}),
    ("delete", "/api/tasks/999", None),
    ("put", "/api/schedules/999", event()),
    ("delete", "/api/schedules/999", None),
])
def test_missing_resource_returns_404(client, method, path, body):
    response = client.request(method, path, json=body)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("path", ["/api/tasks/0", "/api/tasks/-1", "/api/tasks/abc"])
def test_invalid_identifier(client, path):
    assert client.get(path).status_code == 422


def test_schedule_crud_and_timezone_normalization(client):
    response = client.post("/api/schedules", json=event(
        start_datetime="2026-09-07T10:00:00Z", end_datetime="2026-09-07T11:00:00Z"))
    assert response.status_code == 201
    row = response.json()
    assert row["start_datetime"] == START.isoformat()
    assert row["completed"] is False
    assert len(client.get("/api/schedules").json()) == 1
    changed = client.put(f"/api/schedules/{row['id']}", json=event(title="Changed"))
    assert changed.status_code == 200 and changed.json()["title"] == "Changed"
    completed = client.put(f"/api/schedules/{row['id']}/status", json={"completed": True})
    assert completed.status_code == 200 and completed.json()["completed"] is True
    reopened = client.put(f"/api/schedules/{row['id']}/status", json={"completed": False})
    assert reopened.status_code == 200 and reopened.json()["completed"] is False
    assert client.delete(f"/api/schedules/{row['id']}").status_code == 204


def test_recurring_settings_and_today_quick_items(client):
    daily = client.post("/api/recurring-tasks", json={
        "title": "물 마시기", "cadence": "DAILY"
    })
    assert daily.status_code == 201
    assert daily.json()["start_date"] == NOW.date().isoformat()
    weekly = client.post("/api/recurring-tasks", json={
        "title": "주간 정리", "cadence": "WEEKLY", "weekdays": [0, 3]
    })
    assert weekly.status_code == 201
    assert len(client.get("/api/recurring-tasks").json()) == 2

    generated = client.get("/api/today-items").json()
    assert [item["title"] for item in generated] == ["물 마시기", "주간 정리"]
    assert client.get("/api/today-items").json() == generated

    manual = client.post("/api/today-items", json={"title": "우유 사기"})
    assert manual.status_code == 201 and manual.json()["source"] == "MANUAL"
    item_id = manual.json()["id"]
    completed = client.put(f"/api/today-items/{item_id}", json={"status": "COMPLETED"})
    assert completed.status_code == 200 and completed.json()["status"] == "COMPLETED"
    assert client.delete(f"/api/today-items/{item_id}").status_code == 204

    changed = client.put(f"/api/recurring-tasks/{weekly.json()['id']}", json={
        "title": "금요일 정리", "cadence": "WEEKLY", "weekdays": [4], "active": False
    })
    assert changed.status_code == 200 and changed.json()["active"] is False
    assert client.delete(f"/api/recurring-tasks/{daily.json()['id']}").status_code == 204


def test_future_recurring_start_date_is_saved_and_not_materialized_early(client):
    start_date = (NOW.date() + timedelta(days=2)).isoformat()
    response = client.post("/api/recurring-tasks", json={
        "title": "수요일부터 시작", "cadence": "DAILY", "start_date": start_date,
    })
    assert response.status_code == 201
    assert response.json()["start_date"] == start_date
    assert client.get("/api/today-items").json() == []

    client.app.state.service._now = NOW + timedelta(days=2)
    assert [item["title"] for item in client.get("/api/today-items").json()] == ["수요일부터 시작"]


def test_monthly_recurring_api(client):
    monthly = client.post("/api/recurring-tasks", json={
        "title": "월말 정산", "cadence": "MONTHLY", "start_date": "2026-01-31",
    })
    assert monthly.status_code == 201
    assert monthly.json()["cadence"] == "MONTHLY"
    client.app.state.service._now = datetime(2026, 9, 30, 8, tzinfo=KST)
    assert [item["title"] for item in client.get("/api/today-items").json()] == ["월말 정산"]
    assert client.post("/api/recurring-tasks", json={
        "title": "Bad", "cadence": "MONTHLY", "weekdays": [0], "start_date": "2026-01-31",
    }).status_code == 422


def test_today_items_can_be_reordered_only_as_a_complete_unique_list(client):
    ids = [client.post("/api/today-items", json={"title": title}).json()["id"]
           for title in ("첫째", "둘째", "셋째")]
    response = client.post("/api/today-items/reorder", json={"ordered_ids": ids[::-1]})
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == ids[::-1]
    assert [item["id"] for item in client.get("/api/today-items").json()] == ids[::-1]

    assert client.post("/api/today-items/reorder", json={"ordered_ids": ids[:2]}).status_code == 409
    assert client.post("/api/today-items/reorder", json={"ordered_ids": [ids[0], ids[0], ids[2]]}).status_code == 422
    assert [item["id"] for item in client.get("/api/today-items").json()] == ids[::-1]


def test_week_today_items_returns_prior_day_history(client):
    first = client.post("/api/today-items", json={"title": "월요일"}).json()
    client.app.state.service._now = NOW + timedelta(days=1)
    second = client.post("/api/today-items", json={"title": "화요일"}).json()
    response = client.get("/api/today-items/week")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [first["id"], second["id"]]
    assert [item["title"] for item in client.get("/api/today-items").json()] == ["화요일"]

def test_water_progress_and_add_saved_task_to_today(client):
    saved_task = task(client, title="냉장고 청소하기")
    added = client.post(f"/api/today-items/from-task/{saved_task['id']}", json={})
    assert added.status_code == 201
    assert added.json()["source"] == "TASK"
    assert added.json()["task_id"] == saved_task["id"]
    assert client.post(f"/api/today-items/from-task/{saved_task['id']}", json={}).status_code == 409

    item_id = added.json()["id"]
    completed = client.put(f"/api/today-items/{item_id}", json={"status": "COMPLETED"})
    assert completed.json()["status"] == "COMPLETED"
    assert client.get(f"/api/tasks/{saved_task['id']}").json()["status"] == "COMPLETED"

    client.put(f"/api/today-items/{item_id}", json={"status": "TODO"})
    assert client.get(f"/api/tasks/{saved_task['id']}").json()["status"] == "TODO"

    client.post("/api/recurring-tasks", json={"title": "물마시기", "cadence": "DAILY"})
    water = next(item for item in client.get("/api/today-items").json()
                 if item["title"] == "물마시기")
    for expected in range(1, 5):
        response = client.put(
            f"/api/today-items/{water['id']}", json={"status": "COMPLETED"}
        )
        assert response.status_code == 200
        assert response.json()["completion_count"] == expected
        assert response.json()["status"] == ("COMPLETED" if expected == 4 else "TODO")


@pytest.mark.parametrize("body", [
    {"title": "", "cadence": "DAILY"},
    {"title": "Bad", "cadence": "WEEKLY", "weekdays": []},
    {"title": "Bad", "cadence": "DAILY", "weekdays": [0]},
    {"title": "Bad", "cadence": "WEEKLY", "weekdays": [7]},
    {"title": "Bad", "cadence": "MONTHLY"},
    {"title": "Bad", "cadence": "DAILY", "api_key": SECRET},
])
def test_invalid_recurring_settings_do_not_write(client, body):
    response = client.post("/api/recurring-tasks", json=body)
    assert response.status_code == 422
    assert SECRET not in response.text
    assert client.get("/api/recurring-tasks").json() == []


@pytest.mark.parametrize("body", [{}, {"title": ""}, {"title": "x" * 121}, {"title": "x", "date": "2026-09-08"}])
def test_invalid_today_quick_item_does_not_write(client, body):
    response = client.post("/api/today-items", json=body)
    assert response.status_code == 422
    assert client.get("/api/today-items").json() == []


@pytest.mark.parametrize("change", [
    {"start_datetime": "2026-09-07T19:00:00"},
    {"end_datetime": START.isoformat()},
    {"fixed": False},
])
def test_invalid_schedule(client, change):
    response = client.post("/api/schedules", json=event(**change))
    assert response.status_code == 422
    assert client.get("/api/schedules").json() == []


def test_schedule_status_validation_and_missing_schedule(client):
    assert client.put("/api/schedules/1/status", json={"completed": "yes"}).status_code == 422
    assert client.put("/api/schedules/999/status", json={"completed": True}).status_code == 404


def test_body_settings_and_weight_records(client):
    assert client.get("/api/body/settings").json() == {
        "height_cm": 176.0, "daily_protein_target_g": 160.0, "daily_calorie_target_kcal": 1800.0}
    changed = client.put("/api/body/settings", json={"height_cm": 175.5, "daily_protein_target_g": 160})
    assert changed.status_code == 200 and changed.json() == {
        "height_cm": 175.5, "daily_protein_target_g": 160.0, "daily_calorie_target_kcal": 1800.0}
    assert client.put("/api/body/settings", json={"height_cm": 175.5, "daily_protein_target_g": 900}).status_code == 422

    created = client.post("/api/body/weights", json={
        "measured_on": NOW.date().isoformat(), "weight_kg": 72.4,
    })
    assert created.status_code == 201
    row = created.json()
    assert row["weight_kg"] == 72.4
    assert client.get("/api/body/weights").json() == [row]

    updated = client.post("/api/body/weights", json={
        "measured_on": NOW.date().isoformat(), "weight_kg": 71.9,
    })
    assert updated.status_code == 201 and updated.json()["id"] == row["id"]
    assert len(client.get("/api/body/weights").json()) == 1
    assert client.delete(f"/api/body/weights/{row['id']}").status_code == 204
    assert client.get("/api/body/weights").json() == []


@pytest.mark.parametrize("path,body", [
    ("/api/body/settings", {"height_cm": 20}),
    ("/api/body/weights", {"weight_kg": 0}),
    ("/api/body/weights", {"weight_kg": "heavy"}),
])
def test_body_input_validation(client, path, body):
    method = client.put if path.endswith("settings") else client.post
    assert method(path, json=body).status_code == 422


def test_preferences_validation_and_replacement(client):
    original = client.get("/api/preferences").json()
    assert original["timezone"] == "Asia/Seoul"
    response = client.put("/api/preferences", json={"max_daily_planning_minutes": 90})
    assert response.status_code == 200
    assert response.json()["max_daily_planning_minutes"] == 90
    assert response.json()["weekday_available_from"] == original["weekday_available_from"]
    invalid = client.put("/api/preferences", json={"weekday_available_from": "23:00"})
    assert invalid.status_code == 422
    assert client.get("/api/preferences").json()["max_daily_planning_minutes"] == 90


def test_linked_task_schedule_and_preferences_conflicts_rollback(client):
    row = task(client)
    service = client.app.state.service
    service.save_manual_plan(ManualPlanInput(task_id=row["id"], start_datetime=START))
    before = db_snapshot(client)
    responses = [
        client.delete(f"/api/tasks/{row['id']}"),
        client.put(f"/api/tasks/{row['id']}", json={"estimated_minutes": 30}),
        client.post("/api/schedules", json=event()),
        client.put("/api/preferences", json={"max_daily_planning_minutes": 30}),
    ]
    assert all(response.status_code == 409 for response in responses)
    assert db_snapshot(client) == before


def test_plan_queries_use_korean_day_and_week(client):
    row = task(client)
    service = client.app.state.service
    for offset in (0, 1, 7):
        service.save_manual_plan(ManualPlanInput(task_id=row["id"], start_datetime=START + timedelta(days=offset)))
    assert len(client.get("/api/plans").json()) == 3
    assert len(client.get("/api/plans/today").json()) == 1
    assert len(client.get("/api/plans/week").json()) == 2
    service._now = NOW + timedelta(days=7)
    assert len(client.get("/api/plans/today").json()) == 1
    assert len(client.get("/api/plans/week").json()) == 1
    assert client.post("/api/plans", json={}).status_code == 405


def test_plan_status_can_be_completed_and_reopened(client):
    row = task(client)
    plan = client.app.state.service.save_manual_plan(
        ManualPlanInput(task_id=row["id"], start_datetime=START)
    )

    completed = client.put(f"/api/plans/{plan['id']}/status", json={"status": "COMPLETED"})
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert client.get("/api/plans/today").json()[0]["status"] == "COMPLETED"

    reopened = client.put(f"/api/plans/{plan['id']}/status", json={"status": "PLANNED"})
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "PLANNED"
    assert client.get("/api/plans/today").json()[0]["status"] == "PLANNED"


def test_plan_status_rejects_invalid_value_and_missing_plan(client):
    assert client.put("/api/plans/1/status", json={"status": "DONE"}).status_code == 422
    assert client.put("/api/plans/999/status", json={"status": "COMPLETED"}).status_code == 404


def test_api_restart_persistence_and_lifecycle(tmp_path):
    path = tmp_path / "restart.db"
    app = create_app(path, now=NOW)
    assert not path.exists()  # No DB access during import/factory creation.
    with TestClient(app) as first:
        row = task(first)
    with TestClient(create_app(path, now=NOW)) as second:
        assert second.get(f"/api/tasks/{row['id']}").json()["title"] == "Exercise"


def test_agent_endpoint_uses_real_tool_loop_without_writes(client, monkeypatch):
    row = task(client)
    calls = [SimpleNamespace(type="function_call", name=name, arguments="{}", call_id=str(i))
             for i, name in enumerate(NAMES)]
    sdk = Mock()
    sdk.responses.create.side_effect = [
        SimpleNamespace(status="completed", output=calls, output_text="", usage=None),
        SimpleNamespace(status="completed", output=[], usage=None,
                        output_text=Proposal(explanation="Example", assignments=[
                            {"task_id": row["id"], "slot_id": START.isoformat()}]).model_dump_json()),
    ]
    manager = Mock()
    manager.__enter__ = Mock(return_value=sdk)
    manager.__exit__ = Mock(return_value=False)
    factory = Mock(return_value=manager)
    monkeypatch.setattr("app.main.OpenAI", factory)
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    before = db_snapshot(client)
    response = client.post("/api/agent/messages", json={"message": "Plan my week"})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "PENDING"
    assert len(response.json()["blocks"]) == 1
    assert SECRET not in response.text
    assert db_snapshot(client) == before
    assert factory.call_args.kwargs["api_key"] == SECRET
    assert SECRET not in str(sdk.responses.create.call_args_list)
    assert client.get("/api/agent/actions").json()[0]["id"] == response.json()["action_id"]


def test_agent_schedule_proposal_and_selected_approval_api(client):
    first = task(client)
    second = task(client, title="Study")
    client.app.state.agent_runner = lambda service, message: service.render_proposal(Proposal(
        explanation="결혼식과 두 계획", assignments=[
            {"task_id": first["id"], "slot_id": START.isoformat()},
            {"task_id": second["id"], "slot_id": (START + timedelta(hours=1)).isoformat()},
        ], schedules=[{
            "title": "동료 결혼식",
            "start_datetime": (START + timedelta(days=5, hours=-2)).isoformat(),
            "end_datetime": (START + timedelta(days=5)).isoformat(),
            "description": "종료 시각 미입력으로 2시간 가정", "fixed": True,
        }]))
    proposed = client.post("/api/agent/messages", json={"message": "계획해 줘"})
    assert proposed.status_code == 200, proposed.text
    body = proposed.json()
    assert body["schedules"][0]["title"] == "동료 결혼식"
    assert client.get("/api/schedules").json() == []

    approved = client.post(f"/api/agent/actions/{body['action_id']}/approve", json={
        "block_indexes": [1], "change_indexes": [], "schedule_indexes": [0],
    })
    assert approved.status_code == 200, approved.text
    assert len(client.get("/api/plans").json()) == 1
    assert client.get("/api/plans").json()[0]["task_id"] == second["id"]
    assert client.get("/api/schedules").json()[0]["title"] == "동료 결혼식"


@pytest.mark.parametrize("body", [{"message": ""}, {"message": "   "}, {"message": "x" * 4001},
                                   {"message": "Plan", "api_key": SECRET}])
def test_invalid_agent_message_no_invocation(client, body):
    runner = Mock()
    client.app.state.agent_runner = runner
    response = client.post("/api/agent/messages", json=body)
    assert response.status_code == 422
    assert SECRET not in response.text
    runner.assert_not_called()


def test_agent_not_configured_is_503(client):
    response = client.post("/api/agent/messages", json={"message": "Plan"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "agent_not_configured"


def test_upstream_error_is_sanitized(client, monkeypatch, caplog):
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    monkeypatch.setattr("app.main.OpenAI", Mock(side_effect=APIConnectionError(
        message=SECRET, request=httpx.Request("POST", "https://api.openai.com/v1/responses"))))
    response = client.post("/api/agent/messages", json={"message": "Plan"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "agent_connection_failed"
    assert SECRET not in response.text + caplog.text


@pytest.mark.parametrize("status,error_class", [(404, "NotFoundError"), (403, "PermissionDeniedError")])
def test_retired_model_is_reported_as_a_setting_problem(client, monkeypatch, caplog, status, error_class):
    import openai
    from app.main import AgentFailed, run_structured
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    failure = getattr(openai, error_class)(
        message=SECRET, response=httpx.Response(status, request=request), body=None)
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    monkeypatch.setenv("OPENAI_MODEL", "retired-model")
    monkeypatch.setattr("app.main.OpenAI", Mock(side_effect=failure))
    response = client.post("/api/agent/messages", json={"message": "Plan"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "agent_model_unavailable"
    assert "OPENAI_MODEL" in response.json()["error"]["message"]
    # The workout split and the diet review share the same mapping.
    with pytest.raises(AgentFailed) as raised:
        run_structured(Mock(), {}, "운동 부위 계획")
    assert raised.value.code == "agent_model_unavailable"
    assert SECRET not in response.text + caplog.text


def test_other_upstream_failures_log_only_type_and_status(client, monkeypatch, caplog):
    import openai
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    monkeypatch.setattr("app.main.OpenAI", Mock(side_effect=openai.InternalServerError(
        message=SECRET, response=httpx.Response(500, request=request), body=None)))
    response = client.post("/api/agent/messages", json={"message": "Plan"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "agent_upstream_failed"
    assert "openai_failed type=InternalServerError status=500" in caplog.text
    assert SECRET not in response.text + caplog.text


def test_malformed_agent_result_cannot_leak(client, monkeypatch, caplog):
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    manager = Mock()
    manager.__enter__ = Mock(return_value=Mock())
    manager.__exit__ = Mock(return_value=False)
    monkeypatch.setattr("app.main.OpenAI", Mock(return_value=manager))
    monkeypatch.setattr("app.main.PlanningAgent", Mock(return_value=Mock(run=Mock(side_effect=ValueError(SECRET)))))
    response = client.post("/api/agent/messages", json={"message": "Plan"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "agent_internal_validation"
    assert SECRET not in response.text + caplog.text


@pytest.mark.parametrize("exception,expected", [
    (RuntimeError(SECRET), 500),
    (OperationalError("private sql", {"api_key": SECRET}, Exception(SECRET)), 503),
])
def test_internal_errors_do_not_leak(client, monkeypatch, caplog, exception, expected):
    monkeypatch.setattr(client.app.state.service, "get_tasks", Mock(side_effect=exception))
    response = client.get("/api/tasks")
    assert response.status_code == expected
    assert SECRET not in response.text + caplog.text
    assert "private sql" not in response.text + caplog.text
    assert response.headers["cache-control"] == "no-store"


def test_openapi_and_docs_have_no_credentials(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    assert SECRET not in schema.text
    assert "/api/agent/actions/{action_id}/approve" in schema.json()["paths"]
    assert client.get("/docs").status_code == 200
    assert client.get("/api/preferences").headers["cache-control"] == "no-store"


def test_internal_token_protects_api_but_not_health(tmp_path, monkeypatch):
    token = "server-to-server-secret"
    monkeypatch.setenv("APP_INTERNAL_TOKEN", token)
    with TestClient(create_app(tmp_path / "protected.db", now=NOW)) as protected:
        assert protected.get("/health").json() == {"status": "ok"}
        denied = protected.get("/api/preferences")
        assert denied.status_code == 401
        assert denied.json()["error"]["code"] == "unauthorized"
        allowed = protected.get("/api/preferences", headers={"x-internal-token": token})
        assert allowed.status_code == 200


def test_response_validation_and_unknown_routes_are_sanitized(client, monkeypatch, caplog):
    monkeypatch.setattr(client.app.state.service, "get_tasks", Mock(return_value=[{"api_key": SECRET}]))
    response = client.get("/api/tasks")
    assert response.status_code == 500
    assert SECRET not in response.text + caplog.text
    assert client.get("/not-a-route").json()["error"]["code"] == "http_error"
    assert client.post("/api/plans", json={}).status_code == 405


def test_error_schema_matches_api_envelope(client):
    schema = client.get("/openapi.json").json()
    error_schema = schema["paths"]["/api/tasks"]["post"]["responses"]["422"]["content"]["application/json"]["schema"]
    assert error_schema["$ref"].endswith("/ErrorResponse")
