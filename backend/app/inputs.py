"""Validated structured input for direct user writes, not Agent actions."""
import re
from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator
from app.models import Model
from app.planning import TimeRange


class ScheduleInput(Model):
    title: str = Field(min_length=1, max_length=120)
    start_datetime: datetime
    end_datetime: datetime
    description: str = Field(default="", max_length=2000)
    fixed: Literal[True] = True

    @model_validator(mode="after")
    def valid_range(self):
        span = TimeRange(self.start_datetime, self.end_datetime)
        self.start_datetime, self.end_datetime = span.start, span.end
        return self


class ManualPlanInput(Model):
    task_id: int = Field(gt=0)
    start_datetime: datetime

    @model_validator(mode="after")
    def valid_start(self):
        from app.planning import aware
        self.start_datetime = aware(self.start_datetime)
        return self


class RecurringTaskInput(Model):
    title: str = Field(min_length=1, max_length=120)
    cadence: Literal["DAILY", "WEEKLY", "MONTHLY"]
    weekdays: list[int] = Field(default_factory=list, max_length=7)
    start_date: date | None = None
    active: bool = True

    @field_validator("weekdays")
    @classmethod
    def valid_weekdays(cls, value):
        if any(day < 0 or day > 6 for day in value) or len(value) != len(set(value)):
            raise ValueError("Weekdays must be unique values from 0 to 6")
        return sorted(value)

    @model_validator(mode="after")
    def valid_cadence(self):
        if self.cadence == "DAILY" and self.weekdays:
            raise ValueError("Daily recurrence does not use weekdays")
        if self.cadence == "WEEKLY" and not self.weekdays:
            raise ValueError("Weekly recurrence needs at least one weekday")
        if self.cadence == "MONTHLY" and (self.weekdays or self.start_date is None):
            raise ValueError("Monthly recurrence needs a start date and no weekdays")
        return self


class TodayItemInput(Model):
    title: str = Field(min_length=1, max_length=120)


class GratitudeEntryInput(Model):
    entry_date: date | None = None
    content: str = Field(min_length=1, max_length=2000)


# The bucket list was requested for 2027; other years can be added later.
BUCKET_LIST_YEAR = 2027


class BucketItemInput(Model):
    title: str = Field(min_length=1, max_length=120)
    year: int = Field(default=BUCKET_LIST_YEAR, ge=2000, le=2100, strict=True)
    completed: bool = Field(default=False, strict=True)


class TasteItemInput(Model):
    # LIKE = something the owner likes, DISLIKE = something they dislike.
    kind: Literal["LIKE", "DISLIKE"]
    content: str = Field(min_length=1, max_length=200)


class SupplementInput(Model):
    name: str = Field(min_length=1, max_length=60)


class SupplementIntakeInput(Model):
    # Omitted means today (Asia/Seoul).
    record_date: date | None = None
    taken: bool = Field(strict=True)


class SupplementDayInput(Model):
    record_date: date | None = None
    # true/false answers "were you dizzy after that day's supplements?"; null takes the
    # answer back. Without a date it is about yesterday; today cannot be answered yet.
    dizzy: bool | None = Field(strict=True)


class LedgerEntryInput(Model):
    entry_date: date | None = None
    entry_type: Literal["EXPENSE", "INCOME", "SAVING", "RESISTED", "CARD_BILL"]
    place: str = Field(min_length=1, max_length=120)
    amount: int = Field(gt=0, le=1_000_000_000, strict=True)
    necessity: Literal["ESSENTIAL", "FLEXIBLE", "AVOIDABLE"] | None = None
    # What an expense was for. Optional so expenses from before categories existed
    # (and an older client) stay valid; the form asks for it on every new expense.
    category: Literal["FOOD", "TRANSPORT", "HOBBY", "SOCIAL", "ETC"] | None = None

    @model_validator(mode="after")
    def necessity_matches_type(self):
        if self.entry_type == "EXPENSE" and self.necessity is None:
            raise ValueError("Expense needs a necessity level")
        if self.entry_type != "EXPENSE" and self.necessity is not None:
            raise ValueError("Only an expense uses a necessity level")
        if self.entry_type != "EXPENSE" and self.category is not None:
            raise ValueError("Only an expense uses a category")
        return self


class SavingPlanItemInput(Model):
    name: str = Field(min_length=1, max_length=60)
    amount: int = Field(gt=0, le=1_000_000_000_000, strict=True)


class SavingPlanInput(Model):
    """The whole plan, in display order; saving replaces the previous plan."""
    items: list[SavingPlanItemInput] = Field(max_length=30)

    @model_validator(mode="after")
    def names_are_unique(self):
        names = [item.name.casefold() for item in self.items]
        if len(set(names)) != len(names):
            raise ValueError("Plan item names must be unique")
        return self


class LedgerReviewInput(Model):
    # The payday that opens the cycle to review, e.g. 2026-12-25.
    cycle_start: date


class SavingPlanCycleInput(Model):
    # The payday that opens the cycle, e.g. 2026-12-25.
    cycle_start: date


class LedgerGoalInput(Model):
    # Whole won the owner wants to keep in a year by skipping purchases.
    target_amount: int = Field(gt=0, le=1_000_000_000_000, strict=True)


class AssetSnapshotInput(Model):
    snapshot_date: date
    amount: int = Field(ge=0, le=1_000_000_000_000, strict=True)
    # Travel fund on that day; optional so older clients keep working.
    travel_amount: int = Field(default=0, ge=0, le=1_000_000_000_000, strict=True)


class InjectionRecordInput(Model):
    injected_on: date | None = None


class InjectionShiftInput(Model):
    # +1 postpones the next injection by a week, -1 takes one postponement back.
    weeks: Literal[1, -1]


PHOTO_DATA_URL = re.compile(r"^data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/]+=*$")
MAX_PHOTO_DATA_LENGTH = 600_000  # ~440 KB of image bytes after browser resizing


class PhotoInput(Model):
    caption: str = Field(default="", max_length=120)
    image_data: str = Field(min_length=30, max_length=MAX_PHOTO_DATA_LENGTH)

    @field_validator("image_data")
    @classmethod
    def valid_image(cls, value):
        if not PHOTO_DATA_URL.match(value):
            raise ValueError("Image must be a base64 data URL of type jpeg, png or webp")
        return value


class PhotoCaptionInput(Model):
    caption: str = Field(default="", max_length=120)


class PhotosReorderInput(Model):
    ordered_ids: list[int] = Field(min_length=1, max_length=10)

    @field_validator("ordered_ids")
    @classmethod
    def unique_ids(cls, value):
        if len(value) != len(set(value)) or any(item <= 0 for item in value):
            raise ValueError("Photo ids must be unique positive integers")
        return value


class BodySettingsInput(Model):
    height_cm: float = Field(gt=50, le=250, allow_inf_nan=False)
    daily_protein_target_g: float = Field(default=160, ge=0, le=500, allow_inf_nan=False)
    daily_calorie_target_kcal: float = Field(default=1800, ge=0, le=10000, allow_inf_nan=False)


class WeightRecordInput(Model):
    measured_on: date | None = None
    weight_kg: float = Field(ge=20, le=400, allow_inf_nan=False)


MuscleGroup = Literal["LEGS", "BACK", "CHEST", "SHOULDERS", "ARMS", "CORE", "FULL_BODY"]


def unique_muscle_groups(value):
    if len(value) != len(set(value)):
        raise ValueError("Muscle groups must be unique")
    return value


class WorkoutSettingsInput(Model):
    weekdays: list[int] = Field(default_factory=lambda: [0, 2, 4, 6], min_length=1, max_length=7)
    strength_minutes: int = Field(default=30, ge=0, le=180)
    cardio_minutes: int = Field(default=30, ge=0, le=180)

    @field_validator("weekdays")
    @classmethod
    def valid_weekdays(cls, value):
        if any(day < 0 or day > 6 for day in value) or len(value) != len(set(value)):
            raise ValueError("Weekdays must be unique values from 0 to 6")
        return sorted(value)

    @model_validator(mode="after")
    def has_duration(self):
        if self.strength_minutes + self.cardio_minutes == 0:
            raise ValueError("Workout needs a positive duration")
        return self


class WorkoutSessionInput(Model):
    session_date: date
    muscle_groups: list[MuscleGroup] = Field(default_factory=list, max_length=2)
    note: str = Field(default="", max_length=500)
    completed: bool = False

    @field_validator("muscle_groups")
    @classmethod
    def valid_groups(cls, value):
        return unique_muscle_groups(value)


class MealEntryInput(Model):
    eaten_on: date | None = None
    meal_type: Literal["BREAKFAST", "LUNCH", "DINNER", "SNACK"]
    food_name: str = Field(min_length=1, max_length=200)
    calories_kcal: float | None = Field(default=None, ge=0, le=5000, allow_inf_nan=False)
    protein_g: float | None = Field(default=None, ge=0, le=500, allow_inf_nan=False)
