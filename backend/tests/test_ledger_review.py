from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import database as db
from app.diet import strict_schema
from app.errors import ConflictError
from app.inputs import LedgerEntryInput, SavingPlanCycleInput, SavingPlanInput, SavingPlanItemInput
from app.ledger_review import LedgerAnalysis
from app.main import create_app
from app.storage_service import DatabasePlanningService, next_pay_cycle_start

KST = ZoneInfo("Asia/Seoul")
NOW = datetime(2026, 12, 28, 21, 0, tzinfo=KST)
CYCLE = date(2026, 12, 25)


@pytest.fixture
def database(tmp_path):
    value = db.Database(tmp_path / "ledger-review.db")
    yield value
    value.close()


def spend(service, day, place, amount, necessity, category=None):
    return service.save_ledger_entry(LedgerEntryInput(
        entry_date=day, entry_type="EXPENSE", place=place, amount=amount, necessity=necessity, category=category))


def analysis(**changes):
    return LedgerAnalysis(**{
        "summary": "식대가 가장 컸습니다.", "biggest_issue": "배달 야식 23,000원",
        "good_points": ["운동화를 참았습니다."], "cut_candidates": ["배달 야식 23,000원"],
        "next_actions": ["배달은 주 1회로 줄이기"], **changes})


def test_next_pay_cycle_start_is_the_following_25th():
    assert next_pay_cycle_start(date(2026, 12, 25)) == date(2027, 1, 25)
    assert next_pay_cycle_start(date(2027, 1, 25)) == date(2027, 2, 25)
    assert next_pay_cycle_start(date(2027, 2, 25)) == date(2027, 3, 25)


def test_payload_carries_precomputed_totals_and_the_previous_cycle(database):
    service = DatabasePlanningService(database, now=NOW)
    spend(service, date(2026, 12, 10), "지난달 장보기", 58_000, "ESSENTIAL", "FOOD")
    spend(service, date(2026, 12, 25), "점심", 9_000, "ESSENTIAL", "FOOD")
    spend(service, date(2026, 12, 26), "배달 야식", 23_000, "AVOIDABLE", "FOOD")
    spend(service, date(2026, 12, 26), "택시", 14_000, "FLEXIBLE", "TRANSPORT")
    spend(service, date(2026, 12, 27), "편의점", 2_500, "AVOIDABLE")  # saved without a category
    service.save_ledger_entry(LedgerEntryInput(
        entry_date=date(2026, 12, 25), entry_type="INCOME", place="월급", amount=3_800_000))
    service.save_ledger_entry(LedgerEntryInput(
        entry_date=date(2026, 12, 27), entry_type="RESISTED", place="새 운동화", amount=129_000))
    service.save_saving_plan(SavingPlanInput(items=[
        SavingPlanItemInput(name="주택청약", amount=20_000), SavingPlanItemInput(name="MMF 통장", amount=1_200_000)]))
    check = service.start_saving_cycle(SavingPlanCycleInput(cycle_start=CYCLE))["cycles"][0]["checks"][0]
    service.set_saving_check(check["id"], True)

    payload = service.ledger_review_payload(CYCLE)
    assert (payload["cycle_start"], payload["cycle_end"], payload["today"]) == ("2026-12-25", "2027-01-24", "2026-12-28")
    assert (payload["cycle_in_progress"], payload["days_elapsed"], payload["days_total"]) == (True, 4, 31)
    # The ticked savings item was written to the ledger as savings.
    assert payload["totals"] == {"income": 3_800_000, "expense": 48_500, "saving": 20_000, "resisted": 129_000}
    assert payload["by_necessity"] == {"꼭 필요": 9_000, "줄일 수 있음": 14_000, "안 써도 됐음": 25_500}
    assert payload["by_category"] == [
        {"category": "식대", "total": 32_000, "count": 2, "꼭 필요": 9_000, "줄일 수 있음": 0, "안 써도 됐음": 23_000},
        {"category": "교통비", "total": 14_000, "count": 1, "꼭 필요": 0, "줄일 수 있음": 14_000, "안 써도 됐음": 0},
        {"category": "분류 없음", "total": 2_500, "count": 1, "꼭 필요": 0, "줄일 수 있음": 0, "안 써도 됐음": 2_500},
    ]
    assert payload["previous_cycle"]["cycle_start"] == "2026-11-25"
    assert payload["previous_cycle"]["totals"]["expense"] == 58_000
    assert [item["place"] for item in payload["expenses"]] == ["점심", "배달 야식", "택시", "편의점"]
    assert payload["expenses"][1] == {
        "date": "2026-12-26", "place": "배달 야식", "amount": 23_000, "category": "식대", "necessity": "안 써도 됐음"}
    assert payload["expenses_truncated"] is False
    assert payload["resisted"] == [{"date": "2026-12-27", "item": "새 운동화", "amount": 129_000}]
    assert payload["saving_plan"] == {"planned_total": 1_220_000, "completed_total": 20_000, "items": [
        {"name": "주택청약", "amount": 20_000, "completed": True},
        {"name": "MMF 통장", "amount": 1_200_000, "completed": False}]}

    # A finished cycle is reported as complete and without a plan or an earlier cycle.
    finished = DatabasePlanningService(database, now=datetime(2027, 2, 1, 9, 0, tzinfo=KST)).ledger_review_payload(
        date(2026, 11, 25))
    assert (finished["cycle_in_progress"], finished["days_elapsed"], finished["days_total"]) == (False, 30, 30)
    assert finished["previous_cycle"] is None and finished["saving_plan"] is None


def test_payload_keeps_the_largest_expenses_when_there_are_too_many(database, monkeypatch):
    monkeypatch.setattr("app.storage_service.MAX_REVIEW_EXPENSES", 2)
    service = DatabasePlanningService(database, now=NOW)
    for amount in (1_000, 30_000, 2_000, 50_000):
        spend(service, date(2026, 12, 26), f"지출 {amount}", amount, "FLEXIBLE", "ETC")
    payload = service.ledger_review_payload(CYCLE)
    assert payload["expenses_truncated"] is True
    assert [item["amount"] for item in payload["expenses"]] == [30_000, 50_000]
    assert payload["totals"]["expense"] == 83_000  # totals still cover every entry


def test_review_needs_expenses_and_a_started_cycle(database):
    service = DatabasePlanningService(database, now=NOW)
    service.save_ledger_entry(LedgerEntryInput(entry_type="INCOME", place="월급", amount=3_800_000))
    with pytest.raises(ConflictError, match="지출이 없습니다"):
        service.ledger_review_payload(CYCLE)
    with pytest.raises(ConflictError, match="25일"):
        service.ledger_review_payload(date(2026, 12, 1))
    with pytest.raises(ConflictError, match="아직"):
        service.ledger_review_payload(date(2027, 1, 25))
    with pytest.raises(ConflictError, match="아직"):
        service.save_ledger_analysis(date(2027, 1, 25), analysis())


def test_review_is_saved_per_cycle_and_replaced(database):
    service = DatabasePlanningService(database, now=NOW)
    spend(service, date(2026, 12, 26), "배달 야식", 23_000, "AVOIDABLE", "FOOD")
    spend(service, date(2026, 12, 10), "장보기", 58_000, "ESSENTIAL", "FOOD")
    assert service.list_ledger_reviews() == []
    first = service.save_ledger_analysis(CYCLE, analysis())
    assert (first["cycle_start"], first["expense_total"], first["expense_count"]) == ("2026-12-25", 23_000, 1)
    assert first["cut_candidates"] == ["배달 야식 23,000원"]
    service.save_ledger_analysis(date(2026, 11, 25), analysis(summary="지난 주기"))

    spend(service, date(2026, 12, 27), "택시", 14_000, "FLEXIBLE", "TRANSPORT")
    later = DatabasePlanningService(database, now=datetime(2026, 12, 29, 8, 0, tzinfo=KST))
    again = later.save_ledger_analysis(CYCLE, analysis(summary="다시 평가", good_points=[], cut_candidates=[]))
    assert again["id"] == first["id"] and again["created_at"] == first["created_at"]
    assert again["updated_at"] != first["updated_at"]
    assert (again["summary"], again["expense_total"], again["expense_count"]) == ("다시 평가", 37_000, 2)
    assert [item["cycle_start"] for item in later.list_ledger_reviews()] == ["2026-12-25", "2026-11-25"]


def test_analysis_is_bounded_and_fits_the_strict_schema():
    for bad in ({"summary": ""}, {"summary": "가" * 2001}, {"biggest_issue": "가" * 601},
                {"good_points": ["x"] * 7}, {"next_actions": ["x"] * 5}):
        with pytest.raises(ValidationError):
            analysis(**bad)
    with pytest.raises(ValidationError):
        LedgerAnalysis(summary="요약", biggest_issue="", good_points=[], cut_candidates=[], next_actions=[], extra="x")
    schema = strict_schema(LedgerAnalysis)
    assert schema["required"] == ["summary", "biggest_issue", "good_points", "cut_candidates", "next_actions"]
    assert schema["additionalProperties"] is False and "default" not in str(schema)


def test_ledger_review_api_uses_the_injected_runner(tmp_path):
    captured = []

    def runner(payload):
        captured.append(payload)
        return analysis(summary=f"지출 {payload['totals']['expense']}원을 살펴봤습니다.")

    app = create_app(tmp_path / "ledger-review-api.db", now=NOW, ledger_runner=runner)
    with TestClient(app) as client:
        assert client.get("/api/ledger/reviews").json() == []
        assert client.post("/api/ledger/reviews/analyze", json={"cycle_start": "2026-12-25"}).status_code == 409
        assert client.post("/api/ledger/reviews/analyze", json={}).status_code == 422
        assert captured == []  # nothing is sent to the model when there is nothing to review
        created = client.post("/api/ledger", json={
            "entry_date": "2026-12-26", "entry_type": "EXPENSE", "place": "배달 야식", "amount": 23000,
            "necessity": "AVOIDABLE", "category": "FOOD"})
        assert created.status_code == 201
        reviewed = client.post("/api/ledger/reviews/analyze", json={"cycle_start": "2026-12-25"})
        assert reviewed.status_code == 200, reviewed.text
        body = reviewed.json()
        assert body["summary"] == "지출 23000원을 살펴봤습니다." and body["expense_total"] == 23000
        assert len(captured) == 1 and captured[0]["expenses"][0]["place"] == "배달 야식"
        assert [item["id"] for item in client.get("/api/ledger/reviews").json()] == [body["id"]]
        assert client.post("/api/ledger/reviews/analyze", json={"cycle_start": "2027-01-25"}).status_code == 409


def test_ledger_review_without_an_openai_key_reports_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    app = create_app(tmp_path / "ledger-review-nokey.db", now=NOW)
    with TestClient(app) as client:
        client.post("/api/ledger", json={
            "entry_date": "2026-12-26", "entry_type": "EXPENSE", "place": "택시", "amount": 14000,
            "necessity": "FLEXIBLE", "category": "TRANSPORT"})
        response = client.post("/api/ledger/reviews/analyze", json={"cycle_start": "2026-12-25"})
        assert response.status_code == 503 and response.json()["error"]["code"]
        assert client.get("/api/ledger/reviews").json() == []


def test_card_bill_stays_out_of_the_review_payload(database):
    service = DatabasePlanningService(database, now=NOW)
    service.save_ledger_entry(LedgerEntryInput(entry_date=CYCLE, entry_type="INCOME", place="월급", amount=3_000_000))
    spend(service, CYCLE, "점심", 9_000, "ESSENTIAL", "FOOD")
    before = service.ledger_review_payload(CYCLE)
    service.save_ledger_entry(LedgerEntryInput(
        entry_date=CYCLE, entry_type="CARD_BILL", place="11월 사용분 카드값", amount=850_000))
    after = service.ledger_review_payload(CYCLE)
    assert after == before
    assert after["totals"] == {"income": 3_000_000, "expense": 9_000, "saving": 0, "resisted": 0}
    assert "카드값" not in str(after)

    # A cycle that holds only the card payment still has nothing to review.
    empty = DatabasePlanningService(database, now=datetime(2027, 1, 26, 9, 0, tzinfo=KST))
    empty.save_ledger_entry(LedgerEntryInput(
        entry_date=date(2027, 1, 25), entry_type="CARD_BILL", place="12월 카드값", amount=10_000))
    with pytest.raises(ConflictError, match="지출이 없습니다"):
        empty.ledger_review_payload(date(2027, 1, 25))
