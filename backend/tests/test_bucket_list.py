from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import database as db
from app.errors import NotFoundError
from app.inputs import BucketItemInput
from app.main import create_app
from app.storage_service import DatabasePlanningService

KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2027, 1, 3, 10, 0, tzinfo=KST)
LATER = datetime(2027, 3, 14, 21, 0, tzinfo=KST)


def test_items_default_to_2027_and_keep_the_day_they_were_achieved(tmp_path):
    database = db.Database(tmp_path / "bucket.db")
    try:
        service = DatabasePlanningService(database, now=NOW)
        marathon = service.save_bucket_item(BucketItemInput(title="  하프 마라톤 완주  "))
        trip = service.save_bucket_item(BucketItemInput(title="혼자 여행 가기"))
        assert (marathon["title"], marathon["year"], marathon["completed"], marathon["completed_on"]) == (
            "하프 마라톤 완주", 2027, False, None)
        assert [item["id"] for item in service.list_bucket_items()] == [marathon["id"], trip["id"]]

        later = DatabasePlanningService(database, now=LATER)
        done = later.save_bucket_item(BucketItemInput(title="하프 마라톤 완주", completed=True), marathon["id"])
        assert (done["id"], done["completed"], done["completed_on"]) == (marathon["id"], True, "2027-03-14")
        assert done["created_at"] == marathon["created_at"]

        # Renaming an achieved item months later keeps the original day.
        much_later = DatabasePlanningService(database, now=datetime(2027, 9, 1, 9, 0, tzinfo=KST))
        renamed = much_later.save_bucket_item(BucketItemInput(title="하프 마라톤", completed=True), marathon["id"])
        assert (renamed["title"], renamed["completed_on"]) == ("하프 마라톤", "2027-03-14")
        reopened = much_later.save_bucket_item(BucketItemInput(title="하프 마라톤"), marathon["id"])
        assert (reopened["completed"], reopened["completed_on"]) == (False, None)

        service.delete_bucket_item(trip["id"])
        assert [item["id"] for item in service.list_bucket_items()] == [marathon["id"]]
        with pytest.raises(NotFoundError):
            service.delete_bucket_item(trip["id"])
    finally:
        database.close()


def test_input_is_validated():
    for wrong in ({"title": "   "}, {"title": "가" * 121}, {"title": "책 쓰기", "year": 1999},
                  {"title": "책 쓰기", "year": "2027"}, {"title": "책 쓰기", "completed": "yes"},
                  {"title": "책 쓰기", "note": "extra"}):
        with pytest.raises(ValidationError):
            BucketItemInput(**wrong)
    assert BucketItemInput(title="내년 계획", year=2028).year == 2028


def test_bucket_list_api(tmp_path):
    app = create_app(tmp_path / "bucket-api.db", now=NOW)
    with TestClient(app) as client:
        assert client.get("/api/bucket-list").json() == []
        assert client.post("/api/bucket-list", json={"title": ""}).status_code == 422
        assert client.post("/api/bucket-list", json={"title": "책 쓰기", "completed": 1}).status_code == 422
        created = client.post("/api/bucket-list", json={"title": "책 한 권 쓰기"})
        assert created.status_code == 201
        item = created.json()
        assert (item["year"], item["completed"], item["completed_on"]) == (2027, False, None)
        done = client.put(f"/api/bucket-list/{item['id']}", json={"title": "책 한 권 쓰기", "completed": True})
        assert done.status_code == 200 and done.json()["completed_on"] == "2027-01-03"
        assert [entry["completed"] for entry in client.get("/api/bucket-list").json()] == [True]
        assert client.put("/api/bucket-list/999", json={"title": "없는 항목"}).status_code == 404
        assert client.delete(f"/api/bucket-list/{item['id']}").status_code == 204
        assert client.delete(f"/api/bucket-list/{item['id']}").status_code == 404
