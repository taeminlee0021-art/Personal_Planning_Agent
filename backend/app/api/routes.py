from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response, Body

from app.api.schemas import (
    AgentMessage, AgentResponse, BodySettingsResponse, DietReviewResponse, EmptyDecision, ErrorResponse, FoodNutritionResponse, MealEntryResponse, PlanResponse, PlanStatusUpdate, PreferencesResponse,
    RecurringTaskResponse, ScheduleResponse, ScheduleStatusUpdate, TaskCreate, TaskUpdate, TodayItemResponse,
    TodayItemsReorder, TodayItemUpdate, WeightRecordResponse, WorkoutSessionResponse, WorkoutSettingsResponse, WorkoutWeekResponse, GratitudeEntryResponse, PhotoResponse,
    TodayPromptStatusUpdate, LedgerEntryResponse, LedgerSettingsResponse, LedgerGoalResponse,
    AssetSnapshotResponse, InjectionStateResponse, BucketItemResponse, SupplementStateResponse, TasteItemResponse,
    SavingPlanStateResponse, LedgerReviewResponse,
)
from app.actions import ActionResponse, ActionService, ApprovalSelection
from app.inputs import BodySettingsInput, MealEntryInput, RecurringTaskInput, ScheduleInput, TodayItemInput, WeightRecordInput, WorkoutSessionInput, WorkoutSettingsInput, GratitudeEntryInput, BucketItemInput, SupplementInput, SupplementIntakeInput, SupplementDayInput, LedgerEntryInput, LedgerGoalInput, AssetSnapshotInput, InjectionRecordInput, InjectionShiftInput, PhotoInput, PhotoCaptionInput, PhotosReorderInput
from app.inputs import LedgerReviewInput, SavingPlanCycleInput, SavingPlanInput, TasteItemInput
from app.models import Task
from app.planning import Preferences
from app.storage_service import DatabasePlanningService

router = APIRouter(prefix="/api", responses={
    code: {"model": ErrorResponse} for code in (404, 409, 422, 500, 502, 503)
})
Identifier = Annotated[int, Path(gt=0)]


def service(request: Request) -> DatabasePlanningService:
    return request.app.state.service


Service = Annotated[DatabasePlanningService, Depends(service)]


@router.post("/tasks", response_model=Task, status_code=201, tags=["Tasks"])
def create_task(value: TaskCreate, service: Service):
    return service.add_task(
        value.title, value.estimated_minutes, value.priority, value.weekly_target_count,
        description=value.description, start_date=value.start_date, due_date=value.due_date, category=value.category,
    )


@router.get("/tasks", response_model=list[Task], tags=["Tasks"])
def tasks(service: Service):
    return service.get_tasks()


@router.get("/tasks/{identifier}", response_model=Task, tags=["Tasks"])
def task(identifier: Identifier, service: Service):
    return service.get_task(identifier)


@router.put("/tasks/{identifier}", response_model=Task, tags=["Tasks"])
def update_task(identifier: Identifier, value: TaskUpdate, service: Service):
    """Update supplied fields only; explicit date null clears that date."""
    return service.update_task(identifier, **value.model_dump(exclude_unset=True))


@router.delete("/tasks/{identifier}", status_code=204, tags=["Tasks"])
def delete_task(identifier: Identifier, service: Service):
    service.delete_task(identifier)
    return Response(status_code=204)


@router.post("/schedules", response_model=ScheduleResponse, status_code=201, tags=["Schedules"])
def create_schedule(value: ScheduleInput, service: Service):
    return service.save_schedule(value)


@router.get("/schedules", response_model=list[ScheduleResponse], tags=["Schedules"])
def schedules(service: Service):
    return service.list_schedules()


@router.put("/schedules/{identifier}", response_model=ScheduleResponse, tags=["Schedules"])
def update_schedule(identifier: Identifier, value: ScheduleInput, service: Service):
    return service.save_schedule(value, identifier)


@router.put("/schedules/{identifier}/status", response_model=ScheduleResponse, tags=["Schedules"])
def update_schedule_status(identifier: Identifier, value: ScheduleStatusUpdate, service: Service):
    return service.set_schedule_completed(identifier, value.completed)


@router.delete("/schedules/{identifier}", status_code=204, tags=["Schedules"])
def delete_schedule(identifier: Identifier, service: Service):
    service.delete_schedule(identifier)
    return Response(status_code=204)


@router.get("/recurring-tasks", response_model=list[RecurringTaskResponse], tags=["Settings"])
def recurring_tasks(service: Service):
    return service.list_recurring_tasks()


@router.post("/recurring-tasks", response_model=RecurringTaskResponse, status_code=201, tags=["Settings"])
def create_recurring_task(value: RecurringTaskInput, service: Service):
    return service.save_recurring_task(value)


@router.put("/recurring-tasks/{identifier}", response_model=RecurringTaskResponse, tags=["Settings"])
def update_recurring_task(identifier: Identifier, value: RecurringTaskInput, service: Service):
    return service.save_recurring_task(value, identifier)


@router.delete("/recurring-tasks/{identifier}", status_code=204, tags=["Settings"])
def delete_recurring_task(identifier: Identifier, service: Service):
    service.delete_recurring_task(identifier)
    return Response(status_code=204)


@router.get("/today-items", response_model=list[TodayItemResponse], tags=["Today"])
def today_items(service: Service):
    return service.list_today_items()


@router.get("/today-items/week", response_model=list[TodayItemResponse], tags=["Today"])
def week_today_items(service: Service):
    return service.list_week_today_items()


@router.post("/today-items", response_model=TodayItemResponse, status_code=201, tags=["Today"])
def create_today_item(value: TodayItemInput, service: Service):
    return service.create_today_item(value)


@router.post("/today-items/from-task/{identifier}", response_model=TodayItemResponse, status_code=201, tags=["Today"])
def create_today_item_from_task(identifier: Identifier, service: Service):
    return service.create_today_item_from_task(identifier)


@router.post("/today-items/reorder", response_model=list[TodayItemResponse], tags=["Today"])
def reorder_today_items(value: TodayItemsReorder, service: Service):
    return service.reorder_today_items(value.ordered_ids)


@router.put("/today-items/{identifier}", response_model=TodayItemResponse, tags=["Today"])
def update_today_item(identifier: Identifier, value: TodayItemUpdate, service: Service):
    return service.update_today_item(identifier, value.status)


@router.delete("/today-items/{identifier}", status_code=204, tags=["Today"])
def delete_today_item(identifier: Identifier, service: Service):
    service.delete_today_item(identifier)
    return Response(status_code=204)


@router.get("/body/settings", response_model=BodySettingsResponse, tags=["Body"])
def body_settings(service: Service):
    return service.get_body_settings()


@router.put("/body/settings", response_model=BodySettingsResponse, tags=["Body"])
def update_body_settings(value: BodySettingsInput, service: Service):
    return service.save_body_settings(value)


@router.get("/body/weights", response_model=list[WeightRecordResponse], tags=["Body"])
def weight_records(service: Service):
    return service.list_weight_records()


@router.post("/body/weights", response_model=WeightRecordResponse, status_code=201, tags=["Body"])
def save_weight_record(value: WeightRecordInput, service: Service):
    return service.save_weight_record(value)


@router.delete("/body/weights/{identifier}", status_code=204, tags=["Body"])
def delete_weight_record(identifier: Identifier, service: Service):
    service.delete_weight_record(identifier)
    return Response(status_code=204)


@router.get("/body/injections", response_model=InjectionStateResponse, tags=["Body"])
def injection_state(service: Service):
    """Injection history plus the planned next days (two weeks apart)."""
    return service.get_injection_state()


@router.post("/body/injections", response_model=InjectionStateResponse, status_code=201, tags=["Body"])
def record_injection(value: InjectionRecordInput, service: Service):
    return service.record_injection(value)


@router.post("/body/injections/shift", response_model=InjectionStateResponse, tags=["Body"])
def shift_injection_due(value: InjectionShiftInput, service: Service):
    """Postpone the next injection by one week, or undo one postponement."""
    return service.shift_injection_due(value)


@router.delete("/body/injections/{identifier}", response_model=InjectionStateResponse, tags=["Body"])
def delete_injection(identifier: Identifier, service: Service):
    return service.delete_injection(identifier)


@router.get("/body/meals", response_model=list[MealEntryResponse], tags=["Body"])
def meal_entries(service: Service):
    return service.list_meal_entries()


@router.post("/body/meals", response_model=MealEntryResponse, status_code=201, tags=["Body"])
def create_meal_entry(value: MealEntryInput, service: Service):
    return service.save_meal_entry(value)


@router.put("/body/meals/today/status", response_model=TodayItemResponse, tags=["Body"])
def update_diet_today_status(value: TodayPromptStatusUpdate, service: Service):
    """Mark today's "식단 기록" checklist item finished or reopen it."""
    return service.set_diet_today_status(value.completed)


@router.put("/body/meals/{identifier}", response_model=MealEntryResponse, tags=["Body"])
def update_meal_entry(identifier: Identifier, value: MealEntryInput, service: Service):
    return service.save_meal_entry(value, identifier)


@router.delete("/body/meals/{identifier}", status_code=204, tags=["Body"])
def delete_meal_entry(identifier: Identifier, service: Service):
    service.delete_meal_entry(identifier)
    return Response(status_code=204)


@router.get("/body/foods", response_model=list[FoodNutritionResponse], tags=["Body"])
def food_nutrition(service: Service):
    return service.list_food_nutrition()


@router.get("/body/diet-review/current", response_model=DietReviewResponse | None, tags=["Body"])
def current_diet_review(service: Service):
    return service.get_diet_review()


@router.post("/body/diet-review/current/analyze", response_model=DietReviewResponse, tags=["Body"])
def analyze_current_diet(request: Request, service: Service):
    payload = service.diet_analysis_payload()
    analysis = request.app.state.diet_runner(payload)
    return service.save_diet_analysis(analysis)


@router.get("/body/workout-settings", response_model=WorkoutSettingsResponse, tags=["Body"])
def workout_settings(service: Service):
    return service.get_workout_settings()


@router.put("/body/workout-settings", response_model=WorkoutSettingsResponse, tags=["Body"])
def update_workout_settings(value: WorkoutSettingsInput, service: Service):
    """Default weekdays apply to weeks generated after the change."""
    return service.save_workout_settings(value)


@router.get("/body/workouts/week", response_model=WorkoutWeekResponse, tags=["Body"])
def workout_week(service: Service):
    return service.get_workout_week()


@router.post("/body/workouts/week/plan", response_model=WorkoutWeekResponse, tags=["Body"])
def plan_workout_week(request: Request, service: Service):
    payload = service.workout_plan_payload()
    plan = request.app.state.workout_runner(payload)
    return service.save_workout_plan(plan)


@router.post("/body/workouts", response_model=WorkoutSessionResponse, status_code=201, tags=["Body"])
def create_workout_session(value: WorkoutSessionInput, service: Service):
    return service.create_workout_session(value)


@router.put("/body/workouts/{identifier}", response_model=WorkoutSessionResponse, tags=["Body"])
def update_workout_session(identifier: Identifier, value: WorkoutSessionInput, service: Service):
    return service.update_workout_session(identifier, value)


@router.delete("/body/workouts/{identifier}", status_code=204, tags=["Body"])
def delete_workout_session(identifier: Identifier, service: Service):
    service.delete_workout_session(identifier)
    return Response(status_code=204)

@router.get("/gratitude", response_model=list[GratitudeEntryResponse], tags=["Gratitude"])
def gratitude_entries(service: Service):
    return service.list_gratitude_entries()


@router.post("/gratitude", response_model=GratitudeEntryResponse, status_code=201, tags=["Gratitude"])
def create_gratitude_entry(value: GratitudeEntryInput, service: Service):
    return service.save_gratitude_entry(value)


@router.put("/gratitude/{identifier}", response_model=GratitudeEntryResponse, tags=["Gratitude"])
def update_gratitude_entry(identifier: Identifier, value: GratitudeEntryInput, service: Service):
    return service.save_gratitude_entry(value, identifier)


@router.delete("/gratitude/{identifier}", status_code=204, tags=["Gratitude"])
def delete_gratitude_entry(identifier: Identifier, service: Service):
    service.delete_gratitude_entry(identifier)
    return Response(status_code=204)


@router.get("/ledger/settings", response_model=LedgerSettingsResponse, tags=["Ledger"])
def ledger_settings(service: Service):
    """The ledger stays hidden until its start date in Asia/Seoul time."""
    return service.get_ledger_settings()


@router.get("/ledger/reviews", response_model=list[LedgerReviewResponse], tags=["Ledger"])
def ledger_reviews(service: Service):
    """Saved GPT reviews, newest pay cycle first."""
    return service.list_ledger_reviews()


@router.post("/ledger/reviews/analyze", response_model=LedgerReviewResponse, tags=["Ledger"])
def analyze_ledger_cycle(value: LedgerReviewInput, request: Request, service: Service):
    """Ask GPT to review one pay cycle's spending; the result replaces that cycle's review."""
    payload = service.ledger_review_payload(value.cycle_start)
    analysis = request.app.state.ledger_runner(payload)
    return service.save_ledger_analysis(value.cycle_start, analysis)


# Declared before /ledger/{identifier} so "saving-plan" is not read as an entry id.
@router.get("/ledger/saving-plan", response_model=SavingPlanStateResponse, tags=["Ledger"])
def saving_plan(service: Service):
    """The standing monthly savings plan and every pay cycle started from it."""
    return service.get_saving_plan()


@router.put("/ledger/saving-plan", response_model=SavingPlanStateResponse, tags=["Ledger"])
def save_saving_plan(value: SavingPlanInput, service: Service):
    """Replace the plan. Cycles that were already started keep their own copy."""
    return service.save_saving_plan(value)


@router.post("/ledger/saving-plan/cycles", response_model=SavingPlanStateResponse, status_code=201, tags=["Ledger"])
def start_saving_cycle(value: SavingPlanCycleInput, service: Service):
    """Copy the current plan into a checklist for one pay cycle."""
    return service.start_saving_cycle(value)


@router.delete("/ledger/saving-plan/cycles/{cycle_start}", response_model=SavingPlanStateResponse, tags=["Ledger"])
def delete_saving_cycle(cycle_start: date, service: Service):
    return service.delete_saving_cycle(cycle_start)


@router.put("/ledger/saving-plan/checks/{identifier}", response_model=SavingPlanStateResponse, tags=["Ledger"])
def set_saving_check(identifier: Identifier, value: TodayPromptStatusUpdate, service: Service):
    """Tick one planned transfer off, or untick it (`{"completed": true}`)."""
    return service.set_saving_check(identifier, value.completed)


# Declared before /ledger/{identifier} so "assets" is not read as an entry id.
@router.get("/ledger/assets", response_model=list[AssetSnapshotResponse], tags=["Ledger"])
def asset_snapshots(service: Service):
    return service.list_asset_snapshots()


@router.put("/ledger/assets", response_model=AssetSnapshotResponse, tags=["Ledger"])
def save_asset_snapshot(value: AssetSnapshotInput, service: Service):
    """Record total assets for a date; the same date is replaced."""
    return service.save_asset_snapshot(value)


@router.delete("/ledger/assets/{identifier}", status_code=204, tags=["Ledger"])
def delete_asset_snapshot(identifier: Identifier, service: Service):
    service.delete_asset_snapshot(identifier)
    return Response(status_code=204)


@router.get("/supplements", response_model=SupplementStateResponse, tags=["Supplements"])
def supplement_state(service: Service):
    """The list, the last 90 days of checks and answers, and per-supplement counts."""
    return service.get_supplement_state()


@router.post("/supplements", response_model=SupplementStateResponse, status_code=201, tags=["Supplements"])
def add_supplement(value: SupplementInput, service: Service):
    return service.add_supplement(value)


@router.put("/supplements/day", response_model=SupplementStateResponse, tags=["Supplements"])
def set_supplement_day(value: SupplementDayInput, service: Service):
    """Answer (or clear) whether a past day was dizzy; without a date it means yesterday."""
    return service.set_supplement_day(value)


@router.put("/supplements/today/status", response_model=TodayItemResponse, tags=["Supplements"])
def update_supplement_today_status(value: TodayPromptStatusUpdate, service: Service):
    """Mark today's "영양제 기록" checklist item finished or reopen it."""
    return service.set_supplement_today_status(value.completed)


@router.put("/supplements/{identifier}/intake", response_model=SupplementStateResponse, tags=["Supplements"])
def set_supplement_intake(identifier: Identifier, value: SupplementIntakeInput, service: Service):
    return service.set_supplement_intake(identifier, value)


@router.delete("/supplements/{identifier}", response_model=SupplementStateResponse, tags=["Supplements"])
def delete_supplement(identifier: Identifier, service: Service):
    """Removes it from the list; one with intake history is archived, not erased."""
    return service.delete_supplement(identifier)


@router.get("/tastes", response_model=list[TasteItemResponse], tags=["Tastes"])
def taste_items(service: Service):
    """Everything written down as liked or disliked, oldest first."""
    return service.list_taste_items()


@router.post("/tastes", response_model=TasteItemResponse, status_code=201, tags=["Tastes"])
def create_taste_item(value: TasteItemInput, service: Service):
    return service.save_taste_item(value)


@router.put("/tastes/{identifier}", response_model=TasteItemResponse, tags=["Tastes"])
def update_taste_item(identifier: Identifier, value: TasteItemInput, service: Service):
    """Reword an item or move it to the other side."""
    return service.save_taste_item(value, identifier)


@router.delete("/tastes/{identifier}", status_code=204, tags=["Tastes"])
def delete_taste_item(identifier: Identifier, service: Service):
    service.delete_taste_item(identifier)


@router.get("/bucket-list", response_model=list[BucketItemResponse], tags=["Bucket list"])
def bucket_items(service: Service):
    return service.list_bucket_items()


@router.post("/bucket-list", response_model=BucketItemResponse, status_code=201, tags=["Bucket list"])
def create_bucket_item(value: BucketItemInput, service: Service):
    return service.save_bucket_item(value)


@router.put("/bucket-list/{identifier}", response_model=BucketItemResponse, tags=["Bucket list"])
def update_bucket_item(identifier: Identifier, value: BucketItemInput, service: Service):
    return service.save_bucket_item(value, identifier)


@router.delete("/bucket-list/{identifier}", status_code=204, tags=["Bucket list"])
def delete_bucket_item(identifier: Identifier, service: Service):
    service.delete_bucket_item(identifier)
    return Response(status_code=204)


@router.get("/ledger", response_model=list[LedgerEntryResponse], tags=["Ledger"])
def ledger_entries(service: Service):
    return service.list_ledger_entries()


@router.post("/ledger", response_model=LedgerEntryResponse, status_code=201, tags=["Ledger"])
def create_ledger_entry(value: LedgerEntryInput, service: Service):
    return service.save_ledger_entry(value)


@router.get("/ledger/goal", response_model=LedgerGoalResponse, tags=["Ledger"])
def ledger_goal(service: Service):
    """The yearly piggy-bank target and the year it currently covers."""
    return service.get_ledger_goal()


@router.put("/ledger/goal", response_model=LedgerGoalResponse, tags=["Ledger"])
def update_ledger_goal(value: LedgerGoalInput, service: Service):
    return service.save_ledger_goal(value)


@router.put("/ledger/today/status", response_model=TodayItemResponse, tags=["Ledger"])
def update_ledger_today_status(value: TodayPromptStatusUpdate, service: Service):
    """Mark today's "가계부 쓰기" checklist item finished or reopen it."""
    return service.set_ledger_today_status(value.completed)


@router.put("/ledger/{identifier}", response_model=LedgerEntryResponse, tags=["Ledger"])
def update_ledger_entry(identifier: Identifier, value: LedgerEntryInput, service: Service):
    return service.save_ledger_entry(value, identifier)


@router.delete("/ledger/{identifier}", status_code=204, tags=["Ledger"])
def delete_ledger_entry(identifier: Identifier, service: Service):
    service.delete_ledger_entry(identifier)
    return Response(status_code=204)


@router.get("/photos", response_model=list[PhotoResponse], tags=["Photos"])
def photos(service: Service):
    return service.list_photos()


@router.post("/photos", response_model=PhotoResponse, status_code=201, tags=["Photos"])
def create_photo(value: PhotoInput, service: Service):
    return service.add_photo(value)


@router.post("/photos/reorder", response_model=list[PhotoResponse], tags=["Photos"])
def reorder_photos(value: PhotosReorderInput, service: Service):
    return service.reorder_photos(value.ordered_ids)


@router.put("/photos/{identifier}", response_model=PhotoResponse, tags=["Photos"])
def update_photo(identifier: Identifier, value: PhotoCaptionInput, service: Service):
    return service.update_photo_caption(identifier, value)


@router.delete("/photos/{identifier}", status_code=204, tags=["Photos"])
def delete_photo(identifier: Identifier, service: Service):
    service.delete_photo(identifier)
    return Response(status_code=204)


@router.get("/preferences", response_model=PreferencesResponse, tags=["Preferences"])
def preferences(service: Service):
    return service.get_preferences()


@router.put("/preferences", response_model=PreferencesResponse, tags=["Preferences"])
def update_preferences(value: Preferences, service: Service):
    """Replace preferences; omitted fields use the documented default values."""
    return service.save_preferences(value)


@router.get("/plans", response_model=list[PlanResponse], tags=["Plans"])
def plans(service: Service):
    return service.list_plans()


@router.get("/plans/today", response_model=list[PlanResponse], tags=["Plans"])
def today(service: Service):
    return service.get_today_plan()


@router.get("/plans/week", response_model=list[PlanResponse], tags=["Plans"])
def week(service: Service):
    return service.get_current_plan()


@router.put("/plans/{identifier}/status", response_model=PlanResponse, tags=["Plans"])
def update_plan_status(identifier: Identifier, value: PlanStatusUpdate, service: Service):
    return service.set_plan_status(identifier, value.status)


@router.post("/agent/messages", response_model=AgentResponse, tags=["Agent"])
def agent_message(value: AgentMessage, request: Request, service: Service):
    # Synchronous route runs outside the event loop; no database write transaction
    # remains open while waiting for the external API.
    proposal = request.app.state.agent_runner(service, value.message)
    return ActionService(service).propose(proposal)


@router.get("/agent/actions", response_model=list[ActionResponse], tags=["Agent Actions"])
def pending_actions(service: Service):
    return ActionService(service).list_pending()


@router.get("/agent/actions/{action_id}", response_model=ActionResponse, tags=["Agent Actions"])
def action(action_id: Annotated[int, Path(gt=0)], service: Service):
    return ActionService(service).get(action_id)


@router.post("/agent/actions/{action_id}/approve", response_model=ActionResponse, tags=["Agent Actions"])
def approve_action(action_id: Annotated[int, Path(gt=0)], service: Service,
                   value: Annotated[ApprovalSelection | None, Body()] = None):
    return ActionService(service).approve(action_id, value)


@router.post("/agent/actions/{action_id}/reject", response_model=ActionResponse, tags=["Agent Actions"])
def reject_action(action_id: Annotated[int, Path(gt=0)], service: Service,
                  value: Annotated[EmptyDecision | None, Body()] = None):
    return ActionService(service).reject(action_id)
