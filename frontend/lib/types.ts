export type Priority = "LOW" | "MEDIUM" | "HIGH"
export type TaskStatus = "TODO" | "PLANNED" | "COMPLETED"

export interface Task {
  id: number
  title: string
  description: string
  estimated_minutes: number
  priority: Priority
  start_date: string | null
  due_date: string | null
  status: TaskStatus
  category: string
  weekly_target_count: number
  created_at: string
  updated_at: string
}

export interface FixedSchedule {
  id: number
  title: string
  start_datetime: string
  end_datetime: string
  description: string
  fixed: true
  completed: boolean
}

export interface Plan {
  id: number
  task_id: number
  title: string
  start_datetime: string
  end_datetime: string
  status: "PLANNED" | "COMPLETED"
  source: "MANUAL" | "AGENT"
  created_at: string
  updated_at: string
}

export interface Preferences {
  weekday_available_from: string
  weekday_available_until: string
  weekend_available_from: string
  weekend_available_until: string
  max_daily_planning_minutes: number
  timezone?: "Asia/Seoul"
}

export interface RecurringTask {
  id: number
  title: string
  cadence: "DAILY" | "WEEKLY" | "MONTHLY"
  weekdays: number[]
  start_date: string
  active: boolean
  created_at: string
  updated_at: string
}

export type RecurringTaskDraft = Pick<RecurringTask, "title" | "cadence" | "weekdays" | "start_date" | "active">

export interface TodayItem {
  id: number
  title: string
  item_date: string
  status: "TODO" | "COMPLETED"
  source: "MANUAL" | "RECURRING" | "TASK"
  recurrence_id: number | null
  task_id: number | null
  completion_count: number
  completion_target: number
  order_index: number
  created_at: string
  updated_at: string
}

export interface ReviewBlock {
  task_id: number
  title: string
  start_datetime: string
  end_datetime: string
}

export interface ReviewChange {
  operation: "MOVE" | "DELETE"
  plan_id: number
  before: ReviewBlock & { id: number; status: string; source: string }
  after: ReviewBlock | null
}

export interface ReviewSchedule {
  title: string
  start_datetime: string
  end_datetime: string
  description: string
  fixed: true
}

export interface Review {
  week_start: string
  explanation: string
  blocks: ReviewBlock[]
  changes: ReviewChange[]
  schedules: ReviewSchedule[]
  unallocated: { task_id: number; remaining_count: number }[]
}

export interface AgentResponse extends Review {
  status: "PENDING" | "PROPOSED_NOT_SAVED"
  action_id: number | null
}

export interface PendingAction {
  id: number
  action_type: "PLAN_CHANGES"
  status: "PENDING" | "APPROVED" | "REJECTED" | "EXECUTED"
  proposal: Review
  result: {
    created_plan_ids: number[]
    updated_plan_ids: number[]
    deleted_plan_ids: number[]
    created_schedule_ids: number[]
  } | null
  created_at: string
  updated_at: string
  approved_at: string | null
  executed_at: string | null
}

export interface ActionSelection {
  block_indexes: number[]
  change_indexes: number[]
  schedule_indexes: number[]
}

export interface TaskDraft {
  title: string
  description: string
  estimated_minutes: number
  priority: Priority
  start_date: string | null
  due_date: string | null
  category: string
  weekly_target_count: number
}

export interface ScheduleDraft {
  title: string
  start_datetime: string
  end_datetime: string
  description: string
  fixed: true
}

export interface BodySettings {
  height_cm: number
  daily_protein_target_g: number
  daily_calorie_target_kcal: number
}

export interface WeightRecord {
  id: number
  measured_on: string
  weight_kg: number
  created_at: string
  updated_at: string
}

export type MealType = "BREAKFAST" | "LUNCH" | "DINNER" | "SNACK"

export interface MealEntry {
  id: number
  eaten_on: string
  meal_type: MealType
  food_name: string
  calories_kcal: number | null
  protein_g: number | null
  nutrition_source: "UNKNOWN" | "MANUAL" | "MEMORY" | "GPT" | "MIXED"
  created_at: string
  updated_at: string
}

export interface MealDraft {
  eaten_on: string
  meal_type: MealType
  food_name: string
  calories_kcal: number | null
  protein_g: number | null
}

export interface FoodNutrition {
  id: number
  normalized_name: string
  display_name: string
  calories_kcal: number
  protein_g: number
  source: "MANUAL" | "GPT" | "MIXED"
  created_at: string
  updated_at: string
}

export interface DietReview {
  id: number
  week_start: string
  summary: string
  good_points: string[]
  avoid_foods: string[]
  limit_foods: string[]
  biggest_issue: string | null
  next_week_actions: string[] | null
  total_calories_kcal: number
  average_daily_calories_kcal: number
  total_protein_g: number
  average_daily_protein_g: number
  created_at: string
  updated_at: string
}
export type MuscleGroup = "LEGS" | "BACK" | "CHEST" | "SHOULDERS" | "ARMS" | "CORE" | "FULL_BODY"

export interface WorkoutSettings {
  weekdays: number[]
  strength_minutes: number
  cardio_minutes: number
}

export interface WorkoutSession {
  id: number
  week_start: string
  session_date: string
  muscle_groups: MuscleGroup[]
  focus_source: "NONE" | "AI" | "MANUAL"
  note: string
  strength_minutes: number
  cardio_minutes: number
  completed: boolean
  created_at: string
  updated_at: string
}

export type WorkoutSessionDraft = Pick<WorkoutSession, "session_date" | "muscle_groups" | "note" | "completed">

export interface GratitudeEntry {
  id: number
  entry_date: string
  content: string
  created_at: string
  updated_at: string
}

export type GratitudeDraft = Pick<GratitudeEntry, "entry_date" | "content">

// completed_on is the day the item was ticked off; it is null while the item is still open.
export interface Supplement {
  id: number
  name: string
  // Set once it was removed from the daily list but kept for its history.
  archived_on: string | null
  created_at: string
}

export interface SupplementDay {
  record_date: string
  taken_ids: number[]
  // The answer to "were you dizzy that day?"; null while unanswered.
  dizzy: boolean | null
}

// Counted over the days that have a dizziness answer.
export interface SupplementSummary {
  supplement_id: number
  taken_days: number
  taken_dizzy_days: number
  skipped_days: number
  skipped_dizzy_days: number
}

export interface SupplementState {
  today: string
  supplements: Supplement[]
  days: SupplementDay[]
  summary: SupplementSummary[]
}

export interface BucketItem {
  id: number
  year: number
  title: string
  completed: boolean
  completed_on: string | null
  created_at: string
  updated_at: string
}

// Something the owner likes or dislikes; the two lists side by side show their taste.
export type TasteKind = "LIKE" | "DISLIKE"
export interface TasteItem {
  id: number
  kind: TasteKind
  content: string
  created_at: string
  updated_at: string
}

export type BucketDraft = Pick<BucketItem, "year" | "title" | "completed">

// RESISTED is a purchase that was wanted but skipped; it only feeds the yearly piggy bank.
// CARD_BILL is a card payment for purchases never entered as expenses (made before the ledger began):
// it lowers the money left but stays out of the spending statistics and the review.
export type LedgerEntryType = "EXPENSE" | "INCOME" | "SAVING" | "RESISTED" | "CARD_BILL"
export type LedgerNecessity = "ESSENTIAL" | "FLEXIBLE" | "AVOIDABLE"
export type LedgerCategory = "FOOD" | "TRANSPORT" | "HOBBY" | "SOCIAL" | "ETC"

export interface LedgerEntry {
  id: number
  entry_date: string
  entry_type: LedgerEntryType
  place: string
  amount: number
  necessity: LedgerNecessity | null
  // What an expense was for; null for other types and for expenses saved before categories existed.
  category: LedgerCategory | null
  created_at: string
  updated_at: string
}

export type LedgerDraft = Pick<LedgerEntry, "entry_date" | "entry_type" | "place" | "amount" | "necessity" | "category">

// One GPT review per pay cycle; expense_total and expense_count are what it was based on.
export interface LedgerReview {
  id: number
  cycle_start: string
  summary: string
  biggest_issue: string
  good_points: string[]
  cut_candidates: string[]
  next_actions: string[]
  expense_total: number
  expense_count: number
  created_at: string
  updated_at: string
}

export interface SavingPlanItem {
  id: number
  name: string
  amount: number
}

export interface SavingPlanCheck {
  id: number
  name: string
  amount: number
  completed: boolean
  completed_on: string | null
  // The savings row this tick wrote to the ledger, while that row still exists.
  ledger_entry_id: number | null
}

// One pay cycle's copy of the plan; it keeps the names and amounts from the day it was started.
export interface SavingPlanCycle {
  cycle_start: string
  checks: SavingPlanCheck[]
}

export interface SavingPlanState {
  current_cycle_start: string
  items: SavingPlanItem[]
  cycles: SavingPlanCycle[]
}

export interface LedgerSettings {
  start_date: string
  active: boolean
}

// target_amount stays null until the owner sets a yearly goal; the period is the piggy-bank year in progress.
export interface LedgerGoal {
  target_amount: number | null
  period_start: string
  period_end: string
}

export interface AssetSnapshot {
  id: number
  snapshot_date: string
  amount: number
  // Travel fund on the same day; 0 when nothing was entered.
  travel_amount: number
  created_at: string
  updated_at: string
}

export interface InjectionRecord {
  id: number
  injected_on: string
  gap_days: number | null
}

export interface InjectionState {
  records: InjectionRecord[]
  interval_days: number
  next_due_date: string | null
  postponed_weeks: number
  upcoming_dates: string[]
}

export interface Photo {
  id: number
  caption: string
  order_index: number
  image_data: string
  created_at: string
  updated_at: string
}

export type PhotoDraft = Pick<Photo, "caption" | "image_data">

export interface WorkoutWeek {
  week_start: string
  summary: string | null
  planned_at: string | null
  sessions: WorkoutSession[]
}
