import pytest


@pytest.fixture(autouse=True)
def isolate_deployment_environment(monkeypatch):
    """Local deployment secrets must not change deterministic test behavior."""
    monkeypatch.setenv("APP_INTERNAL_TOKEN", "")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("PLANNING_DATABASE_PATH", "")
    # Keep Today-list expectations in older tests stable; test_gratitude re-enables it.
    monkeypatch.setattr("app.storage_service.DAILY_GRATITUDE_PROMPT", False)
    # Same for the ledger nudge that opens on 2026-12-25; test_ledger re-enables it.
    monkeypatch.setattr("app.storage_service.DAILY_LEDGER_PROMPT", False)
    # The daily meal-log nudge is covered by test_diet_prompt.
    monkeypatch.setattr("app.storage_service.DAILY_DIET_PROMPT", False)
    # The daily supplement nudge is covered by test_supplements.
    monkeypatch.setattr("app.storage_service.DAILY_SUPPLEMENT_PROMPT", False)
    monkeypatch.setenv("LEDGER_START_DATE", "")
