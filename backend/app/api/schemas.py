from datetime import date
from typing import Literal

from pydantic import AwareDatetime, Field, field_validator, model_validator
from app.actions import Review
from app.inputs import BodySettingsInput, MealEntryInput, RecurringTaskInput, ScheduleInput, TodayItemInput, WeightRecordInput, WorkoutSessionInput, WorkoutSettingsInput, BucketItemInput, GratitudeEntryInput, LedgerEntryInput, AssetSnapshotInput
from app.models import Model, TaskFields
from app.planning import Preferences


class TaskCreate(TaskFields):
    status: Literal["TODO"] = "TODO"


class TaskUpdate(Model):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    estimated_minutes: int | None = Field(default=None, gt=0, le=120)
    priority: Literal["LOW", "MEDIUM", "HIGH"] | None = None
    start_date: date | None = None
    due_date: date | None = None
    status: Literal["TODO", "PLANNED", "COMPLETED"] | None = None
    category: str | None = Field(default=None, max_length=120)
    weekly_target_count: int | None = Field(default=None, ge=1, le=7)

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set:
            raise ValueError("Supply at least one field")
        if any(getattr(self, field) is None for field in self.model_fields_set - {"start_date", "due_date"}):
            raise ValueError("Only dates may be null")
        return self


class ScheduleResponse(ScheduleInput):
    id: int
    completed: bool


class ScheduleStatusUpdate(Model):
    completed: bool = Field(strict=True)


class PreferencesResponse(Preferences):
    timezone: Literal["Asia/Seoul"] = "Asia/Seoul"


class PlanResponse(Model):
    id: int
    task_id: int
    title: str
    start_datetime: AwareDatetime
    end_datetime: AwareDatetime
    status: Literal["PLANNED", "COMPLETED"]
    source: Literal["MANUAL", "AGENT"]
    created_at: AwareDatetime
    updated_at: AwareDatetime


class PlanStatusUpdate(Model):
    status: Literal["PLANNED", "COMPLETED"]


class AgentMessage(Model):
    message: str = Field(min_length=1, max_length=4000)


class AgentResponse(Review):
    status: Literal["PENDING", "PROPOSED_NOT_SAVED"]
    action_id: int | None


class EmptyDecision(Model):
    pass


class RecurringTaskResponse(RecurringTaskInput):
    id: int
    start_date: date
    created_at: AwareDatetime
    updated_at: AwareDatetime


class TodayItemResponse(Model):
    id: int
    title: str
    item_date: date
    status: Literal["TODO", "COMPLETED"]
    source: Literal["MANUAL", "RECURRING", "TASK"]
    recurrence_id: int | None
    task_id: int | None
    completion_count: int
    completion_target: int
    order_index: int
    created_at: AwareDatetime
    updated_at: AwareDatetime


class TodayItemUpdate(Model):
    status: Literal["TODO", "COMPLETED"]


class TodayItemsReorder(Model):
    ordered_ids: list[int] = Field(min_length=1, max_length=200)

    @field_validator("ordered_ids")
    @classmethod
    def validate_ids(cls, value):
        if any(identifier <= 0 for identifier in value) or len(set(value)) != len(value):
            raise ValueError("Today item identifiers must be unique positive integers")
        return value


class BodySettingsResponse(BodySettingsInput):
    pass


class WeightRecordResponse(WeightRecordInput):
    id: int
    measured_on: date
    created_at: AwareDatetime
    updated_at: AwareDatetime


class MealEntryResponse(MealEntryInput):
    id: int
    eaten_on: date
    nutrition_source: Literal["UNKNOWN", "MANUAL", "MEMORY", "GPT", "MIXED"]
    created_at: AwareDatetime
    updated_at: AwareDatetime


class FoodNutritionResponse(Model):
    id: int
    normalized_name: str
    display_name: str
    calories_kcal: float
    protein_g: float
    source: Literal["MANUAL", "GPT", "MIXED"]
    created_at: AwareDatetime
    updated_at: AwareDatetime


class DietReviewResponse(Model):
    id: int
    week_start: date
    summary: str
    good_points: list[str]
    avoid_foods: list[str]
    limit_foods: list[str]
    biggest_issue: str | None = None
    next_week_actions: list[str] | None = None
    total_calories_kcal: float
    average_daily_calories_kcal: float
    total_protein_g: float
    average_daily_protein_g: float
    created_at: AwareDatetime
    updated_at: AwareDatetime

class ErrorBody(Model):
    code: str
    message: str


class ErrorResponse(Model):
    error: ErrorBody


class GratitudeEntryResponse(GratitudeEntryInput):
    id: int
    entry_date: date
    created_at: AwareDatetime
    updated_at: AwareDatetime


class BucketItemResponse(BucketItemInput):
    id: int
    completed_on: date | None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class TasteItemResponse(Model):
    id: int
    kind: Literal["LIKE", "DISLIKE"]
    content: str
    created_at: AwareDatetime
    updated_at: AwareDatetime


class SupplementResponse(Model):
    id: int
    name: str
    # Set when it was removed from the daily list but kept for its history.
    archived_on: date | None
    created_at: AwareDatetime


class SupplementDayResponse(Model):
    record_date: date
    taken_ids: list[int]
    dizzy: bool | None


class SupplementSummaryResponse(Model):
    """Counts over the days that have a dizziness answer."""
    supplement_id: int
    taken_days: int
    taken_dizzy_days: int
    skipped_days: int
    skipped_dizzy_days: int


class SupplementStateResponse(Model):
    today: date
    supplements: list[SupplementResponse]
    days: list[SupplementDayResponse]
    summary: list[SupplementSummaryResponse]


class LedgerEntryResponse(LedgerEntryInput):
    id: int
    entry_date: date
    created_at: AwareDatetime
    updated_at: AwareDatetime


class LedgerReviewResponse(Model):
    id: int
    cycle_start: date
    summary: str
    biggest_issue: str
    good_points: list[str]
    cut_candidates: list[str]
    next_actions: list[str]
    # The cycle's expense total and count when it was reviewed.
    expense_total: int
    expense_count: int
    created_at: AwareDatetime
    updated_at: AwareDatetime


class SavingPlanItemResponse(Model):
    id: int
    name: str
    amount: int


class SavingPlanCheckResponse(Model):
    id: int
    name: str
    amount: int
    completed: bool
    completed_on: date | None
    # The ledger row this tick wrote, while it still exists.
    ledger_entry_id: int | None


class SavingPlanCycleResponse(Model):
    cycle_start: date
    checks: list[SavingPlanCheckResponse]


class SavingPlanStateResponse(Model):
    # The payday that opened the cycle in progress.
    current_cycle_start: date
    items: list[SavingPlanItemResponse]
    # Newest first; only cycles the owner started.
    cycles: list[SavingPlanCycleResponse]


class LedgerSettingsResponse(Model):
    start_date: date
    active: bool


class LedgerGoalResponse(Model):
    target_amount: int | None
    period_start: date
    period_end: date


class TodayPromptStatusUpdate(Model):
    completed: bool = Field(strict=True)


class AssetSnapshotResponse(AssetSnapshotInput):
    id: int
    created_at: AwareDatetime
    updated_at: AwareDatetime


class InjectionRecordResponse(Model):
    id: int
    injected_on: date
    # Days since the previous injection; null for the first record.
    gap_days: int | None


class InjectionStateResponse(Model):
    records: list[InjectionRecordResponse]
    interval_days: int
    next_due_date: date | None
    postponed_weeks: int
    upcoming_dates: list[date]


class PhotoResponse(Model):
    id: int
    caption: str
    order_index: int
    image_data: str
    created_at: AwareDatetime
    updated_at: AwareDatetime


class WorkoutSettingsResponse(WorkoutSettingsInput):
    pass


class WorkoutSessionResponse(WorkoutSessionInput):
    id: int
    week_start: date
    focus_source: Literal["NONE", "AI", "MANUAL"]
    strength_minutes: int
    cardio_minutes: int
    created_at: AwareDatetime
    updated_at: AwareDatetime


class WorkoutWeekResponse(Model):
    week_start: date
    summary: str | None
    planned_at: AwareDatetime | None
    sessions: list[WorkoutSessionResponse]
