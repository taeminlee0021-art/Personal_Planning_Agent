"""Transactional application services. Agent reads never perform plan writes."""
import os
from calendar import monthrange
from datetime import date, datetime, time, timedelta

from app import database as db
from app.errors import ConflictError, NotFoundError
from app.inputs import BodySettingsInput, ManualPlanInput, MealEntryInput, RecurringTaskInput, ScheduleInput, TodayItemInput, WeightRecordInput, WorkoutSessionInput, WorkoutSettingsInput, GratitudeEntryInput, BucketItemInput, SavingPlanInput, SavingPlanCycleInput, SupplementInput, SupplementIntakeInput, SupplementDayInput, LedgerEntryInput, LedgerGoalInput, AssetSnapshotInput, InjectionRecordInput, InjectionShiftInput, PhotoInput, PhotoCaptionInput
from app.diet import DietAnalysis
from app.inputs import TasteItemInput
from app.ledger_review import CATEGORY_LABELS, NECESSITY_LABELS, LedgerAnalysis
from app.workout import MUSCLE_GROUP_LABELS, WorkoutPlan
from app.models import Proposal, Task
from app.planning import KST, PlanBlock, Preferences, TimeRange, aware, daily_minutes, validate_plan
from app.services import PlanningSnapshot


GRATITUDE_PROMPT = "감사일기 쓰기"
# Tests for unrelated Today behavior switch the daily nudge off (see conftest).
DAILY_GRATITUDE_PROMPT = True

LEDGER_PROMPT = "가계부 쓰기"
DAILY_LEDGER_PROMPT = True
# The household ledger opens on the owner's 2026-12-25 payday. The optional
# LEDGER_START_DATE environment variable (ISO date) moves that day, for example
# to preview the feature locally before it opens.
DEFAULT_LEDGER_START_DATE = date(2026, 12, 25)


def ledger_start_date():
    raw = os.getenv("LEDGER_START_DATE", "").strip()
    try:
        return date.fromisoformat(raw) if raw else DEFAULT_LEDGER_START_DATE
    except ValueError:
        return DEFAULT_LEDGER_START_DATE


def pay_cycle_start(day):
    """The payday that opened the pay cycle containing ``day``."""
    if day.day >= LEDGER_PAY_DAY:
        return day.replace(day=LEDGER_PAY_DAY)
    previous_month_end = day.replace(day=1) - timedelta(days=1)
    return previous_month_end.replace(day=LEDGER_PAY_DAY)


def next_pay_cycle_start(start):
    """The payday after ``start``, which must itself be a payday."""
    return (start + timedelta(days=31)).replace(day=LEDGER_PAY_DAY)


MAX_TASTE_ITEMS_PER_KIND = 300

# Enough for a month of careful logging; the totals always cover every entry.
MAX_REVIEW_EXPENSES = 300
MAX_REVIEW_RESISTED = 50


def ledger_goal_period(today):
    """The piggy-bank year containing ``today``.

    Years run from the ledger's start day to the day before its next
    anniversary (25 December to 24 December by default), which matches twelve
    pay cycles. Before the ledger opens, the first year is returned.
    """
    start = ledger_start_date()

    def anniversary(year):
        try:
            return start.replace(year=year)
        except ValueError:  # a 29 February start in a common year
            return date(year, 2, 28)

    begin = anniversary(today.year)
    if begin > today:
        begin = anniversary(today.year - 1)
    begin = max(begin, start)
    return begin, anniversary(begin.year + 1) - timedelta(days=1)


# Daily nudge to log meals; like the ledger it is settled only by an explicit
# "기록 완료" on the diet tab, because one saved meal does not finish a day.
DIET_LOG_PROMPT = "식단 기록"
DAILY_DIET_PROMPT = True

# Daily nudge to tick off supplements. It completes once the owner has answered
# whether that day was dizzy, which is the point of keeping the record.
SUPPLEMENT_PROMPT = "영양제 기록"
DAILY_SUPPLEMENT_PROMPT = True
MAX_ACTIVE_SUPPLEMENTS = 30
SUPPLEMENT_HISTORY_DAYS = 90

# On each payday the ledger also asks for a total-assets snapshot; saving one
# for that date completes the prompt.
ASSET_PROMPT = "자산 기록"
LEDGER_PAY_DAY = 25

# Mounjaro schedule: the next injection is planned two weeks after the latest
# one, and the owner may push it back a week at a time to stretch the interval.
INJECTION_PROMPT = "마운자로 맞는 날"
INJECTION_INTERVAL_DAYS = 14
INJECTION_POSTPONE_DAYS = 7
MAX_INJECTION_POSTPONE_WEEKS = 26


def json_row(row):
    return {key: aware(value).isoformat() if isinstance(value, datetime) else
            value.isoformat() if hasattr(value, "isoformat") else value for key, value in row.items()}


def block(row):
    return PlanBlock(row["task_id"], TimeRange(row["start_datetime"], row["end_datetime"]))


def today_completion_target(title):
    compact = "".join(title.split())
    return 4 if "물" in compact and "마시" in compact else 1


def today_json_row(row):
    value = json_row(row)
    if value.get("task_id") is not None:
        value["source"] = "TASK"
    return value


def recurring_due(rule, item_date: date) -> bool:
    start = rule["start_date"]
    if item_date < start:
        return False
    if rule["cadence"] == "DAILY":
        return True
    if rule["cadence"] == "WEEKLY":
        return item_date.weekday() in rule["weekdays"]
    if rule["cadence"] == "MONTHLY":
        return item_date.day == min(start.day, monthrange(item_date.year, item_date.month)[1])
    return False


class DatabasePlanningService:
    persistent = True

    def __init__(self, database: db.Database, *, now=None):
        self.database = database
        self._now = aware(now) if now is not None else None
        with database.transaction(write=True) as repository:
            if not repository.list(db.preferences):
                repository.insert(db.preferences, {"id": 1, **Preferences().model_dump()})
            if not repository.list(db.body_settings):
                repository.insert(db.body_settings, {"id": 1, **BodySettingsInput(height_cm=176.0).model_dump()})
            if not repository.list(db.workout_settings):
                repository.insert(db.workout_settings, {"id": 1, **WorkoutSettingsInput().model_dump()})

    def current_time(self):
        return self._now if self._now is not None else datetime.now(KST)

    def _snapshot(self, repository):
        now = self.current_time()
        monday = now.date() - timedelta(days=now.weekday())
        start = datetime.combine(monday, time(), KST)
        end = start + timedelta(days=7)
        pref = repository.get(db.preferences, 1)
        pref.pop("id")
        return PlanningSnapshot(
            tasks=[Task.model_validate(row) for row in repository.list(db.tasks)],
            schedules=[json_row(row) for row in repository.list(
                db.schedules, db.schedules.c.start_datetime < end, db.schedules.c.end_datetime > start)],
            preferences=Preferences.model_validate(pref),
            current_plan=[block(row) for row in repository.list(
                db.plans, db.plans.c.start_datetime < end, db.plans.c.end_datetime > start)],
            now=now, mock_data=False,
        )

    def get_tasks(self):
        with self.database.transaction() as repository:
            return [json_row(row) for row in repository.list(db.tasks)]

    def get_task(self, identifier):
        with self.database.transaction() as repository:
            return Task.model_validate(repository.get(db.tasks, identifier))

    def add_task(self, title, minutes, priority="MEDIUM", count=1, *, description="", start_date=None, due_date=None, category="personal"):
        now = self.current_time()
        task = Task(id=1, title=title, estimated_minutes=minutes, priority=priority,
                    weekly_target_count=count, created_at=now, updated_at=now,
                    description=description, start_date=start_date, due_date=due_date, category=category)
        with self.database.transaction(write=True) as repository:
            return Task.model_validate(repository.insert(db.tasks, task.model_dump(exclude={"id"})))

    def update_task(self, identifier, **changes):
        allowed = {"title", "description", "estimated_minutes", "priority", "start_date", "due_date",
                   "status", "category", "weekly_target_count"}
        if changes.keys() - allowed:
            raise ConflictError("Unsupported task field")
        with self.database.transaction(write=True) as repository:
            old = repository.get(db.tasks, identifier)
            task = Task.model_validate({**old, **changes, "updated_at": self.current_time()})
            linked = repository.list(db.plans, db.plans.c.task_id == identifier)
            if "status" in changes and task.status != "COMPLETED":
                expected = "PLANNED" if any(row["status"] == "PLANNED" for row in linked) else "TODO"
                if task.status != expected:
                    raise ConflictError("Task status must agree with saved plans")
            # Keep already saved blocks stable; user can explicitly edit/delete them first.
            if linked and any(task.model_dump()[key] != old[key] for key in
                              ("estimated_minutes", "start_date", "due_date", "weekly_target_count")):
                raise ConflictError("Edit linked plans before changing duration, deadline or target")
            updated = Task.model_validate(repository.update(
                db.tasks, identifier, task.model_dump(exclude={"id"})))
            if "status" in changes:
                for item in repository.list(
                        db.today_items,
                        db.today_items.c.task_id == identifier,
                        db.today_items.c.item_date == self.current_time().date()):
                    completed = updated.status == "COMPLETED"
                    repository.update(db.today_items, item["id"], {
                        "status": "COMPLETED" if completed else "TODO",
                        "completion_count": item["completion_target"] if completed else 0,
                        "updated_at": self.current_time(),
                    })
            return updated

    def delete_task(self, identifier):
        with self.database.transaction(write=True) as repository:
            if repository.list(db.plans, db.plans.c.task_id == identifier):
                raise ConflictError("Delete linked plans before deleting this task")
            repository.delete(db.tasks, identifier)

    def get_fixed_schedules(self):
        with self.database.transaction() as repository:
            return self._snapshot(repository).get_fixed_schedules()

    def list_schedules(self):
        with self.database.transaction() as repository:
            return [json_row(row) for row in repository.list(db.schedules)]

    def save_schedule(self, value: ScheduleInput, identifier=None):
        value = ScheduleInput.model_validate(value.model_dump())
        with self.database.transaction(write=True) as repository:
            if identifier is not None:
                repository.get(db.schedules, identifier)
            span = TimeRange(value.start_datetime, value.end_datetime)
            if any(span.overlaps(block(row).time) for row in repository.list(db.plans)):
                raise ConflictError("Fixed schedule conflicts with a saved plan")
            row = (repository.insert(db.schedules, value.model_dump()) if identifier is None else
                   repository.update(db.schedules, identifier, value.model_dump()))
            return json_row(row)

    def set_schedule_completed(self, identifier, completed):
        with self.database.transaction(write=True) as repository:
            row = repository.update(db.schedules, identifier, {"completed": bool(completed)})
            return json_row(row)

    def delete_schedule(self, identifier):
        with self.database.transaction(write=True) as repository:
            repository.delete(db.schedules, identifier)

    def list_recurring_tasks(self):
        with self.database.transaction() as repository:
            return [json_row(row) for row in repository.list(db.recurring_tasks)]

    def save_recurring_task(self, value: RecurringTaskInput, identifier=None):
        value = RecurringTaskInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            old = repository.get(db.recurring_tasks, identifier) if identifier is not None else None
            values = {
                **value.model_dump(),
                "start_date": value.start_date or now.date(),
                "created_at": old["created_at"] if old else now,
                "updated_at": now,
            }
            row = (repository.insert(db.recurring_tasks, values) if old is None else
                   repository.update(db.recurring_tasks, identifier, values))
            return json_row(row)

    def delete_recurring_task(self, identifier):
        with self.database.transaction(write=True) as repository:
            repository.delete(db.recurring_tasks, identifier)

    def _materialize_today_items(self, repository, item_date):
        now = self.current_time()
        next_order = self._next_today_order(repository, item_date)
        existing = {
            row["recurrence_id"] for row in repository.list(
                db.today_items, db.today_items.c.item_date == item_date,
                db.today_items.c.recurrence_id.is_not(None)
            )
        }
        for rule in repository.list(db.recurring_tasks, db.recurring_tasks.c.active.is_(True)):
            due = recurring_due(rule, item_date)
            if due and rule["id"] not in existing:
                repository.insert(db.today_items, {
                    "title": rule["title"],
                    "item_date": item_date,
                    "status": "TODO",
                    "source": "RECURRING",
                    "recurrence_id": rule["id"],
                    "task_id": None,
                    "completion_count": 0,
                    "completion_target": today_completion_target(rule["title"]),
                    "order_index": next_order,
                    "created_at": now,
                    "updated_at": now,
                })
                next_order += 1
        # A task whose deadline is today joins the checklist by itself. Past days
        # are left alone, and one the owner removed today is not put back.
        if item_date == now.date():
            skipped = {row["task_id"] for row in repository.list(
                db.today_items, db.today_items.c.item_date == item_date,
                db.today_items.c.task_id.is_not(None))}
            skipped |= {row["task_id"] for row in repository.list(
                db.today_task_dismissals, db.today_task_dismissals.c.item_date == item_date)}
            for task in repository.list(db.tasks, db.tasks.c.due_date == item_date,
                                        db.tasks.c.status != "COMPLETED"):
                if task["id"] not in skipped:
                    repository.insert(db.today_items, self._task_today_values(
                        task, item_date, next_order, now))
                    next_order += 1
        # Protected prompts (no rule row): a daily gratitude nudge plus Sunday reviews.
        prompt_specs = ([(GRATITUDE_PROMPT, self._has_gratitude_entry(repository, item_date))]
                        if DAILY_GRATITUDE_PROMPT else [])
        if DAILY_LEDGER_PROMPT and item_date >= ledger_start_date():
            # Never auto-completed: only "작성 완료" on the ledger page settles it.
            prompt_specs.append((LEDGER_PROMPT, False))
            if item_date.day == LEDGER_PAY_DAY:
                prompt_specs.append((ASSET_PROMPT, bool(repository.list(
                    db.asset_snapshots, db.asset_snapshots.c.snapshot_date == item_date))))
        if DAILY_DIET_PROMPT:
            prompt_specs.append((DIET_LOG_PROMPT, False))
        if DAILY_SUPPLEMENT_PROMPT:
            # Never auto-completed: only "기록 완료" on the supplements page settles it.
            prompt_specs.append((SUPPLEMENT_PROMPT, False))
        # Shown on the planned day and, if nothing was decided, on later days too.
        # Only "today" gets one so that an overdue plan does not fill past days.
        injection_due = self._injection_schedule(repository)[2]
        if injection_due is not None and injection_due <= item_date == now.date():
            prompt_specs.append((INJECTION_PROMPT, False))
        if item_date.weekday() == 6:
            prompt_specs += [
                ("주간 식단 평가", bool(repository.list(
                    db.diet_reviews, db.diet_reviews.c.week_start == item_date - timedelta(days=6)))),
                ("몸무게 기록", bool(repository.list(
                    db.weight_records, db.weight_records.c.measured_on == item_date))),
            ]
        if prompt_specs:
            for title, completed in prompt_specs:
                prompts = repository.list(
                    db.today_items,
                    db.today_items.c.item_date == item_date,
                    db.today_items.c.source == "RECURRING",
                    db.today_items.c.recurrence_id.is_(None),
                    db.today_items.c.title == title,
                )
                if not prompts:
                    repository.insert(db.today_items, {
                        "title": title,
                        "item_date": item_date,
                        "status": "COMPLETED" if completed else "TODO",
                        "source": "RECURRING",
                        "recurrence_id": None,
                        "task_id": None,
                        "completion_count": 1 if completed else 0,
                        "completion_target": 1,
                        "order_index": next_order,
                        "created_at": now,
                        "updated_at": now,
                    })
                    next_order += 1

    @staticmethod
    def _task_today_values(task, item_date, order_index, now):
        return {
            "title": task["title"],
            "item_date": item_date,
            "status": "TODO",
            # MANUAL remains storage-compatible with the first local-only schema;
            # task_id makes the API representation a TASK item.
            "source": "MANUAL",
            "recurrence_id": None,
            "task_id": task["id"],
            "completion_count": 0,
            "completion_target": today_completion_target(task["title"]),
            "order_index": order_index,
            "created_at": now,
            "updated_at": now,
        }

    @staticmethod
    def _next_today_order(repository, item_date):
        rows = repository.list(db.today_items, db.today_items.c.item_date == item_date)
        return max((row["order_index"] for row in rows), default=0) + 1

    def list_today_items(self):
        item_date = self.current_time().date()
        with self.database.transaction(write=True) as repository:
            self._materialize_today_items(repository, item_date)
            rows = repository.list(db.today_items, db.today_items.c.item_date == item_date)
            normalized = []
            for row in rows:
                target = today_completion_target(row["title"])
                count = row["completion_count"]
                if row["status"] == "COMPLETED" and count == 0:
                    count = 1
                status = "COMPLETED" if count >= target else "TODO"
                if (target, count, status) != (
                        row["completion_target"], row["completion_count"], row["status"]):
                    row = repository.update(db.today_items, row["id"], {
                        "completion_target": target,
                        "completion_count": min(count, target),
                        "status": status,
                        "updated_at": self.current_time(),
                    })
                normalized.append(today_json_row(row))
            return sorted(normalized, key=lambda item: (item["order_index"], item["id"]))

    def list_week_today_items(self):
        item_date = self.current_time().date()
        week_start = item_date - timedelta(days=item_date.weekday())
        week_end = week_start + timedelta(days=7)
        with self.database.transaction(write=True) as repository:
            # Past days of the week also get their recurring rows so that Weekly
            # Plan can mark them complete retroactively. Future days stay virtual.
            for offset in range((item_date - week_start).days + 1):
                self._materialize_today_items(repository, week_start + timedelta(days=offset))
            rows = repository.list(
                db.today_items,
                db.today_items.c.item_date >= week_start,
                db.today_items.c.item_date < week_end,
            )
            return [today_json_row(row) for row in sorted(
                rows, key=lambda item: (item["item_date"], item["order_index"], item["id"])
            )]

    def create_today_item(self, value: TodayItemInput):
        value = TodayItemInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            row = repository.insert(db.today_items, {
                "title": value.title,
                "item_date": now.date(),
                "status": "TODO",
                "source": "MANUAL",
                "recurrence_id": None,
                "task_id": None,
                "completion_count": 0,
                "completion_target": today_completion_target(value.title),
                "order_index": self._next_today_order(repository, now.date()),
                "created_at": now,
                "updated_at": now,
            })
            return json_row(row)

    def create_today_item_from_task(self, identifier):
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            task = repository.get(db.tasks, identifier)
            if task["status"] == "COMPLETED":
                raise ConflictError("Completed task cannot be added to Today")
            if task["start_date"] and now.date() < task["start_date"]:
                raise ConflictError("Task has not reached its start date")
            existing = repository.list(
                db.today_items,
                db.today_items.c.item_date == now.date(),
                db.today_items.c.task_id == identifier,
            )
            if existing:
                raise ConflictError("Task is already in Today")
            return today_json_row(repository.insert(db.today_items, self._task_today_values(
                task, now.date(), self._next_today_order(repository, now.date()), now)))

    def reorder_today_items(self, ordered_ids):
        item_date = self.current_time().date()
        with self.database.transaction(write=True) as repository:
            self._materialize_today_items(repository, item_date)
            rows = repository.list(db.today_items, db.today_items.c.item_date == item_date)
            current_ids = {row["id"] for row in rows}
            if len(ordered_ids) != len(rows) or set(ordered_ids) != current_ids:
                raise ConflictError("Reorder must include every current Today item exactly once")
            now = self.current_time()
            for order_index, identifier in enumerate(ordered_ids, start=1):
                repository.update(db.today_items, identifier, {
                    "order_index": order_index,
                    "updated_at": now,
                })
            reordered = repository.list(db.today_items, db.today_items.c.item_date == item_date)
            return [today_json_row(row) for row in sorted(
                reordered, key=lambda item: (item["order_index"], item["id"])
            )]

    def update_today_item(self, identifier, status):
        if status not in {"TODO", "COMPLETED"}:
            raise ConflictError("Unsupported today item status")
        with self.database.transaction(write=True) as repository:
            item = repository.get(db.today_items, identifier)
            if status == "COMPLETED":
                count = min(item["completion_target"], item["completion_count"] + 1)
                next_status = "COMPLETED" if count >= item["completion_target"] else "TODO"
            else:
                count = 0
                next_status = "TODO"
            now = self.current_time()
            row = repository.update(db.today_items, identifier, {
                "status": next_status,
                "completion_count": count,
                "updated_at": now,
            })
            if item["task_id"] is not None:
                linked = repository.list(db.plans, db.plans.c.task_id == item["task_id"])
                task_status = ("COMPLETED" if next_status == "COMPLETED" else
                               "PLANNED" if any(plan["status"] == "PLANNED" for plan in linked) else "TODO")
                repository.update(db.tasks, item["task_id"], {
                    "status": task_status,
                    "updated_at": now,
                })
            return today_json_row(row)

    def delete_today_item(self, identifier):
        with self.database.transaction(write=True) as repository:
            item = repository.get(db.today_items, identifier)
            if item["task_id"] is not None:
                # Removing a deadline-day item is a decision for that day; remember it
                # so the automatic add does not bring the task straight back.
                task = repository.get(db.tasks, item["task_id"])
                dismissals = db.today_task_dismissals
                if task["due_date"] == item["item_date"] and not repository.list(
                        dismissals, dismissals.c.task_id == task["id"],
                        dismissals.c.item_date == item["item_date"]):
                    repository.insert(dismissals, {
                        "task_id": task["id"], "item_date": item["item_date"]})
            repository.delete(db.today_items, identifier)

    def get_body_settings(self):
        with self.database.transaction() as repository:
            return self._body_settings(repository)

    def save_body_settings(self, value: BodySettingsInput):
        value = BodySettingsInput.model_validate(value.model_dump())
        with self.database.transaction(write=True) as repository:
            repository.update(db.body_settings, 1, value.model_dump())
            return self._body_settings(repository)

    @staticmethod
    def _body_settings(repository):
        row = repository.get(db.body_settings, 1)
        return {
            "height_cm": row["height_cm"],
            "daily_protein_target_g": row["daily_protein_target_g"],
            "daily_calorie_target_kcal": row["daily_calorie_target_kcal"],
        }

    def list_weight_records(self):
        with self.database.transaction() as repository:
            return [json_row(row) for row in sorted(
                repository.list(db.weight_records), key=lambda item: item["measured_on"]
            )]

    def save_weight_record(self, value: WeightRecordInput):
        value = WeightRecordInput.model_validate(value.model_dump())
        now = self.current_time()
        measured_on = value.measured_on or now.date()
        with self.database.transaction(write=True) as repository:
            existing = repository.list(
                db.weight_records, db.weight_records.c.measured_on == measured_on
            )
            values = {
                "measured_on": measured_on,
                "weight_kg": value.weight_kg,
                "created_at": existing[0]["created_at"] if existing else now,
                "updated_at": now,
            }
            row = (repository.update(db.weight_records, existing[0]["id"], values)
                   if existing else repository.insert(db.weight_records, values))
            for prompt in repository.list(
                    db.today_items,
                    db.today_items.c.item_date == measured_on,
                    db.today_items.c.source == "RECURRING",
                    db.today_items.c.recurrence_id.is_(None),
                    db.today_items.c.title == "몸무게 기록"):
                repository.update(db.today_items, prompt["id"], {
                    "status": "COMPLETED", "completion_count": 1, "updated_at": now,
                })
            return json_row(row)

    def delete_weight_record(self, identifier):
        with self.database.transaction(write=True) as repository:
            row = repository.get(db.weight_records, identifier)
            repository.delete(db.weight_records, identifier)
            for prompt in repository.list(
                    db.today_items,
                    db.today_items.c.item_date == row["measured_on"],
                    db.today_items.c.source == "RECURRING",
                    db.today_items.c.recurrence_id.is_(None),
                    db.today_items.c.title == "몸무게 기록"):
                repository.update(db.today_items, prompt["id"], {
                    "status": "TODO", "completion_count": 0,
                    "updated_at": self.current_time(),
                })

    @staticmethod
    def _food_key(name):
        return " ".join(name.casefold().split())

    def _week_dates(self, target=None):
        target = target or self.current_time().date()
        start = target - timedelta(days=target.weekday())
        return start, start + timedelta(days=7)

    def _invalidate_diet_review(self, repository, eaten_on):
        week_start, week_end = self._week_dates(eaten_on)
        for review in repository.list(db.diet_reviews, db.diet_reviews.c.week_start == week_start):
            repository.delete(db.diet_reviews, review["id"])
        sunday = week_end - timedelta(days=1)
        for prompt in repository.list(
                db.today_items,
                db.today_items.c.item_date == sunday,
                db.today_items.c.title == "주간 식단 평가"):
            repository.update(db.today_items, prompt["id"], {
                "status": "TODO", "completion_count": 0, "updated_at": self.current_time(),
            })

    def list_meal_entries(self):
        week_start, week_end = self._week_dates()
        with self.database.transaction() as repository:
            rows = repository.list(
                db.meal_entries,
                db.meal_entries.c.eaten_on >= week_start,
                db.meal_entries.c.eaten_on < week_end,
            )
            return [json_row(row) for row in sorted(
                rows, key=lambda item: (item["eaten_on"], item["meal_type"], item["id"])
            )]

    def list_food_nutrition(self):
        with self.database.transaction() as repository:
            return [json_row(row) for row in repository.list(db.food_nutrition)]

    def save_meal_entry(self, value: MealEntryInput, identifier=None):
        value = MealEntryInput.model_validate(value.model_dump())
        now = self.current_time()
        eaten_on = value.eaten_on or now.date()
        with self.database.transaction(write=True) as repository:
            old = repository.get(db.meal_entries, identifier) if identifier is not None else None
            known = repository.list(
                db.food_nutrition,
                db.food_nutrition.c.normalized_name == self._food_key(value.food_name),
            )
            calories, protein = value.calories_kcal, value.protein_g
            user_supplied = calories is not None or protein is not None
            used_memory = False
            if known:
                if calories is None:
                    calories, used_memory = known[0]["calories_kcal"], True
                if protein is None:
                    protein, used_memory = known[0]["protein_g"], True
            if calories is None and protein is None:
                source = "UNKNOWN"
            elif calories is not None and protein is not None:
                source = "MIXED" if user_supplied and used_memory else "MEMORY" if used_memory else "MANUAL"
            else:
                source = "MANUAL"
            values = {
                "eaten_on": eaten_on, "meal_type": value.meal_type,
                "food_name": value.food_name, "calories_kcal": calories,
                "protein_g": protein, "nutrition_source": source,
                "created_at": old["created_at"] if old else now, "updated_at": now,
            }
            row = (repository.update(db.meal_entries, identifier, values) if old else
                   repository.insert(db.meal_entries, values))
            if not used_memory and calories is not None and protein is not None:
                catalog_values = {
                    "normalized_name": self._food_key(value.food_name),
                    "display_name": value.food_name, "calories_kcal": calories,
                    "protein_g": protein, "source": "MANUAL",
                    "created_at": known[0]["created_at"] if known else now, "updated_at": now,
                }
                if known:
                    repository.update(db.food_nutrition, known[0]["id"], catalog_values)
                else:
                    repository.insert(db.food_nutrition, catalog_values)
            if old and old["eaten_on"] != eaten_on:
                self._invalidate_diet_review(repository, old["eaten_on"])
            self._invalidate_diet_review(repository, eaten_on)
            return json_row(row)

    def delete_meal_entry(self, identifier):
        with self.database.transaction(write=True) as repository:
            row = repository.get(db.meal_entries, identifier)
            repository.delete(db.meal_entries, identifier)
            self._invalidate_diet_review(repository, row["eaten_on"])

    def get_diet_review(self):
        week_start, _ = self._week_dates()
        with self.database.transaction() as repository:
            rows = repository.list(db.diet_reviews, db.diet_reviews.c.week_start == week_start)
            return json_row(rows[0]) if rows else None

    def diet_analysis_payload(self):
        week_start, week_end = self._week_dates()
        with self.database.transaction() as repository:
            meals = repository.list(
                db.meal_entries,
                db.meal_entries.c.eaten_on >= week_start,
                db.meal_entries.c.eaten_on < week_end,
            )
            if not meals:
                raise ConflictError("이번 주에 기록된 식사가 없습니다.")
            weights = sorted(repository.list(db.weight_records, db.weight_records.c.measured_on <= self.current_time().date()),
                             key=lambda item: item["measured_on"])
            recorded_days = sorted({row["eaten_on"].isoformat() for row in meals})
            return {
                "week_start": week_start.isoformat(),
                "today": self.current_time().date().isoformat(),
                "recorded_days": recorded_days,
                "recorded_day_count": len(recorded_days),
                "height_cm": repository.get(db.body_settings, 1)["height_cm"],
                "daily_protein_target_g": repository.get(db.body_settings, 1)["daily_protein_target_g"],
                "daily_calorie_target_kcal": repository.get(db.body_settings, 1)["daily_calorie_target_kcal"],
                "daily_totals": self._daily_totals(meals),
                "latest_weight_kg": weights[-1]["weight_kg"] if weights else None,
                "latest_weight_date": weights[-1]["measured_on"].isoformat() if weights else None,
                "recent_weights": [{"date": row["measured_on"].isoformat(), "weight_kg": row["weight_kg"]}
                                   for row in weights[-8:]],
                "meals": [{
                    "entry_id": row["id"], "date": row["eaten_on"].isoformat(),
                    "meal_type": row["meal_type"], "food_name": row["food_name"],
                    "calories_kcal": row["calories_kcal"], "protein_g": row["protein_g"],
                    "needs_estimate": row["calories_kcal"] is None or row["protein_g"] is None,
                } for row in meals],
                "workouts": [{
                    "date": row["session_date"].isoformat(),
                    "strength_focus": [MUSCLE_GROUP_LABELS[group] for group in row["muscle_groups"]],
                    "strength_minutes": row["strength_minutes"],
                    "cardio_minutes": row["cardio_minutes"],
                    "completed": row["completed"],
                } for row in sorted(repository.list(
                    db.workout_sessions, db.workout_sessions.c.week_start == week_start,
                ), key=lambda item: item["session_date"])],
            }

    @staticmethod
    def _daily_totals(meals):
        """Deterministic per-day sums; unresolved entries are counted but not summed."""
        days = {}
        for row in meals:
            day = days.setdefault(row["eaten_on"].isoformat(), {
                "date": row["eaten_on"].isoformat(), "meals_logged": 0,
                "calories_kcal": 0.0, "protein_g": 0.0, "unresolved_entries": 0,
            })
            day["meals_logged"] += 1
            if row["calories_kcal"] is None or row["protein_g"] is None:
                day["unresolved_entries"] += 1
            day["calories_kcal"] += row["calories_kcal"] or 0
            day["protein_g"] += row["protein_g"] or 0
        return [days[key] for key in sorted(days)]

    def save_diet_analysis(self, analysis: DietAnalysis):
        analysis = DietAnalysis.model_validate(analysis)
        week_start, week_end = self._week_dates()
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            meals = repository.list(
                db.meal_entries,
                db.meal_entries.c.eaten_on >= week_start,
                db.meal_entries.c.eaten_on < week_end,
            )
            unresolved = {row["id"] for row in meals
                          if row["calories_kcal"] is None or row["protein_g"] is None}
            supplied = {item.entry_id for item in analysis.nutrition_estimates}
            if supplied != unresolved:
                raise ConflictError("식단 기록이 변경되었습니다. 다시 평가해 주세요.")
            estimates = {item.entry_id: item for item in analysis.nutrition_estimates}
            resolved = []
            for row in meals:
                if row["id"] in estimates:
                    estimate = estimates[row["id"]]
                    calories = row["calories_kcal"] if row["calories_kcal"] is not None else estimate.calories_kcal
                    protein = row["protein_g"] if row["protein_g"] is not None else estimate.protein_g
                    source = "GPT" if row["calories_kcal"] is None and row["protein_g"] is None else "MIXED"
                    row = repository.update(db.meal_entries, row["id"], {
                        "calories_kcal": calories, "protein_g": protein,
                        "nutrition_source": source, "updated_at": now,
                    })
                    known = repository.list(
                        db.food_nutrition,
                        db.food_nutrition.c.normalized_name == self._food_key(row["food_name"]),
                    )
                    catalog = {
                        "normalized_name": self._food_key(row["food_name"]),
                        "display_name": row["food_name"], "calories_kcal": calories,
                        "protein_g": protein, "source": source,
                        "created_at": known[0]["created_at"] if known else now, "updated_at": now,
                    }
                    if known:
                        repository.update(db.food_nutrition, known[0]["id"], catalog)
                    else:
                        repository.insert(db.food_nutrition, catalog)
                resolved.append(row)
            total_calories = sum(row["calories_kcal"] or 0 for row in resolved)
            total_protein = sum(row["protein_g"] or 0 for row in resolved)
            existing = repository.list(db.diet_reviews, db.diet_reviews.c.week_start == week_start)
            values = {
                "week_start": week_start, "summary": analysis.summary,
                "good_points": analysis.good_points, "avoid_foods": analysis.avoid_foods,
                "limit_foods": analysis.limit_foods,
                "biggest_issue": analysis.biggest_issue,
                "next_week_actions": analysis.next_week_actions,
                "total_calories_kcal": total_calories,
                "average_daily_calories_kcal": total_calories / 7,
                "total_protein_g": total_protein,
                "average_daily_protein_g": total_protein / 7,
                "created_at": existing[0]["created_at"] if existing else now, "updated_at": now,
            }
            review = (repository.update(db.diet_reviews, existing[0]["id"], values)
                      if existing else repository.insert(db.diet_reviews, values))
            sunday = week_end - timedelta(days=1)
            for prompt in repository.list(
                    db.today_items, db.today_items.c.item_date == sunday,
                    db.today_items.c.title == "주간 식단 평가"):
                repository.update(db.today_items, prompt["id"], {
                    "status": "COMPLETED", "completion_count": 1, "updated_at": now,
                })
            return json_row(review)

    @staticmethod
    def _workout_settings(repository):
        row = repository.get(db.workout_settings, 1)
        row.pop("id")
        return row

    def get_workout_settings(self):
        with self.database.transaction() as repository:
            return self._workout_settings(repository)

    def save_workout_settings(self, value: WorkoutSettingsInput):
        """Applies to weeks generated later; the current week keeps its sessions."""
        value = WorkoutSettingsInput.model_validate(value.model_dump())
        with self.database.transaction(write=True) as repository:
            repository.update(db.workout_settings, 1, value.model_dump())
            return self._workout_settings(repository)

    def _ensure_workout_week(self, repository, week_start):
        weeks = repository.list(db.workout_weeks, db.workout_weeks.c.week_start == week_start)
        if weeks:
            return weeks[0]
        now = self.current_time()
        week = repository.insert(db.workout_weeks, {
            "week_start": week_start, "summary": None, "planned_at": None, "created_at": now,
        })
        settings = self._workout_settings(repository)
        for weekday in settings["weekdays"]:
            session_date = week_start + timedelta(days=weekday)
            if not repository.list(db.workout_sessions, db.workout_sessions.c.session_date == session_date):
                repository.insert(db.workout_sessions, self._new_session(
                    week_start, session_date, settings, now))
        return week

    @staticmethod
    def _new_session(week_start, session_date, settings, now):
        return {
            "week_start": week_start, "session_date": session_date, "muscle_groups": [],
            "focus_source": "NONE", "note": "", "completed": False,
            "strength_minutes": settings["strength_minutes"],
            "cardio_minutes": settings["cardio_minutes"],
            "created_at": now, "updated_at": now,
        }

    def _workout_week_json(self, repository, week_start):
        week = self._ensure_workout_week(repository, week_start)
        sessions = repository.list(db.workout_sessions, db.workout_sessions.c.week_start == week_start)
        return {
            "week_start": week_start.isoformat(),
            "summary": week["summary"],
            "planned_at": aware(week["planned_at"]).isoformat() if week["planned_at"] else None,
            "sessions": [json_row(row) for row in sorted(sessions, key=lambda item: item["session_date"])],
        }

    def get_workout_week(self):
        week_start, _ = self._week_dates()
        with self.database.transaction(write=True) as repository:
            return self._workout_week_json(repository, week_start)

    def _check_session_date(self, repository, session_date, week_start, identifier=None):
        if not week_start <= session_date < week_start + timedelta(days=7):
            raise ConflictError("운동은 같은 주(월~일) 안에서만 옮길 수 있습니다.")
        clash = repository.list(db.workout_sessions, db.workout_sessions.c.session_date == session_date)
        if any(row["id"] != identifier for row in clash):
            raise ConflictError("그 날짜에는 이미 운동이 있습니다.")

    def create_workout_session(self, value: WorkoutSessionInput):
        value = WorkoutSessionInput.model_validate(value.model_dump())
        week_start, _ = self._week_dates()
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            self._ensure_workout_week(repository, week_start)
            self._check_session_date(repository, value.session_date, week_start)
            row = self._new_session(week_start, value.session_date, self._workout_settings(repository), now)
            row.update({
                "muscle_groups": value.muscle_groups, "note": value.note, "completed": value.completed,
                "focus_source": "MANUAL" if value.muscle_groups else "NONE",
            })
            return json_row(repository.insert(db.workout_sessions, row))

    def update_workout_session(self, identifier, value: WorkoutSessionInput):
        value = WorkoutSessionInput.model_validate(value.model_dump())
        with self.database.transaction(write=True) as repository:
            current = repository.get(db.workout_sessions, identifier)
            self._check_session_date(repository, value.session_date, current["week_start"], identifier)
            focus_source = current["focus_source"]
            if not value.muscle_groups:
                focus_source = "NONE"
            elif value.muscle_groups != current["muscle_groups"] or value.note != current["note"]:
                focus_source = "MANUAL"
            return json_row(repository.update(db.workout_sessions, identifier, {
                "session_date": value.session_date, "muscle_groups": value.muscle_groups,
                "note": value.note, "completed": value.completed,
                "focus_source": focus_source, "updated_at": self.current_time(),
            }))

    def delete_workout_session(self, identifier):
        with self.database.transaction(write=True) as repository:
            repository.delete(db.workout_sessions, identifier)

    def workout_plan_payload(self):
        week_start, _ = self._week_dates()
        history_start = week_start - timedelta(weeks=8)
        weekdays = "월화수목금토일"
        with self.database.transaction(write=True) as repository:
            self._ensure_workout_week(repository, week_start)
            current = sorted(repository.list(
                db.workout_sessions, db.workout_sessions.c.week_start == week_start,
            ), key=lambda item: item["session_date"])
            to_plan = [row for row in current if not row["completed"] and row["focus_source"] != "MANUAL"]
            if not to_plan:
                raise ConflictError("부위를 정할 미완료 운동이 없습니다.")
            history = sorted(repository.list(
                db.workout_sessions,
                db.workout_sessions.c.session_date >= history_start,
                db.workout_sessions.c.session_date < week_start,
            ), key=lambda item: item["session_date"])
            weights = sorted(repository.list(db.weight_records), key=lambda item: item["measured_on"])

            def describe(row):
                return {"date": row["session_date"].isoformat(),
                        "weekday": weekdays[row["session_date"].weekday()],
                        "muscle_groups": row["muscle_groups"]}

            settings = self._workout_settings(repository)
            return {
                "week_start": week_start.isoformat(),
                "strength_minutes": settings["strength_minutes"],
                "cardio_minutes": settings["cardio_minutes"],
                "muscle_group_options": MUSCLE_GROUP_LABELS,
                "sessions_to_plan": [{"session_id": row["id"], **describe(row)} for row in to_plan],
                "fixed_sessions": [{**describe(row), "completed": row["completed"]}
                                   for row in current if row not in to_plan],
                "history": [{**describe(row), "completed": row["completed"]} for row in history],
                "height_cm": repository.get(db.body_settings, 1)["height_cm"],
                "latest_weight_kg": weights[-1]["weight_kg"] if weights else None,
            }

    def save_workout_plan(self, plan: WorkoutPlan):
        plan = WorkoutPlan.model_validate(plan)
        week_start, _ = self._week_dates()
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            week = self._ensure_workout_week(repository, week_start)
            current = repository.list(db.workout_sessions, db.workout_sessions.c.week_start == week_start)
            expected = {row["id"] for row in current
                        if not row["completed"] and row["focus_source"] != "MANUAL"}
            if {item.session_id for item in plan.assignments} != expected:
                raise ConflictError("운동 일정이 변경되었습니다. 다시 요청해 주세요.")
            for item in plan.assignments:
                repository.update(db.workout_sessions, item.session_id, {
                    "muscle_groups": item.muscle_groups, "note": item.note,
                    "focus_source": "AI", "updated_at": now,
                })
            repository.update(db.workout_weeks, week["id"], {"summary": plan.summary, "planned_at": now})
            return self._workout_week_json(repository, week_start)

    @staticmethod
    def _has_gratitude_entry(repository, day):
        return bool(repository.list(db.gratitude_entries, db.gratitude_entries.c.entry_date == day))

    def _sync_gratitude_prompt(self, repository, day):
        """The daily prompt mirrors whether any entry exists for that date."""
        completed = self._has_gratitude_entry(repository, day)
        for prompt in repository.list(
                db.today_items,
                db.today_items.c.item_date == day,
                db.today_items.c.source == "RECURRING",
                db.today_items.c.recurrence_id.is_(None),
                db.today_items.c.title == GRATITUDE_PROMPT):
            if (prompt["status"] == "COMPLETED") != completed:
                repository.update(db.today_items, prompt["id"], {
                    "status": "COMPLETED" if completed else "TODO",
                    "completion_count": 1 if completed else 0,
                    "updated_at": self.current_time(),
                })

    def list_gratitude_entries(self):
        with self.database.transaction() as repository:
            rows = repository.list(db.gratitude_entries)
            return [json_row(row) for row in sorted(
                rows, key=lambda item: (item["entry_date"], item["id"]), reverse=True)]

    def save_gratitude_entry(self, value: GratitudeEntryInput, identifier=None):
        value = GratitudeEntryInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            existing = repository.get(db.gratitude_entries, identifier) if identifier is not None else None
            values = {
                "entry_date": value.entry_date or (existing["entry_date"] if existing else now.date()),
                "content": value.content,
                "created_at": existing["created_at"] if existing else now,
                "updated_at": now,
            }
            row = (repository.update(db.gratitude_entries, identifier, values) if existing
                   else repository.insert(db.gratitude_entries, values))
            if existing and existing["entry_date"] != values["entry_date"]:
                self._sync_gratitude_prompt(repository, existing["entry_date"])
            self._sync_gratitude_prompt(repository, values["entry_date"])
            return json_row(row)

    def delete_gratitude_entry(self, identifier):
        with self.database.transaction(write=True) as repository:
            row = repository.get(db.gratitude_entries, identifier)
            repository.delete(db.gratitude_entries, identifier)
            self._sync_gratitude_prompt(repository, row["entry_date"])

    @staticmethod
    def _bucket_row(row):
        return {**json_row(row), "completed": row["completed_on"] is not None}

    def list_bucket_items(self):
        with self.database.transaction() as repository:
            rows = repository.list(db.bucket_items)
            return [self._bucket_row(row) for row in sorted(rows, key=lambda item: (item["year"], item["id"]))]

    def save_bucket_item(self, value: BucketItemInput, identifier=None):
        value = BucketItemInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            existing = repository.get(db.bucket_items, identifier) if identifier is not None else None
            # The day it was first ticked off is kept when the title is edited later.
            achieved = (existing["completed_on"] if existing else None) or now.date()
            values = {
                "year": value.year,
                "title": value.title,
                "completed_on": achieved if value.completed else None,
                "created_at": existing["created_at"] if existing else now,
                "updated_at": now,
            }
            row = (repository.update(db.bucket_items, identifier, values) if existing
                   else repository.insert(db.bucket_items, values))
            return self._bucket_row(row)

    def delete_bucket_item(self, identifier):
        with self.database.transaction(write=True) as repository:
            repository.get(db.bucket_items, identifier)
            repository.delete(db.bucket_items, identifier)

    def list_taste_items(self):
        with self.database.transaction() as repository:
            return [json_row(row) for row in repository.list(db.taste_items)]

    def save_taste_item(self, value: TasteItemInput, identifier=None):
        value = TasteItemInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            existing = repository.get(db.taste_items, identifier) if identifier is not None else None
            same_side = [row for row in repository.list(db.taste_items, db.taste_items.c.kind == value.kind)
                         if row["id"] != identifier]
            # The same thing may be both liked and disliked, but not written twice on one side.
            if any(row["content"].casefold() == value.content.casefold() for row in same_side):
                raise ConflictError("이미 적어 둔 내용입니다.")
            if len(same_side) >= MAX_TASTE_ITEMS_PER_KIND:
                raise ConflictError(f"한쪽에 {MAX_TASTE_ITEMS_PER_KIND}개까지 적을 수 있습니다.")
            values = {"kind": value.kind, "content": value.content,
                      "created_at": existing["created_at"] if existing else now, "updated_at": now}
            row = (repository.update(db.taste_items, identifier, values) if existing
                   else repository.insert(db.taste_items, values))
            return json_row(row)

    def delete_taste_item(self, identifier):
        with self.database.transaction(write=True) as repository:
            repository.get(db.taste_items, identifier)
            repository.delete(db.taste_items, identifier)

    def _supplement_state(self, repository):
        today = self.current_time().date()
        rows = repository.list(db.supplements)
        taken = {}
        for intake in repository.list(db.supplement_intakes):
            taken.setdefault(intake["intake_date"], set()).add(intake["supplement_id"])
        answers = {row["record_date"]: row["dizzy"] for row in repository.list(db.supplement_days)}
        since = today - timedelta(days=SUPPLEMENT_HISTORY_DAYS - 1)
        summary = []
        for row in rows:
            own = {day for day, identifiers in taken.items() if row["id"] in identifiers}
            # Every answered day without a tick counts as "not taken", including days before it
            # was listed or after it was removed: those are the days to compare against.
            counts = {"supplement_id": row["id"], "taken_days": 0, "taken_dizzy_days": 0,
                      "skipped_days": 0, "skipped_dizzy_days": 0}
            for day, dizzy in answers.items():
                if day in own:
                    counts["taken_days"] += 1
                    counts["taken_dizzy_days"] += int(dizzy)
                else:
                    counts["skipped_days"] += 1
                    counts["skipped_dizzy_days"] += int(dizzy)
            summary.append(counts)
        return {
            "today": today.isoformat(),
            "supplements": [{"id": row["id"], "name": row["name"],
                             "archived_on": row["archived_on"].isoformat() if row["archived_on"] else None,
                             "created_at": aware(row["created_at"]).isoformat()} for row in rows],
            "days": [{"record_date": day.isoformat(), "taken_ids": sorted(taken.get(day, ())),
                      "dizzy": answers.get(day)}
                     for day in sorted(set(taken) | set(answers), reverse=True) if day >= since],
            "summary": summary,
        }

    def get_supplement_state(self):
        with self.database.transaction() as repository:
            return self._supplement_state(repository)

    def add_supplement(self, value: SupplementInput):
        value = SupplementInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            rows = repository.list(db.supplements)
            same = [row for row in rows if row["name"].casefold() == value.name.casefold()]
            if any(row["archived_on"] is None for row in same):
                raise ConflictError("이미 목록에 있는 영양제입니다.")
            if sum(row["archived_on"] is None for row in rows) >= MAX_ACTIVE_SUPPLEMENTS:
                raise ConflictError(f"영양제는 {MAX_ACTIVE_SUPPLEMENTS}개까지 등록할 수 있습니다.")
            if same:
                # Adding a removed name again brings it back together with its history.
                repository.update(db.supplements, same[-1]["id"], {
                    "name": value.name, "archived_on": None, "updated_at": now})
            else:
                repository.insert(db.supplements, {
                    "name": value.name, "archived_on": None, "created_at": now, "updated_at": now})
            return self._supplement_state(repository)

    def delete_supplement(self, identifier):
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            row = repository.get(db.supplements, identifier)
            if repository.list(db.supplement_intakes,
                               db.supplement_intakes.c.supplement_id == identifier):
                # Past checks are the evidence the owner is collecting, so keep them.
                if row["archived_on"] is None:
                    repository.update(db.supplements, identifier, {
                        "archived_on": now.date(), "updated_at": now})
            else:
                repository.delete(db.supplements, identifier)
            return self._supplement_state(repository)

    def _supplement_day(self, record_date):
        today = self.current_time().date()
        day = record_date or today
        if day > today:
            raise ConflictError("미래 날짜는 기록할 수 없습니다.")
        return day

    def set_supplement_intake(self, identifier, value: SupplementIntakeInput):
        value = SupplementIntakeInput.model_validate(value.model_dump())
        day = self._supplement_day(value.record_date)
        with self.database.transaction(write=True) as repository:
            row = repository.get(db.supplements, identifier)
            intakes = db.supplement_intakes
            existing = repository.list(intakes, intakes.c.supplement_id == identifier,
                                       intakes.c.intake_date == day)
            if value.taken and not existing:
                if row["archived_on"] is not None:
                    raise ConflictError("목록에서 뺀 영양제입니다. 다시 추가한 뒤 체크해 주세요.")
                repository.insert(intakes, {"supplement_id": identifier, "intake_date": day,
                                            "created_at": self.current_time()})
            elif not value.taken and existing:
                repository.delete(intakes, existing[0]["id"])
            return self._supplement_state(repository)

    def set_supplement_day(self, value: SupplementDayInput):
        value = SupplementDayInput.model_validate(value.model_dump())
        now = self.current_time()
        # Whether a day's supplements caused dizziness is only known the day after, so the
        # question is about yesterday unless another past day is named.
        day = self._supplement_day(value.record_date or now.date() - timedelta(days=1))
        answered = value.dizzy is not None
        if answered and day >= now.date():
            raise ConflictError("어지러웠는지는 다음 날부터 답할 수 있습니다.")
        with self.database.transaction(write=True) as repository:
            days = db.supplement_days
            existing = repository.list(days, days.c.record_date == day)
            if not answered:
                if existing:
                    repository.delete(days, existing[0]["id"])
            elif existing:
                repository.update(days, existing[0]["id"], {"dizzy": value.dizzy, "updated_at": now})
            else:
                repository.insert(days, {"record_date": day, "dizzy": value.dizzy, "updated_at": now})
            return self._supplement_state(repository)

    def get_ledger_settings(self):
        start = ledger_start_date()
        return {"start_date": start.isoformat(), "active": self.current_time().date() >= start}

    def _ledger_goal_state(self, row):
        begin, end = ledger_goal_period(self.current_time().date())
        return {"target_amount": row["target_amount"] if row else None,
                "period_start": begin.isoformat(), "period_end": end.isoformat()}

    def get_ledger_goal(self):
        with self.database.transaction() as repository:
            rows = repository.list(db.ledger_goal)
            return self._ledger_goal_state(rows[0] if rows else None)

    def save_ledger_goal(self, value: LedgerGoalInput):
        value = LedgerGoalInput.model_validate(value.model_dump())
        values = {"target_amount": value.target_amount, "updated_at": self.current_time()}
        with self.database.transaction(write=True) as repository:
            row = (repository.update(db.ledger_goal, 1, values) if repository.list(db.ledger_goal)
                   else repository.insert(db.ledger_goal, {"id": 1, **values}))
            return self._ledger_goal_state(row)

    def list_ledger_entries(self):
        with self.database.transaction() as repository:
            rows = repository.list(db.ledger_entries)
            return [json_row(row) for row in sorted(
                rows, key=lambda item: (item["entry_date"], item["id"]), reverse=True)]

    def save_ledger_entry(self, value: LedgerEntryInput, identifier=None):
        value = LedgerEntryInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            existing = repository.get(db.ledger_entries, identifier) if identifier is not None else None
            values = {
                "entry_date": value.entry_date or (existing["entry_date"] if existing else now.date()),
                "entry_type": value.entry_type,
                "place": value.place,
                "amount": value.amount,
                "necessity": value.necessity,
                "category": value.category,
                "created_at": existing["created_at"] if existing else now,
                "updated_at": now,
            }
            row = (repository.update(db.ledger_entries, identifier, values) if existing
                   else repository.insert(db.ledger_entries, values))
            return json_row(row)

    def delete_ledger_entry(self, identifier):
        with self.database.transaction(write=True) as repository:
            repository.get(db.ledger_entries, identifier)
            repository.delete(db.ledger_entries, identifier)
            # A savings tick that wrote this row stays ticked; it just loses the link.
            checks = db.saving_plan_checks
            for row in repository.list(checks, checks.c.ledger_entry_id == identifier):
                repository.update(checks, row["id"], {"ledger_entry_id": None})

    @staticmethod
    def _require_started_pay_cycle(cycle_start, today):
        if cycle_start.day != LEDGER_PAY_DAY:
            raise ConflictError(f"월급 주기는 매월 {LEDGER_PAY_DAY}일에 시작합니다.")
        if cycle_start > pay_cycle_start(today):
            raise ConflictError("아직 시작하지 않은 월급 주기입니다.")

    @staticmethod
    def _cycle_stats(entries):
        """Deterministic sums for one cycle; the model is told not to recompute them."""
        totals = {"income": 0, "expense": 0, "saving": 0, "resisted": 0}
        by_necessity = {label: 0 for label in NECESSITY_LABELS.values()}
        categories = {}
        for row in entries:
            # A card payment for purchases made before the ledger began is not this cycle's
            # spending, so it stays out of the statistics and of what the review is shown.
            if row["entry_type"] == "CARD_BILL":
                continue
            totals[row["entry_type"].lower()] += row["amount"]
            if row["entry_type"] != "EXPENSE":
                continue
            level = NECESSITY_LABELS[row["necessity"]]
            by_necessity[level] += row["amount"]
            category = categories.setdefault(row["category"], {
                "category": CATEGORY_LABELS[row["category"]], "total": 0, "count": 0,
                **{label: 0 for label in NECESSITY_LABELS.values()}})
            category["total"] += row["amount"]
            category["count"] += 1
            category[level] += row["amount"]
        return {"totals": totals, "by_necessity": by_necessity,
                "by_category": sorted(categories.values(), key=lambda item: -item["total"])}

    def ledger_review_payload(self, cycle_start):
        today = self.current_time().date()
        self._require_started_pay_cycle(cycle_start, today)
        cycle_end = next_pay_cycle_start(cycle_start) - timedelta(days=1)
        previous_start = pay_cycle_start(cycle_start - timedelta(days=1))
        with self.database.transaction() as repository:
            rows = sorted(repository.list(
                db.ledger_entries, db.ledger_entries.c.entry_date >= previous_start,
                db.ledger_entries.c.entry_date <= cycle_end,
            ), key=lambda item: (item["entry_date"], item["id"]))
            entries = [row for row in rows if row["entry_date"] >= cycle_start]
            previous = [row for row in rows if row["entry_date"] < cycle_start]
            expenses = [row for row in entries if row["entry_type"] == "EXPENSE"]
            if not expenses:
                raise ConflictError("이 월급 주기에 기록된 지출이 없습니다.")
            resisted = [row for row in entries if row["entry_type"] == "RESISTED"]
            checks = sorted(repository.list(
                db.saving_plan_checks, db.saving_plan_checks.c.cycle_start == cycle_start,
            ), key=lambda item: item["position"])
            in_progress = cycle_end >= today
            return {
                "cycle_start": cycle_start.isoformat(), "cycle_end": cycle_end.isoformat(),
                "today": today.isoformat(), "cycle_in_progress": in_progress,
                "days_elapsed": (min(today, cycle_end) - cycle_start).days + 1,
                "days_total": (cycle_end - cycle_start).days + 1,
                **self._cycle_stats(entries),
                "previous_cycle": {"cycle_start": previous_start.isoformat(),
                                   **self._cycle_stats(previous)} if previous else None,
                # The largest ones are kept when a cycle has more than the cap.
                "expenses_truncated": len(expenses) > MAX_REVIEW_EXPENSES,
                "expenses": [{
                    "date": row["entry_date"].isoformat(), "place": row["place"], "amount": row["amount"],
                    "category": CATEGORY_LABELS[row["category"]],
                    "necessity": NECESSITY_LABELS[row["necessity"]],
                } for row in sorted(
                    sorted(expenses, key=lambda item: -item["amount"])[:MAX_REVIEW_EXPENSES],
                    key=lambda item: (item["entry_date"], item["id"]))],
                "resisted": [{"date": row["entry_date"].isoformat(), "item": row["place"],
                              "amount": row["amount"]} for row in resisted[-MAX_REVIEW_RESISTED:]],
                "saving_plan": {
                    "planned_total": sum(row["amount"] for row in checks),
                    "completed_total": sum(row["amount"] for row in checks if row["completed"]),
                    "items": [{"name": row["name"], "amount": row["amount"],
                               "completed": row["completed"]} for row in checks],
                } if checks else None,
            }

    def list_ledger_reviews(self):
        with self.database.transaction() as repository:
            return [json_row(row) for row in sorted(
                repository.list(db.ledger_reviews), key=lambda item: item["cycle_start"], reverse=True)]

    def save_ledger_analysis(self, cycle_start, analysis: LedgerAnalysis):
        analysis = LedgerAnalysis.model_validate(analysis)
        now = self.current_time()
        self._require_started_pay_cycle(cycle_start, now.date())
        cycle_end = next_pay_cycle_start(cycle_start) - timedelta(days=1)
        with self.database.transaction(write=True) as repository:
            expenses = repository.list(
                db.ledger_entries, db.ledger_entries.c.entry_type == "EXPENSE",
                db.ledger_entries.c.entry_date >= cycle_start,
                db.ledger_entries.c.entry_date <= cycle_end)
            reviews = db.ledger_reviews
            existing = repository.list(reviews, reviews.c.cycle_start == cycle_start)
            values = {
                "cycle_start": cycle_start, "summary": analysis.summary,
                "biggest_issue": analysis.biggest_issue, "good_points": analysis.good_points,
                "cut_candidates": analysis.cut_candidates, "next_actions": analysis.next_actions,
                "expense_total": sum(row["amount"] for row in expenses),
                "expense_count": len(expenses),
                "created_at": existing[0]["created_at"] if existing else now, "updated_at": now,
            }
            row = (repository.update(reviews, existing[0]["id"], values) if existing
                   else repository.insert(reviews, values))
            return json_row(row)

    def _saving_plan_state(self, repository):
        cycles = {}
        for row in sorted(repository.list(db.saving_plan_checks), key=lambda item: item["position"]):
            cycles.setdefault(row["cycle_start"], []).append({
                "id": row["id"], "name": row["name"], "amount": row["amount"],
                "completed": row["completed"],
                "completed_on": row["completed_on"].isoformat() if row["completed_on"] else None,
                "ledger_entry_id": row["ledger_entry_id"],
            })
        return {
            "current_cycle_start": pay_cycle_start(self.current_time().date()).isoformat(),
            "items": [{"id": row["id"], "name": row["name"], "amount": row["amount"]}
                      for row in sorted(repository.list(db.saving_plan_items),
                                        key=lambda item: item["position"])],
            "cycles": [{"cycle_start": day.isoformat(), "checks": cycles[day]}
                       for day in sorted(cycles, reverse=True)],
        }

    def get_saving_plan(self):
        with self.database.transaction() as repository:
            return self._saving_plan_state(repository)

    def save_saving_plan(self, value: SavingPlanInput):
        value = SavingPlanInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            # The plan is small and edited as a whole, so it is simply rewritten.
            for row in repository.list(db.saving_plan_items):
                repository.delete(db.saving_plan_items, row["id"])
            for position, item in enumerate(value.items):
                repository.insert(db.saving_plan_items, {
                    "name": item.name, "amount": item.amount, "position": position,
                    "created_at": now, "updated_at": now})
            return self._saving_plan_state(repository)

    def start_saving_cycle(self, value: SavingPlanCycleInput):
        value = SavingPlanCycleInput.model_validate(value.model_dump())
        now = self.current_time()
        self._require_started_pay_cycle(value.cycle_start, now.date())
        with self.database.transaction(write=True) as repository:
            checks = db.saving_plan_checks
            if repository.list(checks, checks.c.cycle_start == value.cycle_start):
                raise ConflictError("이 월급 주기는 이미 시작했습니다.")
            items = sorted(repository.list(db.saving_plan_items), key=lambda item: item["position"])
            if not items:
                raise ConflictError("저축 계획을 먼저 만들어 주세요.")
            for position, item in enumerate(items):
                repository.insert(checks, {
                    "cycle_start": value.cycle_start, "name": item["name"], "amount": item["amount"],
                    "position": position, "completed": False, "completed_on": None,
                    "ledger_entry_id": None, "created_at": now, "updated_at": now})
            return self._saving_plan_state(repository)

    def set_saving_check(self, identifier, completed: bool):
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            row = repository.get(db.saving_plan_checks, identifier)
            if row["completed"] != completed:
                entry_id = None
                if completed:
                    # Ticking an item is the transfer itself, so it is written to the ledger as
                    # savings. A tick for an earlier cycle lands on that cycle's last day so the
                    # money is counted in the cycle it belongs to.
                    cycle_end = next_pay_cycle_start(row["cycle_start"]) - timedelta(days=1)
                    entry_id = repository.insert(db.ledger_entries, {
                        "entry_date": min(now.date(), cycle_end), "entry_type": "SAVING",
                        "place": row["name"], "amount": row["amount"], "necessity": None,
                        "category": None, "created_at": now, "updated_at": now})["id"]
                else:
                    self._delete_saving_entry(repository, row)
                repository.update(db.saving_plan_checks, identifier, {
                    "completed": completed, "completed_on": now.date() if completed else None,
                    "ledger_entry_id": entry_id, "updated_at": now})
            return self._saving_plan_state(repository)

    @staticmethod
    def _delete_saving_entry(repository, check):
        """Remove the ledger row a tick wrote, unless the owner already deleted it."""
        entries = db.ledger_entries
        if check["ledger_entry_id"] is not None:
            for entry in repository.list(entries, entries.c.id == check["ledger_entry_id"]):
                repository.delete(entries, entry["id"])

    def delete_saving_cycle(self, cycle_start):
        with self.database.transaction(write=True) as repository:
            checks = db.saving_plan_checks
            rows = repository.list(checks, checks.c.cycle_start == cycle_start)
            if not rows:
                raise NotFoundError("saving plan cycle not found")
            for row in rows:
                self._delete_saving_entry(repository, row)
                repository.delete(checks, row["id"])
            return self._saving_plan_state(repository)

    def _set_today_prompt_status(self, title, completed: bool):
        """Settle or reopen one of today's protected prompts from its own page."""
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            self._materialize_today_items(repository, now.date())
            prompts = repository.list(
                db.today_items,
                db.today_items.c.item_date == now.date(),
                db.today_items.c.source == "RECURRING",
                db.today_items.c.recurrence_id.is_(None),
                db.today_items.c.title == title)
            if not prompts:
                raise ConflictError(f"오늘의 ‘{title}’ 항목이 없습니다.")
            row = repository.update(db.today_items, prompts[0]["id"], {
                "status": "COMPLETED" if completed else "TODO",
                "completion_count": 1 if completed else 0,
                "updated_at": now,
            })
            return today_json_row(row)

    def set_ledger_today_status(self, completed: bool):
        """The ledger page's explicit "작성 완료" settles today's checklist prompt."""
        if self.current_time().date() < ledger_start_date():
            raise ConflictError("가계부는 아직 시작 전입니다.")
        return self._set_today_prompt_status(LEDGER_PROMPT, completed)

    def set_supplement_today_status(self, completed: bool):
        """The supplements page's explicit "기록 완료" settles today's checklist prompt."""
        return self._set_today_prompt_status(SUPPLEMENT_PROMPT, completed)

    def set_diet_today_status(self, completed: bool):
        """The diet tab's explicit "기록 완료" settles today's meal-log prompt."""
        return self._set_today_prompt_status(DIET_LOG_PROMPT, completed)

    @staticmethod
    def _protected_prompts(repository, title):
        return repository.list(
            db.today_items,
            db.today_items.c.source == "RECURRING",
            db.today_items.c.recurrence_id.is_(None),
            db.today_items.c.title == title)

    def list_asset_snapshots(self):
        with self.database.transaction() as repository:
            rows = repository.list(db.asset_snapshots)
            return [json_row(row) for row in sorted(rows, key=lambda item: item["snapshot_date"])]

    def _sync_asset_prompt(self, repository, day):
        completed = bool(repository.list(
            db.asset_snapshots, db.asset_snapshots.c.snapshot_date == day))
        for prompt in self._protected_prompts(repository, ASSET_PROMPT):
            if prompt["item_date"] == day and (prompt["status"] == "COMPLETED") != completed:
                repository.update(db.today_items, prompt["id"], {
                    "status": "COMPLETED" if completed else "TODO",
                    "completion_count": 1 if completed else 0,
                    "updated_at": self.current_time(),
                })

    def save_asset_snapshot(self, value: AssetSnapshotInput):
        """One total per date: saving the same date again replaces it."""
        value = AssetSnapshotInput.model_validate(value.model_dump())
        now = self.current_time()
        if value.snapshot_date > now.date():
            raise ConflictError("미래 날짜의 자산은 기록할 수 없습니다.")
        with self.database.transaction(write=True) as repository:
            existing = repository.list(
                db.asset_snapshots, db.asset_snapshots.c.snapshot_date == value.snapshot_date)
            values = {
                "snapshot_date": value.snapshot_date,
                "amount": value.amount,
                "travel_amount": value.travel_amount,
                "created_at": existing[0]["created_at"] if existing else now,
                "updated_at": now,
            }
            row = (repository.update(db.asset_snapshots, existing[0]["id"], values)
                   if existing else repository.insert(db.asset_snapshots, values))
            self._sync_asset_prompt(repository, value.snapshot_date)
            return json_row(row)

    def delete_asset_snapshot(self, identifier):
        with self.database.transaction(write=True) as repository:
            row = repository.get(db.asset_snapshots, identifier)
            repository.delete(db.asset_snapshots, identifier)
            self._sync_asset_prompt(repository, row["snapshot_date"])

    @staticmethod
    def _injection_schedule(repository):
        """Return (records oldest first, earliest next day, planned next day)."""
        rows = sorted(repository.list(db.injection_records), key=lambda item: item["injected_on"])
        if not rows:
            return rows, None, None
        base = rows[-1]["injected_on"] + timedelta(days=INJECTION_INTERVAL_DAYS)
        plans = repository.list(db.injection_plan)
        stored = plans[0]["next_due_date"] if plans else None
        return rows, base, stored if stored is not None and stored >= base else base

    @staticmethod
    def _store_injection_due(repository, next_due):
        if repository.list(db.injection_plan):
            repository.update(db.injection_plan, 1, {"next_due_date": next_due})
        else:
            repository.insert(db.injection_plan, {"id": 1, "next_due_date": next_due})

    def _sync_injection_prompts(self, repository):
        """Keep "마운자로 맞는 날" rows in step with the records and the plan."""
        rows, _, next_due = self._injection_schedule(repository)
        injected = {row["injected_on"] for row in rows}
        now = self.current_time()
        for prompt in self._protected_prompts(repository, INJECTION_PROMPT):
            day = prompt["item_date"]
            if day in injected:
                target = "COMPLETED"
            elif next_due is not None and day >= next_due:
                target = "TODO"
            else:
                # Postponed, or its injection record was removed.
                repository.delete(db.today_items, prompt["id"])
                continue
            if prompt["status"] != target:
                repository.update(db.today_items, prompt["id"], {
                    "status": target,
                    "completion_count": 1 if target == "COMPLETED" else 0,
                    "updated_at": now,
                })

    def _injection_state(self, repository):
        rows, base, next_due = self._injection_schedule(repository)
        records, previous = [], None
        for row in rows:
            day = row["injected_on"]
            records.append({
                "id": row["id"],
                "injected_on": day.isoformat(),
                "gap_days": (day - previous).days if previous is not None else None,
            })
            previous = day
        interval = timedelta(days=INJECTION_INTERVAL_DAYS)
        return {
            "records": records[::-1],
            "interval_days": INJECTION_INTERVAL_DAYS,
            "next_due_date": next_due.isoformat() if next_due else None,
            "postponed_weeks": (next_due - base).days // INJECTION_POSTPONE_DAYS if next_due else 0,
            "upcoming_dates": [(next_due + interval * index).isoformat() for index in range(3)] if next_due else [],
        }

    def get_injection_state(self):
        with self.database.transaction() as repository:
            return self._injection_state(repository)

    def record_injection(self, value: InjectionRecordInput):
        value = InjectionRecordInput.model_validate(value.model_dump())
        now = self.current_time()
        day = value.injected_on or now.date()
        if day > now.date():
            raise ConflictError("미래 날짜는 기록할 수 없습니다.")
        with self.database.transaction(write=True) as repository:
            if repository.list(db.injection_records, db.injection_records.c.injected_on == day):
                raise ConflictError("이미 기록한 날짜입니다.")
            repository.insert(db.injection_records, {"injected_on": day, "created_at": now})
            rows, _, _ = self._injection_schedule(repository)
            if rows[-1]["injected_on"] == day:
                # A new latest injection restarts the two-week count and clears postponements.
                self._store_injection_due(repository, day + timedelta(days=INJECTION_INTERVAL_DAYS))
            self._sync_injection_prompts(repository)
            return self._injection_state(repository)

    def delete_injection(self, identifier):
        with self.database.transaction(write=True) as repository:
            removed = repository.get(db.injection_records, identifier)
            was_latest = self._injection_schedule(repository)[0][-1]["id"] == removed["id"]
            repository.delete(db.injection_records, identifier)
            if was_latest:
                rows = self._injection_schedule(repository)[0]
                self._store_injection_due(repository, rows[-1]["injected_on"] + timedelta(
                    days=INJECTION_INTERVAL_DAYS) if rows else None)
            self._sync_injection_prompts(repository)
            return self._injection_state(repository)

    def shift_injection_due(self, value: InjectionShiftInput):
        """Postpone the planned injection by a week, or take one postponement back."""
        value = InjectionShiftInput.model_validate(value.model_dump())
        with self.database.transaction(write=True) as repository:
            _, base, next_due = self._injection_schedule(repository)
            if next_due is None:
                raise ConflictError("먼저 맞은 날짜를 기록해 주세요.")
            shifted = next_due + timedelta(days=INJECTION_POSTPONE_DAYS * value.weeks)
            if shifted < base:
                raise ConflictError("미룬 적이 없어 더 당길 수 없습니다.")
            if (shifted - base).days // INJECTION_POSTPONE_DAYS > MAX_INJECTION_POSTPONE_WEEKS:
                raise ConflictError("더 이상 미룰 수 없습니다.")
            self._store_injection_due(repository, shifted)
            self._sync_injection_prompts(repository)
            return self._injection_state(repository)

    MAX_PHOTOS = 10

    @staticmethod
    def _sorted_photos(rows):
        return [json_row(row) for row in sorted(rows, key=lambda item: (item["order_index"], item["id"]))]

    def list_photos(self):
        with self.database.transaction() as repository:
            return self._sorted_photos(repository.list(db.photos))

    def add_photo(self, value: PhotoInput):
        value = PhotoInput.model_validate(value.model_dump())
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            rows = repository.list(db.photos)
            if len(rows) >= self.MAX_PHOTOS:
                raise ConflictError(f"사진은 최대 {self.MAX_PHOTOS}장까지 저장할 수 있습니다.")
            order_index = max((row["order_index"] for row in rows), default=-1) + 1
            row = repository.insert(db.photos, {
                "caption": value.caption, "order_index": order_index, "image_data": value.image_data,
                "created_at": now, "updated_at": now,
            })
            return json_row(row)

    def update_photo_caption(self, identifier, value: PhotoCaptionInput):
        value = PhotoCaptionInput.model_validate(value.model_dump())
        with self.database.transaction(write=True) as repository:
            row = repository.update(db.photos, identifier, {"caption": value.caption, "updated_at": self.current_time()})
            return json_row(row)

    def reorder_photos(self, ordered_ids):
        now = self.current_time()
        with self.database.transaction(write=True) as repository:
            rows = repository.list(db.photos)
            if sorted(ordered_ids) != sorted(row["id"] for row in rows):
                raise ConflictError("Photo order must list every saved photo exactly once")
            for index, identifier in enumerate(ordered_ids):
                repository.update(db.photos, identifier, {"order_index": index, "updated_at": now})
            return self._sorted_photos(repository.list(db.photos))

    def delete_photo(self, identifier):
        with self.database.transaction(write=True) as repository:
            repository.delete(db.photos, identifier)

    def get_preferences(self):
        with self.database.transaction() as repository:
            pref = repository.get(db.preferences, 1)
            pref.pop("id")
            return {**Preferences.model_validate(pref).model_dump(mode="json"), "timezone": "Asia/Seoul"}

    def save_preferences(self, value: Preferences):
        value = Preferences.model_validate(value.model_dump())
        with self.database.transaction(write=True) as repository:
            existing = [block(row) for row in repository.list(db.plans)]
            future = [item for item in existing if item.time.end > self.current_time()]
            for item in future:
                window = value.window(item.time.start.date())
                if item.time.start < window.start or item.time.end > window.end:
                    raise ConflictError("Preferences would invalidate a saved plan")
            for day in {item.time.start.date() for item in future}:
                if daily_minutes(day, existing) > value.max_daily_planning_minutes:
                    raise ConflictError("Preferences would exceed the daily planning limit")
            repository.update(db.preferences, 1, value.model_dump())
        return {**value.model_dump(mode="json"), "timezone": "Asia/Seoul"}

    def get_current_plan(self):
        with self.database.transaction() as repository:
            snapshot = self._snapshot(repository)
            start = datetime.combine(snapshot.monday, time(), KST)
            return [json_row(row) for row in repository.list(
                db.plans, db.plans.c.start_datetime < start + timedelta(days=7),
                db.plans.c.end_datetime > start)]

    def get_today_plan(self):
        now = self.current_time()
        start = datetime.combine(now.date(), time(), KST)
        with self.database.transaction() as repository:
            return [json_row(row) for row in repository.list(
                db.plans, db.plans.c.start_datetime < start + timedelta(days=1),
                db.plans.c.end_datetime > start)]

    def list_plans(self):
        with self.database.transaction() as repository:
            return [json_row(row) for row in repository.list(db.plans)]

    def get_available_time_slots(self):
        with self.database.transaction() as repository:
            return self._snapshot(repository).get_available_time_slots()

    def render_proposal(self, proposal: Proposal):
        from app.actions import render_review
        with self.database.transaction() as repository:
            return render_review(self, repository, proposal)

    def save_manual_plan(self, value: ManualPlanInput, identifier=None):
        value = ManualPlanInput.model_validate(value.model_dump())
        with self.database.transaction(write=True) as repository:
            task = Task.model_validate(repository.get(db.tasks, value.task_id))
            span = TimeRange(value.start_datetime,
                             value.start_datetime + timedelta(minutes=task.estimated_minutes))
            start = span.start.date() - timedelta(days=span.start.weekday())
            week_start = datetime.combine(start, time(), KST)
            week_end = week_start + timedelta(days=7)
            old = repository.get(db.plans, identifier) if identifier is not None else None
            if old and old["status"] == "COMPLETED":
                raise ConflictError("Completed plan cannot be moved")
            existing_rows = repository.list(
                db.plans, db.plans.c.start_datetime < week_end, db.plans.c.end_datetime > week_start)
            existing = [block(row) for row in existing_rows if row["id"] != identifier]
            schedules = [TimeRange(row["start_datetime"], row["end_datetime"])
                         for row in repository.list(db.schedules)]
            pref = repository.get(db.preferences, 1)
            pref.pop("id")
            validate_plan([PlanBlock(task.id, span)], [task], start, self.current_time(),
                          Preferences.model_validate(pref), schedules, existing)
            now = self.current_time()
            values = {"task_id": task.id, "title": task.title, "start_datetime": span.start,
                      "end_datetime": span.end, "status": "PLANNED", "source": "MANUAL",
                      "created_at": old["created_at"] if old else now, "updated_at": now}
            row = (repository.insert(db.plans, values) if identifier is None else
                   repository.update(db.plans, identifier, values))
            repository.update(db.tasks, task.id, {"status": "PLANNED", "updated_at": now})
            if old and old["task_id"] != task.id:
                self._refresh_task_status(repository, old["task_id"])
            return json_row(row)

    def _refresh_task_status(self, repository, task_id):
        task = repository.get(db.tasks, task_id)
        if task["status"] != "COMPLETED":
            remaining = repository.list(db.plans, db.plans.c.task_id == task_id,
                                        db.plans.c.status == "PLANNED")
            repository.update(db.tasks, task_id, {
                "status": "PLANNED" if remaining else "TODO", "updated_at": self.current_time()})

    def delete_plan(self, identifier):
        with self.database.transaction(write=True) as repository:
            old = repository.get(db.plans, identifier)
            repository.delete(db.plans, identifier)
            self._refresh_task_status(repository, old["task_id"])

    def complete_plan(self, identifier):
        return self.set_plan_status(identifier, "COMPLETED")

    def set_plan_status(self, identifier, status):
        if status not in {"PLANNED", "COMPLETED"}:
            raise ValueError("Plan status must be PLANNED or COMPLETED")
        with self.database.transaction(write=True) as repository:
            row = repository.update(db.plans, identifier, {
                "status": status, "updated_at": self.current_time()})
            self._refresh_task_status(repository, row["task_id"])
            return json_row(row)
