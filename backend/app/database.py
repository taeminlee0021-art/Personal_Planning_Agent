"""SQLAlchemy persistence; no database operations are exposed as Agent tools."""
from contextlib import contextmanager
from datetime import timezone
from pathlib import Path

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, Date, DateTime, Float, ForeignKey, Integer,
    MetaData, String, Table, Text, Time, URL, JSON, UniqueConstraint, create_engine, event, inspect, select,
)
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlalchemy.types import TypeDecorator
from app.errors import NotFoundError


class UTCDateTime(TypeDecorator):
    """Store UTC and restore an aware UTC value on every supported database."""
    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(DateTime(timezone=dialect.name != "sqlite"))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timezone-aware datetime required")
        value = value.astimezone(timezone.utc)
        return value.replace(tzinfo=None) if dialect.name == "sqlite" else value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


metadata = MetaData()
tasks = Table(
    "tasks", metadata,
    Column("id", Integer, primary_key=True),
    Column("title", String(120), nullable=False),
    Column("description", String(2000), nullable=False),
    Column("estimated_minutes", Integer, nullable=False),
    Column("priority", String(10), nullable=False),
    Column("start_date", Date),
    Column("due_date", Date),
    Column("status", String(12), nullable=False),
    Column("category", String(120), nullable=False),
    Column("weekly_target_count", Integer, nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("estimated_minutes BETWEEN 1 AND 120"),
    CheckConstraint("weekly_target_count BETWEEN 1 AND 7"),
    CheckConstraint("priority IN ('LOW', 'MEDIUM', 'HIGH')"),
    CheckConstraint("status IN ('TODO', 'PLANNED', 'COMPLETED')"),
    sqlite_autoincrement=True,
)
schedules = Table(
    "schedules", metadata,
    Column("id", Integer, primary_key=True),
    Column("title", String(120), nullable=False),
    Column("start_datetime", UTCDateTime(), nullable=False, index=True),
    Column("end_datetime", UTCDateTime(), nullable=False),
    Column("description", String(2000), nullable=False),
    Column("fixed", Boolean, nullable=False),
    Column("completed", Boolean, nullable=False, default=False),
    CheckConstraint("end_datetime > start_datetime"),
    CheckConstraint("fixed"),
    sqlite_autoincrement=True,
)
preferences = Table(
    "preferences", metadata,
    Column("id", Integer, primary_key=True),
    Column("weekday_available_from", Time, nullable=False),
    Column("weekday_available_until", Time, nullable=False),
    Column("weekend_available_from", Time, nullable=False),
    Column("weekend_available_until", Time, nullable=False),
    Column("max_daily_planning_minutes", Integer, nullable=False),
    CheckConstraint("id = 1"),
    CheckConstraint("max_daily_planning_minutes BETWEEN 1 AND 1440"),
)
plans = Table(
    "plans", metadata,
    Column("id", Integer, primary_key=True),
    Column("task_id", ForeignKey("tasks.id", ondelete="RESTRICT"), nullable=False, index=True),
    Column("title", String(120), nullable=False),
    Column("start_datetime", UTCDateTime(), nullable=False, index=True),
    Column("end_datetime", UTCDateTime(), nullable=False),
    Column("status", String(12), nullable=False),
    Column("source", String(10), nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("end_datetime > start_datetime"),
    CheckConstraint("status IN ('PLANNED', 'COMPLETED')"),
    CheckConstraint("source IN ('MANUAL', 'AGENT')"),
    sqlite_autoincrement=True,
)


pending_actions = Table(
    "pending_actions", metadata,
    Column("id", Integer, primary_key=True),
    Column("action_type", String(20), nullable=False),
    Column("status", String(12), nullable=False, index=True),
    Column("payload", JSON, nullable=False),
    Column("baseline", JSON, nullable=False),
    Column("result", JSON),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    Column("approved_at", UTCDateTime()),
    Column("executed_at", UTCDateTime()),
    CheckConstraint("action_type = 'PLAN_CHANGES'"),
    CheckConstraint("status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXECUTED')"),
    sqlite_autoincrement=True,
)

recurring_tasks = Table(
    "recurring_tasks", metadata,
    Column("id", Integer, primary_key=True),
    Column("title", String(120), nullable=False),
    Column("cadence", String(10), nullable=False),
    Column("weekdays", JSON, nullable=False),
    Column("start_date", Date, nullable=False),
    Column("active", Boolean, nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("cadence IN ('DAILY', 'WEEKLY', 'MONTHLY')", name="ck_recurring_tasks_cadence"),
    sqlite_autoincrement=True,
)

today_items = Table(
    "today_items", metadata,
    Column("id", Integer, primary_key=True),
    Column("title", String(120), nullable=False),
    Column("item_date", Date, nullable=False, index=True),
    Column("status", String(12), nullable=False),
    Column("source", String(10), nullable=False),
    Column("recurrence_id", ForeignKey("recurring_tasks.id", ondelete="SET NULL"), index=True),
    Column("task_id", ForeignKey("tasks.id", ondelete="SET NULL"), index=True),
    Column("completion_count", Integer, nullable=False, default=0),
    Column("completion_target", Integer, nullable=False, default=1),
    Column("order_index", Integer, nullable=False, default=0),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("status IN ('TODO', 'COMPLETED')"),
    CheckConstraint("source IN ('MANUAL', 'RECURRING', 'TASK')"),
    CheckConstraint("completion_count >= 0"),
    CheckConstraint("completion_target >= 1"),
    CheckConstraint("order_index >= 0"),
    UniqueConstraint("recurrence_id", "item_date", name="uq_today_items_recurrence_date"),
    UniqueConstraint("task_id", "item_date", name="uq_today_items_task_date"),
    sqlite_autoincrement=True,
)

# A deadline-day item the owner removed from Today. Without this the task would
# be put back on the next load, because deadline tasks are added automatically.
today_task_dismissals = Table(
    "today_task_dismissals", metadata,
    Column("id", Integer, primary_key=True),
    Column("task_id", ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("item_date", Date, nullable=False),
    UniqueConstraint("task_id", "item_date", name="uq_today_task_dismissals_task_date"),
    sqlite_autoincrement=True,
)

body_settings = Table(
    "body_settings", metadata,
    Column("id", Integer, primary_key=True),
    Column("height_cm", Float, nullable=False),
    Column("daily_protein_target_g", Float, nullable=False, default=160.0),
    Column("daily_calorie_target_kcal", Float, nullable=False, default=1800.0),
    CheckConstraint("id = 1"),
    CheckConstraint("height_cm > 50 AND height_cm <= 250"),
    CheckConstraint("daily_protein_target_g >= 0 AND daily_protein_target_g <= 500"),
    CheckConstraint("daily_calorie_target_kcal >= 0 AND daily_calorie_target_kcal <= 10000"),
)

weight_records = Table(
    "weight_records", metadata,
    Column("id", Integer, primary_key=True),
    Column("measured_on", Date, nullable=False, unique=True, index=True),
    Column("weight_kg", Float, nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("weight_kg >= 20 AND weight_kg <= 400"),
    sqlite_autoincrement=True,
)


meal_entries = Table(
    "meal_entries", metadata,
    Column("id", Integer, primary_key=True),
    Column("eaten_on", Date, nullable=False, index=True),
    Column("meal_type", String(10), nullable=False),
    Column("food_name", String(200), nullable=False),
    Column("calories_kcal", Float),
    Column("protein_g", Float),
    Column("nutrition_source", String(10), nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("meal_type IN ('BREAKFAST', 'LUNCH', 'DINNER', 'SNACK')"),
    CheckConstraint("nutrition_source IN ('UNKNOWN', 'MANUAL', 'MEMORY', 'GPT', 'MIXED')"),
    CheckConstraint("calories_kcal IS NULL OR (calories_kcal >= 0 AND calories_kcal <= 5000)"),
    CheckConstraint("protein_g IS NULL OR (protein_g >= 0 AND protein_g <= 500)"),
    sqlite_autoincrement=True,
)

food_nutrition = Table(
    "food_nutrition", metadata,
    Column("id", Integer, primary_key=True),
    Column("normalized_name", String(200), nullable=False, unique=True, index=True),
    Column("display_name", String(200), nullable=False),
    Column("calories_kcal", Float, nullable=False),
    Column("protein_g", Float, nullable=False),
    Column("source", String(10), nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("source IN ('MANUAL', 'GPT', 'MIXED')"),
    CheckConstraint("calories_kcal >= 0 AND calories_kcal <= 5000"),
    CheckConstraint("protein_g >= 0 AND protein_g <= 500"),
    sqlite_autoincrement=True,
)

diet_reviews = Table(
    "diet_reviews", metadata,
    Column("id", Integer, primary_key=True),
    Column("week_start", Date, nullable=False, unique=True, index=True),
    Column("summary", String(2000), nullable=False),
    Column("good_points", JSON, nullable=False),
    Column("avoid_foods", JSON, nullable=False),
    Column("limit_foods", JSON, nullable=False),
    Column("biggest_issue", String(600)),
    Column("next_week_actions", JSON),
    Column("total_calories_kcal", Float, nullable=False),
    Column("average_daily_calories_kcal", Float, nullable=False),
    Column("total_protein_g", Float, nullable=False),
    Column("average_daily_protein_g", Float, nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    sqlite_autoincrement=True,
)

gratitude_entries = Table(
    "gratitude_entries", metadata,
    Column("id", Integer, primary_key=True),
    Column("entry_date", Date, nullable=False, index=True),
    Column("content", String(2000), nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    sqlite_autoincrement=True,
)

# Things the owner wants to do in a given year. completed_on stays NULL until
# an item is achieved and then records the day it was ticked off.
bucket_items = Table(
    "bucket_items", metadata,
    Column("id", Integer, primary_key=True),
    Column("year", Integer, nullable=False, index=True),
    Column("title", String(120), nullable=False),
    Column("completed_on", Date),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("year >= 2000 AND year <= 2100"),
    sqlite_autoincrement=True,
)

# Things the owner likes and dislikes, written down side by side to see their own taste.
taste_items = Table(
    "taste_items", metadata,
    Column("id", Integer, primary_key=True),
    Column("kind", String(8), nullable=False, index=True),
    Column("content", String(200), nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("kind IN ('LIKE', 'DISLIKE')"),
    sqlite_autoincrement=True,
)

# Supplements the owner takes, kept to find which one brings on dizziness.
# Removing one that already has intake history only archives it (archived_on).
supplements = Table(
    "supplements", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(60), nullable=False),
    Column("archived_on", Date),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    sqlite_autoincrement=True,
)

# One row per supplement and day it was taken; no row means it was not taken.
supplement_intakes = Table(
    "supplement_intakes", metadata,
    Column("id", Integer, primary_key=True),
    Column("supplement_id", ForeignKey("supplements.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("intake_date", Date, nullable=False, index=True),
    Column("created_at", UTCDateTime(), nullable=False),
    UniqueConstraint("supplement_id", "intake_date", name="uq_supplement_intakes_supplement_date"),
    sqlite_autoincrement=True,
)

# The owner's answer to "were you dizzy that day?"; no row means not answered.
supplement_days = Table(
    "supplement_days", metadata,
    Column("id", Integer, primary_key=True),
    Column("record_date", Date, nullable=False, unique=True, index=True),
    Column("dizzy", Boolean, nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    sqlite_autoincrement=True,
)

ledger_entries = Table(
    "ledger_entries", metadata,
    Column("id", Integer, primary_key=True),
    Column("entry_date", Date, nullable=False, index=True),
    Column("entry_type", String(10), nullable=False),
    Column("place", String(120), nullable=False),
    # Whole Korean won; no fractional currency unit is needed.
    Column("amount", Integer, nullable=False),
    # How necessary an expense was; always NULL for income and savings.
    Column("necessity", String(12)),
    # What an expense was for (FOOD, TRANSPORT, ...); NULL for other types and for
    # expenses recorded before categories existed. The allowed values are checked
    # by the input model, not by the database, so the list can grow without a
    # constraint migration.
    Column("category", String(16)),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    # SAVING is money set aside (savings or investments): neither spent nor earned.
    # RESISTED is a purchase the owner wanted but skipped; it feeds the yearly
    # piggy bank and never counts as income, spending or savings.
    # CARD_BILL is a credit card payment for purchases that were never entered as
    # expenses (made before the ledger began): it lowers the money left, but is
    # kept out of the spending statistics and the review.
    CheckConstraint("entry_type IN ('EXPENSE', 'INCOME', 'SAVING', 'RESISTED', 'CARD_BILL')",
                    name="ck_ledger_entries_entry_type"),
    CheckConstraint("amount > 0 AND amount <= 1000000000"),
    CheckConstraint("necessity IS NULL OR necessity IN ('ESSENTIAL', 'FLEXIBLE', 'AVOIDABLE')"),
    sqlite_autoincrement=True,
)

# Singleton: how much the owner aims to keep in a year by skipping purchases.
ledger_goal = Table(
    "ledger_goal", metadata,
    Column("id", Integer, primary_key=True),
    Column("target_amount", BigInteger, nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("id = 1"),
    CheckConstraint("target_amount > 0 AND target_amount <= 1000000000000"),
)

# One GPT review per pay cycle; analysing a cycle again replaces its row.
ledger_reviews = Table(
    "ledger_reviews", metadata,
    Column("id", Integer, primary_key=True),
    Column("cycle_start", Date, nullable=False, unique=True, index=True),
    Column("summary", String(2000), nullable=False),
    Column("biggest_issue", String(600), nullable=False),
    Column("good_points", JSON, nullable=False),
    Column("cut_candidates", JSON, nullable=False),
    Column("next_actions", JSON, nullable=False),
    # What the review was based on, so the page can tell when records changed since.
    Column("expense_total", BigInteger, nullable=False),
    Column("expense_count", Integer, nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    sqlite_autoincrement=True,
)

# The owner's standing monthly savings plan: what to set aside each payday.
saving_plan_items = Table(
    "saving_plan_items", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(60), nullable=False),
    Column("amount", BigInteger, nullable=False),
    Column("position", Integer, nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("amount > 0 AND amount <= 1000000000000"),
    sqlite_autoincrement=True,
)

# One pay cycle's copy of the plan, ticked off as each transfer is made. Rows keep
# the name and amount from the day the cycle was started, so editing the plan
# later does not rewrite what was done in the past.
saving_plan_checks = Table(
    "saving_plan_checks", metadata,
    Column("id", Integer, primary_key=True),
    Column("cycle_start", Date, nullable=False, index=True),
    Column("name", String(60), nullable=False),
    Column("amount", BigInteger, nullable=False),
    Column("position", Integer, nullable=False),
    Column("completed", Boolean, nullable=False),
    # The SAVING ledger row written when this item was ticked; ids are never reused.
    Column("ledger_entry_id", Integer),
    Column("completed_on", Date),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    UniqueConstraint("cycle_start", "position", name="uq_saving_plan_checks_cycle_position"),
    CheckConstraint("amount > 0 AND amount <= 1000000000000"),
    sqlite_autoincrement=True,
)

asset_snapshots = Table(
    "asset_snapshots", metadata,
    Column("id", Integer, primary_key=True),
    # Total assets in whole won on one day; the ledger asks for it each payday.
    Column("snapshot_date", Date, nullable=False, unique=True, index=True),
    Column("amount", BigInteger, nullable=False),
    # Money set aside for travel on the same day. Tracked next to the total, not
    # added to it; 0 means nothing was entered.
    Column("travel_amount", BigInteger, nullable=False, server_default="0"),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("amount >= 0 AND amount <= 1000000000000"),
    CheckConstraint("travel_amount >= 0 AND travel_amount <= 1000000000000"),
    sqlite_autoincrement=True,
)

injection_records = Table(
    "injection_records", metadata,
    Column("id", Integer, primary_key=True),
    Column("injected_on", Date, nullable=False, unique=True, index=True),
    Column("created_at", UTCDateTime(), nullable=False),
    sqlite_autoincrement=True,
)

# Singleton: the next planned injection day once it has been postponed. When it is
# NULL or earlier than "last injection + interval", that computed day applies.
injection_plan = Table(
    "injection_plan", metadata,
    Column("id", Integer, primary_key=True),
    Column("next_due_date", Date),
    CheckConstraint("id = 1"),
)

photos = Table(
    "photos", metadata,
    Column("id", Integer, primary_key=True),
    Column("caption", String(120), nullable=False),
    Column("order_index", Integer, nullable=False),
    # Browser-resized image stored inline as a data URL; hosting has no persistent disk.
    Column("image_data", Text, nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    sqlite_autoincrement=True,
)

workout_settings = Table(
    "workout_settings", metadata,
    Column("id", Integer, primary_key=True),
    Column("weekdays", JSON, nullable=False),
    Column("strength_minutes", Integer, nullable=False),
    Column("cardio_minutes", Integer, nullable=False),
    CheckConstraint("id = 1"),
    CheckConstraint("strength_minutes BETWEEN 0 AND 180"),
    CheckConstraint("cardio_minutes BETWEEN 0 AND 180"),
)

workout_weeks = Table(
    "workout_weeks", metadata,
    Column("id", Integer, primary_key=True),
    Column("week_start", Date, nullable=False, unique=True, index=True),
    Column("summary", String(2000)),
    Column("planned_at", UTCDateTime()),
    Column("created_at", UTCDateTime(), nullable=False),
    sqlite_autoincrement=True,
)

workout_sessions = Table(
    "workout_sessions", metadata,
    Column("id", Integer, primary_key=True),
    Column("week_start", Date, nullable=False, index=True),
    Column("session_date", Date, nullable=False, unique=True, index=True),
    Column("muscle_groups", JSON, nullable=False),
    Column("focus_source", String(10), nullable=False),
    Column("note", String(500), nullable=False),
    Column("strength_minutes", Integer, nullable=False),
    Column("cardio_minutes", Integer, nullable=False),
    Column("completed", Boolean, nullable=False),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("updated_at", UTCDateTime(), nullable=False),
    CheckConstraint("focus_source IN ('NONE', 'AI', 'MANUAL')"),
    CheckConstraint("strength_minutes BETWEEN 0 AND 180"),
    CheckConstraint("cardio_minutes BETWEEN 0 AND 180"),
    sqlite_autoincrement=True,
)

class Database:
    def __init__(self, location: str | Path):
        raw_location = str(location)
        self.is_sqlite = "://" not in raw_location
        self.path = Path(raw_location).resolve() if self.is_sqlite else None
        if self.is_sqlite:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            url = URL.create("sqlite", database=str(self.path))
            engine_options = {"connect_args": {"timeout": 5}}
        else:
            # Neon supplies a standard PostgreSQL URL. Select psycopg 3 explicitly.
            if raw_location.startswith("postgres://"):
                raw_location = "postgresql://" + raw_location[len("postgres://"):]
            if raw_location.startswith("postgresql://"):
                raw_location = "postgresql+psycopg://" + raw_location[len("postgresql://"):]
            url = raw_location
            engine_options = {"pool_pre_ping": True}

        self.engine = create_engine(url, hide_parameters=True, **engine_options)

        if self.is_sqlite:
            @event.listens_for(self.engine, "connect")
            def configure(connection, _):
                connection.isolation_level = None
                connection.execute("PRAGMA foreign_keys=ON")

        metadata.create_all(self.engine)
        if "tasks" in inspect(self.engine).get_table_names():
            task_columns = {column["name"] for column in inspect(self.engine).get_columns("tasks")}
            if "start_date" not in task_columns:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql("ALTER TABLE tasks ADD COLUMN start_date DATE")
        if "body_settings" in inspect(self.engine).get_table_names():
            body_columns = {
                column["name"] for column in inspect(self.engine).get_columns("body_settings")
            }
            if "daily_protein_target_g" not in body_columns:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql(
                        "ALTER TABLE body_settings ADD COLUMN daily_protein_target_g "
                        "FLOAT NOT NULL DEFAULT 160"
                    )
            if "daily_calorie_target_kcal" not in body_columns:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql(
                        "ALTER TABLE body_settings ADD COLUMN daily_calorie_target_kcal "
                        "FLOAT NOT NULL DEFAULT 1800"
                    )
        if "diet_reviews" in inspect(self.engine).get_table_names():
            review_columns = {
                column["name"] for column in inspect(self.engine).get_columns("diet_reviews")
            }
            with self.engine.begin() as connection:
                if "biggest_issue" not in review_columns:
                    connection.exec_driver_sql(
                        "ALTER TABLE diet_reviews ADD COLUMN biggest_issue VARCHAR(600)"
                    )
                if "next_week_actions" not in review_columns:
                    connection.exec_driver_sql(
                        "ALTER TABLE diet_reviews ADD COLUMN next_week_actions JSON"
                    )
        if "schedules" in inspect(self.engine).get_table_names():
            schedule_columns = {
                column["name"] for column in inspect(self.engine).get_columns("schedules")
            }
            if "completed" not in schedule_columns:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql(
                        "ALTER TABLE schedules ADD COLUMN completed BOOLEAN NOT NULL DEFAULT FALSE"
                    )
        if "recurring_tasks" in inspect(self.engine).get_table_names():
            recurring_columns = {
                column["name"] for column in inspect(self.engine).get_columns("recurring_tasks")
            }
            if "start_date" not in recurring_columns:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql(
                        "ALTER TABLE recurring_tasks ADD COLUMN start_date "
                        "DATE NOT NULL DEFAULT '1970-01-01'"
                    )
                    connection.exec_driver_sql(
                        "UPDATE recurring_tasks SET start_date = "
                        + ("date(created_at)" if self.is_sqlite else "CAST(created_at AS DATE)")
                    )
            self._migrate_monthly_cadence()
        # Before the type migration below, which copies every current column.
        if "ledger_entries" in inspect(self.engine).get_table_names():
            ledger_columns = {
                column["name"] for column in inspect(self.engine).get_columns("ledger_entries")
            }
            if "category" not in ledger_columns:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql(
                        "ALTER TABLE ledger_entries ADD COLUMN category VARCHAR(16)"
                    )
        self._migrate_ledger_entry_types()
        if "saving_plan_checks" in inspect(self.engine).get_table_names():
            check_columns = {
                column["name"] for column in inspect(self.engine).get_columns("saving_plan_checks")
            }
            if "ledger_entry_id" not in check_columns:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql(
                        "ALTER TABLE saving_plan_checks ADD COLUMN ledger_entry_id INTEGER"
                    )
        if "asset_snapshots" in inspect(self.engine).get_table_names():
            asset_columns = {
                column["name"] for column in inspect(self.engine).get_columns("asset_snapshots")
            }
            if "travel_amount" not in asset_columns:
                with self.engine.begin() as connection:
                    connection.exec_driver_sql(
                        "ALTER TABLE asset_snapshots ADD COLUMN travel_amount BIGINT NOT NULL DEFAULT 0"
                    )
        if self.is_sqlite and "today_items" in inspect(self.engine).get_table_names():
            columns = {column["name"] for column in inspect(self.engine).get_columns("today_items")}
            with self.engine.begin() as connection:
                if "task_id" not in columns:
                    connection.exec_driver_sql(
                        "ALTER TABLE today_items ADD COLUMN task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL"
                    )
                if "completion_count" not in columns:
                    connection.exec_driver_sql(
                        "ALTER TABLE today_items ADD COLUMN completion_count INTEGER NOT NULL DEFAULT 0"
                    )
                if "completion_target" not in columns:
                    connection.exec_driver_sql(
                        "ALTER TABLE today_items ADD COLUMN completion_target INTEGER NOT NULL DEFAULT 1"
                    )
                if "order_index" not in columns:
                    connection.exec_driver_sql(
                        "ALTER TABLE today_items ADD COLUMN order_index INTEGER NOT NULL DEFAULT 0"
                    )
                connection.exec_driver_sql(
                    "UPDATE today_items SET order_index = id WHERE order_index = 0"
                )
                connection.exec_driver_sql(
                    "CREATE INDEX IF NOT EXISTS ix_today_items_task_id ON today_items (task_id)"
                )
                connection.exec_driver_sql(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_today_items_task_date "
                    "ON today_items (task_id, item_date) WHERE task_id IS NOT NULL"
                )

    def _migrate_monthly_cadence(self):
        checks = inspect(self.engine).get_check_constraints("recurring_tasks")
        old_checks = [check for check in checks if "cadence" in (check["sqltext"] or "").lower()
                      and "MONTHLY" not in (check["sqltext"] or "").upper()]
        if not old_checks:
            return
        if self.is_sqlite:
            # SQLite cannot alter a CHECK constraint. Rebuild only this table while
            # keeping its IDs so existing Today history retains its foreign keys.
            raw = self.engine.raw_connection()
            try:
                cursor = raw.cursor()
                cursor.execute("PRAGMA foreign_keys=OFF")
                cursor.execute("BEGIN IMMEDIATE")
                try:
                    cursor.execute("SELECT seq FROM sqlite_sequence WHERE name = 'recurring_tasks'")
                    previous_sequence = cursor.fetchone()
                    cursor.execute("""CREATE TABLE recurring_tasks_monthly (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        title VARCHAR(120) NOT NULL,
                        cadence VARCHAR(10) NOT NULL,
                        weekdays JSON NOT NULL,
                        start_date DATE NOT NULL,
                        active BOOLEAN NOT NULL,
                        created_at DATETIME NOT NULL,
                        updated_at DATETIME NOT NULL,
                        CONSTRAINT ck_recurring_tasks_cadence
                        CHECK (cadence IN ('DAILY', 'WEEKLY', 'MONTHLY'))
                    )""")
                    cursor.execute("""INSERT INTO recurring_tasks_monthly
                        (id, title, cadence, weekdays, start_date, active, created_at, updated_at)
                        SELECT id, title, cadence, weekdays, start_date, active, created_at, updated_at
                        FROM recurring_tasks""")
                    cursor.execute("DROP TABLE recurring_tasks")
                    cursor.execute("ALTER TABLE recurring_tasks_monthly RENAME TO recurring_tasks")
                    if previous_sequence:
                        cursor.execute("UPDATE sqlite_sequence SET seq = MAX(seq, ?) "
                                       "WHERE name = 'recurring_tasks'", (previous_sequence[0],))
                    cursor.execute("PRAGMA foreign_key_check")
                    if cursor.fetchone() is not None:
                        raise ValueError("Recurring task migration would break a foreign key")
                    raw.commit()
                except BaseException:
                    raw.rollback()
                    raise
            finally:
                raw.execute("PRAGMA foreign_keys=ON")
                raw.close()
        else:
            with self.engine.begin() as connection:
                for check in old_checks:
                    connection.exec_driver_sql(
                        "ALTER TABLE recurring_tasks DROP CONSTRAINT "
                        + connection.dialect.identifier_preparer.quote(check["name"])
                    )
                connection.exec_driver_sql("ALTER TABLE recurring_tasks ADD CONSTRAINT "
                    "ck_recurring_tasks_cadence CHECK (cadence IN ('DAILY', 'WEEKLY', 'MONTHLY'))")

    def _migrate_ledger_entry_types(self):
        """Widen an older ledger_entries type CHECK so it accepts every current type."""
        inspector = inspect(self.engine)
        if "ledger_entries" not in inspector.get_table_names():
            return
        checks = inspector.get_check_constraints("ledger_entries")
        old_checks = [check for check in checks if "entry_type" in (check["sqltext"] or "").lower()
                      and "CARD_BILL" not in (check["sqltext"] or "").upper()]
        if not old_checks:
            return
        if self.is_sqlite:
            # SQLite cannot alter a CHECK constraint, so the table is rebuilt from
            # the current definition with every row and id kept. Nothing refers to it.
            columns = ", ".join(column.name for column in ledger_entries.columns)
            raw = self.engine.raw_connection()
            try:
                cursor = raw.cursor()
                cursor.execute("BEGIN IMMEDIATE")
                try:
                    cursor.execute("SELECT seq FROM sqlite_sequence WHERE name = 'ledger_entries'")
                    previous_sequence = cursor.fetchone()
                    for index in ledger_entries.indexes:
                        cursor.execute(f'DROP INDEX IF EXISTS "{index.name}"')
                    cursor.execute("ALTER TABLE ledger_entries RENAME TO ledger_entries_previous")
                    cursor.execute(str(CreateTable(ledger_entries).compile(self.engine)))
                    cursor.execute(f"INSERT INTO ledger_entries ({columns}) "
                                   f"SELECT {columns} FROM ledger_entries_previous")
                    cursor.execute("DROP TABLE ledger_entries_previous")
                    for index in ledger_entries.indexes:
                        cursor.execute(str(CreateIndex(index).compile(self.engine)))
                    if previous_sequence:
                        cursor.execute("UPDATE sqlite_sequence SET seq = MAX(seq, ?) "
                                       "WHERE name = 'ledger_entries'", (previous_sequence[0],))
                        if cursor.rowcount == 0:
                            cursor.execute("INSERT INTO sqlite_sequence (name, seq) "
                                           "VALUES ('ledger_entries', ?)", (previous_sequence[0],))
                    raw.commit()
                except BaseException:
                    raw.rollback()
                    raise
            finally:
                raw.close()
        else:
            with self.engine.begin() as connection:
                for check in old_checks:
                    connection.exec_driver_sql(
                        "ALTER TABLE ledger_entries DROP CONSTRAINT "
                        + connection.dialect.identifier_preparer.quote(check["name"])
                    )
                connection.exec_driver_sql(
                    "ALTER TABLE ledger_entries ADD CONSTRAINT ck_ledger_entries_entry_type "
                    "CHECK (entry_type IN ('EXPENSE', 'INCOME', 'SAVING', 'RESISTED', 'CARD_BILL'))")

    @contextmanager
    def transaction(self, *, write=False):
        with self.engine.connect() as connection:
            if self.is_sqlite:
                # Serialize SQLite writes before reading constraints.
                connection.exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
            else:
                connection.begin()
                if write:
                    # Preserve the single-writer invariant used by approval validation.
                    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(731942611)")
            try:
                yield Repository(connection)
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    def close(self):
        self.engine.dispose()


class Repository:
    def __init__(self, connection):
        self.connection = connection

    def list(self, table, *conditions):
        return [dict(row) for row in self.connection.execute(
            select(table).where(*conditions).order_by(table.c.id)).mappings()]

    def get(self, table, identifier):
        row = self.connection.execute(select(table).where(table.c.id == identifier)).mappings().first()
        if row is None:
            raise NotFoundError(f"{table.name} item not found")
        return dict(row)

    def insert(self, table, values):
        result = self.connection.execute(table.insert().values(**values))
        return self.get(table, result.inserted_primary_key[0])

    def update(self, table, identifier, values):
        self.get(table, identifier)
        self.connection.execute(table.update().where(table.c.id == identifier).values(**values))
        return self.get(table, identifier)

    def delete(self, table, identifier):
        self.get(table, identifier)
        self.connection.execute(table.delete().where(table.c.id == identifier))
