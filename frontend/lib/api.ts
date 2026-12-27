import type { LedgerReview, SavingPlanState, TasteItem, TasteKind, SupplementState, ActionSelection, AgentResponse, BodySettings, DietReview, FixedSchedule, FoodNutrition, MealDraft, MealEntry, PendingAction, Photo, PhotoDraft, Plan, Preferences, RecurringTask, RecurringTaskDraft, ScheduleDraft, Task, TaskDraft, TodayItem, WeightRecord, WorkoutSession, WorkoutSessionDraft, WorkoutSettings, WorkoutWeek, GratitudeEntry, GratitudeDraft, BucketDraft, BucketItem, LedgerDraft, LedgerEntry, LedgerSettings, LedgerGoal, AssetSnapshot, InjectionState } from "@/lib/types"

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  })
  if (!response.ok) {
    let message = "요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요."
    try {
      const body = await response.json() as { error?: { code?: string; message?: string } }
      if (body.error?.message) message = `${body.error.message}${body.error.code ? ` [${body.error.code}]` : ""}`
    } catch {}
    throw new ApiError(message, response.status)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  health: (signal?: AbortSignal) => request<{ status: string }>("/health", { signal }),
  tasks: () => request<Task[]>("/tasks"),
  createTask: (value: TaskDraft) => request<Task>("/tasks", { method: "POST", body: JSON.stringify(value) }),
  updateTask: (id: number, value: Partial<TaskDraft> & { status?: Task["status"] }) => request<Task>(`/tasks/${id}`, { method: "PUT", body: JSON.stringify(value) }),
  deleteTask: (id: number) => request<void>(`/tasks/${id}`, { method: "DELETE" }),
  schedules: () => request<FixedSchedule[]>("/schedules"),
  createSchedule: (value: ScheduleDraft) => request<FixedSchedule>("/schedules", { method: "POST", body: JSON.stringify(value) }),
  updateSchedule: (id: number, value: ScheduleDraft) => request<FixedSchedule>(`/schedules/${id}`, { method: "PUT", body: JSON.stringify(value) }),
  updateScheduleStatus: (id: number, completed: boolean) => request<FixedSchedule>(`/schedules/${id}/status`, { method: "PUT", body: JSON.stringify({ completed }) }),
  deleteSchedule: (id: number) => request<void>(`/schedules/${id}`, { method: "DELETE" }),
  recurringTasks: () => request<RecurringTask[]>("/recurring-tasks"),
  createRecurringTask: (value: RecurringTaskDraft) => request<RecurringTask>("/recurring-tasks", { method: "POST", body: JSON.stringify(value) }),
  updateRecurringTask: (id: number, value: RecurringTaskDraft) => request<RecurringTask>(`/recurring-tasks/${id}`, { method: "PUT", body: JSON.stringify(value) }),
  deleteRecurringTask: (id: number) => request<void>(`/recurring-tasks/${id}`, { method: "DELETE" }),
  todayItems: () => request<TodayItem[]>("/today-items"),
  weekTodayItems: () => request<TodayItem[]>("/today-items/week"),
  createTodayItem: (title: string) => request<TodayItem>("/today-items", { method: "POST", body: JSON.stringify({ title }) }),
  createTodayItemFromTask: (id: number) => request<TodayItem>(`/today-items/from-task/${id}`, { method: "POST", body: "{}" }),
  updateTodayItem: (id: number, status: TodayItem["status"]) => request<TodayItem>(`/today-items/${id}`, { method: "PUT", body: JSON.stringify({ status }) }),
  reorderTodayItems: (orderedIds: number[]) => request<TodayItem[]>("/today-items/reorder", { method: "POST", body: JSON.stringify({ ordered_ids: orderedIds }) }),
  deleteTodayItem: (id: number) => request<void>(`/today-items/${id}`, { method: "DELETE" }),
  bodySettings: () => request<BodySettings>("/body/settings"),
  updateBodySettings: (value: BodySettings) => request<BodySettings>("/body/settings", { method: "PUT", body: JSON.stringify(value) }),
  weightRecords: () => request<WeightRecord[]>("/body/weights"),
  mealEntries: () => request<MealEntry[]>("/body/meals"),
  foodNutrition: () => request<FoodNutrition[]>("/body/foods"),
  createMealEntry: (value: MealDraft) => request<MealEntry>("/body/meals", { method: "POST", body: JSON.stringify(value) }),
  updateMealEntry: (id: number, value: MealDraft) => request<MealEntry>(`/body/meals/${id}`, { method: "PUT", body: JSON.stringify(value) }),
  deleteMealEntry: (id: number) => request<void>(`/body/meals/${id}`, { method: "DELETE" }),
  currentDietReview: () => request<DietReview | null>("/body/diet-review/current"),
  analyzeDiet: () => request<DietReview>("/body/diet-review/current/analyze", { method: "POST", body: "{}" }),
  gratitudeEntries: () => request<GratitudeEntry[]>("/gratitude"),
  createGratitudeEntry: (value: GratitudeDraft) => request<GratitudeEntry>("/gratitude", { method: "POST", body: JSON.stringify(value) }),
  updateGratitudeEntry: (id: number, value: GratitudeDraft) => request<GratitudeEntry>(`/gratitude/${id}`, { method: "PUT", body: JSON.stringify(value) }),
  deleteGratitudeEntry: (id: number) => request<void>(`/gratitude/${id}`, { method: "DELETE" }),
  supplementState: () => request<SupplementState>("/supplements"),
  addSupplement: (name: string) => request<SupplementState>("/supplements", { method: "POST", body: JSON.stringify({ name }) }),
  deleteSupplement: (id: number) => request<SupplementState>(`/supplements/${id}`, { method: "DELETE" }),
  setSupplementIntake: (id: number, record_date: string, taken: boolean) => request<SupplementState>(`/supplements/${id}/intake`, { method: "PUT", body: JSON.stringify({ record_date, taken }) }),
  setSupplementTodayStatus: (completed: boolean) => request<TodayItem>("/supplements/today/status", { method: "PUT", body: JSON.stringify({ completed }) }),
  setSupplementDay: (record_date: string, dizzy: boolean | null) => request<SupplementState>("/supplements/day", { method: "PUT", body: JSON.stringify({ record_date, dizzy }) }),
  tasteItems: () => request<TasteItem[]>("/tastes"),
  createTasteItem: (kind: TasteKind, content: string) => request<TasteItem>("/tastes", { method: "POST", body: JSON.stringify({ kind, content }) }),
  updateTasteItem: (id: number, kind: TasteKind, content: string) => request<TasteItem>(`/tastes/${id}`, { method: "PUT", body: JSON.stringify({ kind, content }) }),
  deleteTasteItem: (id: number) => request<void>(`/tastes/${id}`, { method: "DELETE" }),
  bucketItems: () => request<BucketItem[]>("/bucket-list"),
  createBucketItem: (value: BucketDraft) => request<BucketItem>("/bucket-list", { method: "POST", body: JSON.stringify(value) }),
  updateBucketItem: (id: number, value: BucketDraft) => request<BucketItem>(`/bucket-list/${id}`, { method: "PUT", body: JSON.stringify(value) }),
  deleteBucketItem: (id: number) => request<void>(`/bucket-list/${id}`, { method: "DELETE" }),
  ledgerSettings: () => request<LedgerSettings>("/ledger/settings"),
  ledgerEntries: () => request<LedgerEntry[]>("/ledger"),
  createLedgerEntry: (value: LedgerDraft) => request<LedgerEntry>("/ledger", { method: "POST", body: JSON.stringify(value) }),
  updateLedgerEntry: (id: number, value: LedgerDraft) => request<LedgerEntry>(`/ledger/${id}`, { method: "PUT", body: JSON.stringify(value) }),
  deleteLedgerEntry: (id: number) => request<void>(`/ledger/${id}`, { method: "DELETE" }),
  ledgerGoal: () => request<LedgerGoal>("/ledger/goal"),
  saveLedgerGoal: (target_amount: number) => request<LedgerGoal>("/ledger/goal", { method: "PUT", body: JSON.stringify({ target_amount }) }),
  ledgerReviews: () => request<LedgerReview[]>("/ledger/reviews"),
  analyzeLedger: (cycle_start: string) => request<LedgerReview>("/ledger/reviews/analyze", { method: "POST", body: JSON.stringify({ cycle_start }) }),
  savingPlan: () => request<SavingPlanState>("/ledger/saving-plan"),
  saveSavingPlan: (items: { name: string; amount: number }[]) => request<SavingPlanState>("/ledger/saving-plan", { method: "PUT", body: JSON.stringify({ items }) }),
  startSavingCycle: (cycle_start: string) => request<SavingPlanState>("/ledger/saving-plan/cycles", { method: "POST", body: JSON.stringify({ cycle_start }) }),
  deleteSavingCycle: (cycle_start: string) => request<SavingPlanState>(`/ledger/saving-plan/cycles/${cycle_start}`, { method: "DELETE" }),
  setSavingCheck: (id: number, completed: boolean) => request<SavingPlanState>(`/ledger/saving-plan/checks/${id}`, { method: "PUT", body: JSON.stringify({ completed }) }),
  assetSnapshots: () => request<AssetSnapshot[]>("/ledger/assets"),
  saveAssetSnapshot: (snapshot_date: string, amount: number, travel_amount: number) => request<AssetSnapshot>("/ledger/assets", { method: "PUT", body: JSON.stringify({ snapshot_date, amount, travel_amount }) }),
  deleteAssetSnapshot: (id: number) => request<void>(`/ledger/assets/${id}`, { method: "DELETE" }),
  injectionState: () => request<InjectionState>("/body/injections"),
  recordInjection: (injected_on: string) => request<InjectionState>("/body/injections", { method: "POST", body: JSON.stringify({ injected_on }) }),
  shiftInjection: (weeks: 1 | -1) => request<InjectionState>("/body/injections/shift", { method: "POST", body: JSON.stringify({ weeks }) }),
  deleteInjection: (id: number) => request<InjectionState>(`/body/injections/${id}`, { method: "DELETE" }),
  setDietTodayStatus: (completed: boolean) => request<TodayItem>("/body/meals/today/status", { method: "PUT", body: JSON.stringify({ completed }) }),
  setLedgerTodayStatus: (completed: boolean) => request<TodayItem>("/ledger/today/status", { method: "PUT", body: JSON.stringify({ completed }) }),
  photos: () => request<Photo[]>("/photos"),
  createPhoto: (value: PhotoDraft) => request<Photo>("/photos", { method: "POST", body: JSON.stringify(value) }),
  updatePhoto: (id: number, caption: string) => request<Photo>(`/photos/${id}`, { method: "PUT", body: JSON.stringify({ caption }) }),
  reorderPhotos: (orderedIds: number[]) => request<Photo[]>("/photos/reorder", { method: "POST", body: JSON.stringify({ ordered_ids: orderedIds }) }),
  deletePhoto: (id: number) => request<void>(`/photos/${id}`, { method: "DELETE" }),
  workoutSettings: () => request<WorkoutSettings>("/body/workout-settings"),
  updateWorkoutSettings: (value: WorkoutSettings) => request<WorkoutSettings>("/body/workout-settings", { method: "PUT", body: JSON.stringify(value) }),
  workoutWeek: () => request<WorkoutWeek>("/body/workouts/week"),
  planWorkoutWeek: () => request<WorkoutWeek>("/body/workouts/week/plan", { method: "POST", body: "{}" }),
  createWorkoutSession: (value: WorkoutSessionDraft) => request<WorkoutSession>("/body/workouts", { method: "POST", body: JSON.stringify(value) }),
  updateWorkoutSession: (id: number, value: WorkoutSessionDraft) => request<WorkoutSession>(`/body/workouts/${id}`, { method: "PUT", body: JSON.stringify(value) }),
  deleteWorkoutSession: (id: number) => request<void>(`/body/workouts/${id}`, { method: "DELETE" }),
  saveWeightRecord: (weight_kg: number, measured_on: string) => request<WeightRecord>("/body/weights", { method: "POST", body: JSON.stringify({ weight_kg, measured_on }) }),
  preferences: () => request<Preferences>("/preferences"),
  updatePreferences: (value: Omit<Preferences, "timezone">) => request<Preferences>("/preferences", { method: "PUT", body: JSON.stringify(value) }),
  plansToday: () => request<Plan[]>("/plans/today"),
  plansWeek: () => request<Plan[]>("/plans/week"),
  updatePlanStatus: (id: number, status: Plan["status"]) => request<Plan>(`/plans/${id}/status`, { method: "PUT", body: JSON.stringify({ status }) }),
  sendAgentMessage: (message: string) => request<AgentResponse>("/agent/messages", { method: "POST", body: JSON.stringify({ message }) }),
  pendingActions: () => request<PendingAction[]>("/agent/actions"),
  approveAction: (id: number, selection?: ActionSelection) => request<PendingAction>(`/agent/actions/${id}/approve`, { method: "POST", body: JSON.stringify(selection ?? {}) }),
  rejectAction: (id: number) => request<PendingAction>(`/agent/actions/${id}/reject`, { method: "POST", body: "{}" }),
}
