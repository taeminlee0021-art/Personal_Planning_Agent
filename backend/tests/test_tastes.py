from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import database as db
from app.errors import ConflictError, NotFoundError
from app.inputs import TasteItemInput
from app.main import create_app
from app.storage_service import DatabasePlanningService

KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 27, 10, 0, tzinfo=KST)
LATER = datetime(2026, 12, 28, 21, 0, tzinfo=KST)


@pytest.fixture
def database(tmp_path):
    value = db.Database(tmp_path / "tastes.db")
    yield value
    value.close()


def test_likes_and_dislikes_are_kept_in_the_order_written(database):
    service = DatabasePlanningService(database, now=NOW)
    rain = service.save_taste_item(TasteItemInput(kind="LIKE", content="  비 오는 날 창가 자리  "))
    crowd = service.save_taste_item(TasteItemInput(kind="DISLIKE", content="사람 많은 곳"))
    walk = service.save_taste_item(TasteItemInput(kind="LIKE", content="아침 산책"))
    assert (rain["kind"], rain["content"]) == ("LIKE", "비 오는 날 창가 자리")
    assert [(item["id"], item["kind"]) for item in service.list_taste_items()] == [
        (rain["id"], "LIKE"), (crowd["id"], "DISLIKE"), (walk["id"], "LIKE")]

    # Rewording keeps the day it was first written; an item can also move to the other side.
    later = DatabasePlanningService(database, now=LATER)
    moved = later.save_taste_item(TasteItemInput(kind="DISLIKE", content="비 오는 날 외출"), rain["id"])
    assert (moved["id"], moved["kind"], moved["content"]) == (rain["id"], "DISLIKE", "비 오는 날 외출")
    assert moved["created_at"] == rain["created_at"] and moved["updated_at"] != rain["updated_at"]

    later.delete_taste_item(crowd["id"])
    assert [item["id"] for item in later.list_taste_items()] == [rain["id"], walk["id"]]
    with pytest.raises(NotFoundError):
        later.delete_taste_item(crowd["id"])
    with pytest.raises(NotFoundError):
        later.save_taste_item(TasteItemInput(kind="LIKE", content="없는 항목"), 999)


def test_the_same_thing_is_not_written_twice_on_one_side(database, monkeypatch):
    service = DatabasePlanningService(database, now=NOW)
    coffee = service.save_taste_item(TasteItemInput(kind="LIKE", content="Iced Americano"))
    with pytest.raises(ConflictError, match="이미 적어"):
        service.save_taste_item(TasteItemInput(kind="LIKE", content="iced americano"))
    # The other side may hold the same words, and saving an item unchanged is not a duplicate of itself.
    other = service.save_taste_item(TasteItemInput(kind="DISLIKE", content="Iced Americano"))
    assert service.save_taste_item(TasteItemInput(kind="LIKE", content="Iced Americano"), coffee["id"])["id"] == coffee["id"]
    with pytest.raises(ConflictError, match="이미 적어"):
        service.save_taste_item(TasteItemInput(kind="LIKE", content="Iced Americano"), other["id"])

    monkeypatch.setattr("app.storage_service.MAX_TASTE_ITEMS_PER_KIND", 2)
    service.save_taste_item(TasteItemInput(kind="LIKE", content="두 번째"))
    with pytest.raises(ConflictError, match="2개까지"):
        service.save_taste_item(TasteItemInput(kind="LIKE", content="세 번째"))
    assert service.save_taste_item(TasteItemInput(kind="LIKE", content="두 번째 수정"), coffee["id"])["content"] == "두 번째 수정"


def test_input_is_validated():
    for bad in ({"kind": "LIKE", "content": ""}, {"kind": "LIKE", "content": "   "},
                {"kind": "LIKE", "content": "가" * 201}, {"kind": "LOVE", "content": "커피"},
                {"content": "커피"}, {"kind": "LIKE", "content": "커피", "reason": "x"}):
        with pytest.raises(ValidationError):
            TasteItemInput(**bad)
    assert TasteItemInput(kind="DISLIKE", content="가" * 200).content == "가" * 200


def test_taste_api(tmp_path):
    app = create_app(tmp_path / "tastes-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.get("/api/tastes").json() == []
        assert client.post("/api/tastes", json={"kind": "LIKE", "content": ""}).status_code == 422
        assert client.post("/api/tastes", json={"kind": "MAYBE", "content": "커피"}).status_code == 422
        created = client.post("/api/tastes", json={"kind": "LIKE", "content": "조용한 카페"})
        assert created.status_code == 201, created.text
        identifier = created.json()["id"]
        duplicate = client.post("/api/tastes", json={"kind": "LIKE", "content": "조용한 카페"})
        assert duplicate.status_code == 409 and "이미 적어" in duplicate.json()["error"]["message"]
        assert client.post("/api/tastes", json={"kind": "DISLIKE", "content": "시끄러운 술자리"}).status_code == 201

        changed = client.put(f"/api/tastes/{identifier}", json={"kind": "LIKE", "content": "조용한 동네 카페"})
        assert changed.status_code == 200 and changed.json()["content"] == "조용한 동네 카페"
        assert client.put("/api/tastes/999", json={"kind": "LIKE", "content": "없음"}).status_code == 404
        assert [item["kind"] for item in client.get("/api/tastes").json()] == ["LIKE", "DISLIKE"]
        assert client.delete(f"/api/tastes/{identifier}").status_code == 204
        assert client.delete(f"/api/tastes/{identifier}").status_code == 404
        assert [item["content"] for item in client.get("/api/tastes").json()] == ["시끄러운 술자리"]
