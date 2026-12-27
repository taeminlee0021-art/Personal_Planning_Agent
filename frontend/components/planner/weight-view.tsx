"use client"

import { FormEvent, useMemo, useState } from "react"
import { Activity, CalendarDays, Check, Dumbbell, Flame, LoaderCircle, Ruler, Save, Scale, Sparkles, Trash2, Undo2, Utensils } from "lucide-react"
import { CartesianGrid, Line, LineChart, ReferenceLine, XAxis, YAxis, useChartWidth } from "recharts"
import type { BodySettings, DietReview, FoodNutrition, MealDraft, MealEntry, MealType, TodayItem, WeightRecord, WorkoutSessionDraft, WorkoutSettings, WorkoutWeek, InjectionState } from "@/lib/types"
import { WorkoutPanel } from "@/components/planner/workout-panel"
import { InjectionCard } from "@/components/planner/injection-card"
import { dateKey, formatDate } from "@/components/planner/helpers"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Input } from "@/components/ui/input"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { LoadingCards } from "@/components/planner/shared"

const chartConfig = { weight: { label: "몸무게", color: "#E85D8E" } } satisfies ChartConfig
// Chart positions are UTC-midnight timestamps of calendar days; midnight UTC is 09:00 in Seoul, the same day.
const dayStamp = (day: string) => Date.parse(`${day}T00:00:00Z`)
const shortDay = (stamp: number) => formatDate(new Date(stamp).toISOString(), { month: "numeric", day: "numeric" })
const mealLabels: Record<MealType, string> = { BREAKFAST: "아침", LUNCH: "점심", DINNER: "저녁", SNACK: "간식" }
// The meal type picked last is kept in this browser, so the form reopens on it after saving and on later visits.
const MEAL_TYPE_KEY = "planner.lastMealType"
const isMealType = (value: unknown): value is MealType => value === "BREAKFAST" || value === "LUNCH" || value === "DINNER" || value === "SNACK"
function lastMealType(): MealType {
  try { const stored = window.localStorage.getItem(MEAL_TYPE_KEY); return isMealType(stored) ? stored : "BREAKFAST" } catch { return "BREAKFAST" }
}
function rememberMealType(value: MealType) {
  try { window.localStorage.setItem(MEAL_TYPE_KEY, value) } catch { /* storage blocked: the form simply starts on breakfast next time */ }
}
const emptyMeal = (meal_type: MealType = lastMealType()): MealDraft => ({ eaten_on: dateKey(new Date()), meal_type, food_name: "", calories_kcal: null, protein_g: null })

function bmiLabel(value: number) {
  if (value < 18.5) return "저체중"
  if (value < 23) return "정상"
  if (value < 25) return "비만 전단계"
  if (value < 30) return "1단계 비만"
  if (value < 35) return "2단계 비만"
  return "3단계 비만 (고도비만)"
}

function nutrition(value: number | null, unit: string) {
  return value === null ? "계산 전" : `${Math.round(value * 10) / 10}${unit}`
}

export type HealthTab = "workout" | "diet" | "weight"

export function WeightView({ loading, tab, onTabChange, settings, records, meals, foods, review, workoutWeek, workoutSettings, saveWeight, saveHeight, saveTargets, saveMeal, removeMeal, analyzeDiet, dietPrompt, setDietDone, injections, recordInjection, shiftInjection, removeInjection, saveWorkout, addWorkout, removeWorkout, planWorkouts, saveWorkoutSettings }: {
  tab: HealthTab
  onTabChange: (tab: HealthTab) => void
  workoutWeek: WorkoutWeek | null
  workoutSettings: WorkoutSettings
  saveWorkout: (id: number, value: WorkoutSessionDraft) => Promise<void>
  addWorkout: (value: WorkoutSessionDraft) => Promise<void>
  removeWorkout: (id: number) => Promise<void>
  planWorkouts: () => Promise<void>
  saveWorkoutSettings: (value: WorkoutSettings) => Promise<void>
  loading: boolean
  settings: BodySettings
  records: WeightRecord[]
  meals: MealEntry[]
  foods: FoodNutrition[]
  review: DietReview | null
  saveWeight: (weight: number, measuredOn: string) => Promise<void>
  saveHeight: (height: number) => Promise<void>
  saveTargets: (protein: number, calories: number) => Promise<void>
  saveMeal: (meal: MealDraft) => Promise<void>
  removeMeal: (id: number) => Promise<void>
  analyzeDiet: () => Promise<void>
  dietPrompt: TodayItem | undefined
  setDietDone: (completed: boolean) => Promise<void>
  injections: InjectionState
  recordInjection: (day: string) => Promise<void>
  shiftInjection: (weeks: 1 | -1) => Promise<void>
  removeInjection: (id: number) => Promise<void>
}) {
  const [weight, setWeight] = useState("")
  const [measuredOn, setMeasuredOn] = useState(() => dateKey(new Date()))
  const [height, setHeight] = useState(String(settings.height_cm))
  const [proteinTarget, setProteinTarget] = useState(String(settings.daily_protein_target_g))
  const [calorieTarget, setCalorieTarget] = useState(String(settings.daily_calorie_target_kcal))
  const [meal, setMeal] = useState<MealDraft>(() => emptyMeal())
  const [saving, setSaving] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [settling, setSettling] = useState(false)
  const [hoveredInjection, setHoveredInjection] = useState<number | null>(null)

  const latest = records.at(-1)
  const bmi = latest ? latest.weight_kg / ((settings.height_cm / 100) ** 2) : null
  // The horizontal axis is real time, not record order, so a day without a weigh-in
  // (such as an injection day) still has its own place on the chart.
  const chartData = useMemo(() => records.slice(-16).map((item) => ({
    stamp: dayStamp(item.measured_on), label: shortDay(dayStamp(item.measured_on)), weight: item.weight_kg,
  })), [records])
  // Injections since the first weight shown; a later one stretches the axis to include it.
  const injectionMarks = useMemo(() => chartData.length
    ? injections.records.map((item) => dayStamp(item.injected_on)).filter((stamp) => stamp >= chartData[0].stamp).sort((a, b) => a - b)
    : [], [chartData, injections.records])
  const chartEnd = Math.max(chartData.at(-1)?.stamp ?? 0, ...injectionMarks)
  const totals = useMemo(() => ({
    calories: meals.reduce((sum, item) => sum + (item.calories_kcal ?? 0), 0),
    protein: meals.reduce((sum, item) => sum + (item.protein_g ?? 0), 0),
    unresolved: meals.filter((item) => item.calories_kcal === null || item.protein_g === null).length,
  }), [meals])
  const todayKey = dateKey(new Date())
  const proteinByDay = useMemo(() => meals.reduce<Record<string, number>>((days, item) => {
    days[item.eaten_on] = (days[item.eaten_on] ?? 0) + (item.protein_g ?? 0)
    return days
  }, {}), [meals])
  const caloriesByDay = useMemo(() => meals.reduce<Record<string, number>>((days, item) => {
    days[item.eaten_on] = (days[item.eaten_on] ?? 0) + (item.calories_kcal ?? 0)
    return days
  }, {}), [meals])
  const todayProtein = proteinByDay[todayKey] ?? 0
  const target = settings.daily_protein_target_g
  const calorieTargetValue = settings.daily_calorie_target_kcal
  const loggedDays = Object.keys(proteinByDay)
  const weekStats = {
    days: loggedDays.length,
    proteinHit: loggedDays.filter((day) => target > 0 && (proteinByDay[day] ?? 0) >= target).length,
    calorieOver: loggedDays.filter((day) => calorieTargetValue > 0 && (caloriesByDay[day] ?? 0) > calorieTargetValue).length,
    avgProtein: loggedDays.length ? totals.protein / loggedDays.length : 0,
    avgCalories: loggedDays.length ? totals.calories / loggedDays.length : 0,
  }
  const grouped = useMemo(() => Object.entries(meals.reduce<Record<string, MealEntry[]>>((days, item) => {
    ;(days[item.eaten_on] ??= []).push(item)
    return days
  }, {})).sort(([a], [b]) => b.localeCompare(a)), [meals])

  function matchFood(name: string) {
    const key = name.trim().toLocaleLowerCase().replace(/\s+/g, " ")
    return foods.find((item) => item.normalized_name === key)
  }

  function changeFood(name: string) {
    setMeal((current) => {
      const known = matchFood(name)
      const wasKnown = matchFood(current.food_name)
      return { ...current, food_name: name,
        calories_kcal: known?.calories_kcal ?? (wasKnown ? null : current.calories_kcal),
        protein_g: known?.protein_g ?? (wasKnown ? null : current.protein_g) }
    })
  }

  async function submitWeight(event: FormEvent) {
    event.preventDefault(); const value = Number(weight)
    if (!Number.isFinite(value) || value < 20 || value > 400) return
    setSaving(true)
    try { await saveWeight(value, measuredOn); setWeight("") } finally { setSaving(false) }
  }

  async function submitMeal(event: FormEvent) {
    event.preventDefault(); if (!meal.food_name.trim()) return
    setSaving(true)
    try { await saveMeal({ ...meal, food_name: meal.food_name.trim() }); rememberMealType(meal.meal_type); setMeal(emptyMeal(meal.meal_type)) } finally { setSaving(false) }
  }

  async function updateTargets() {
    const protein = Number(proteinTarget); const calories = Number(calorieTarget)
    if (!Number.isFinite(protein) || protein < 0 || protein > 500 || !Number.isFinite(calories) || calories < 0 || calories > 10000) return
    setSaving(true); try { await saveTargets(protein, calories) } finally { setSaving(false) }
  }
  const targetsUnchanged = Number(proteinTarget) === settings.daily_protein_target_g && Number(calorieTarget) === settings.daily_calorie_target_kcal

  async function updateHeight() {
    const value = Number(height); if (!Number.isFinite(value) || value <= 50 || value > 250) return
    setSaving(true); try { await saveHeight(value) } finally { setSaving(false) }
  }

  async function runAnalysis() {
    setAnalyzing(true); try { await analyzeDiet() } finally { setAnalyzing(false) }
  }

  const dietDone = dietPrompt?.status === "COMPLETED"
  const todayMealCount = meals.filter((item) => item.eaten_on === todayKey).length
  async function settleDiet(completed: boolean) {
    setSettling(true); try { await setDietDone(completed) } finally { setSettling(false) }
  }

  if (loading) return <LoadingCards />

  return <section aria-labelledby="health-heading">
    <div className="mb-6"><p className="mb-1 text-sm font-semibold text-[#E85D8E]">HEALTH LOG</p><h2 id="health-heading" className="font-display text-xl text-[#2B3561] md:text-2xl">건강 기록</h2><p className="mt-2 text-sm text-[#8A8FA8]">헬스와 식사를 기록하고, 일요일에 한 주 운동·식단과 몸무게 흐름을 함께 확인하세요.</p></div>
    <Tabs value={tab} onValueChange={(value) => onTabChange(value as HealthTab)} className="gap-5">
      <TabsList className="h-11 w-full max-w-md rounded-xl bg-[#EFE9F4] p-1"><TabsTrigger value="workout" className="rounded-lg"><Dumbbell />운동</TabsTrigger><TabsTrigger value="diet" className="rounded-lg"><Utensils />식단</TabsTrigger><TabsTrigger value="weight" className="rounded-lg"><Scale />몸무게</TabsTrigger></TabsList>

      <TabsContent value="workout"><WorkoutPanel key={JSON.stringify(workoutSettings)} week={workoutWeek} settings={workoutSettings} saveSession={saveWorkout} addSession={addWorkout} removeSession={removeWorkout} planWeek={planWorkouts} saveSettings={saveWorkoutSettings} /></TabsContent>

      <TabsContent value="diet" className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-3">
          <article className="rounded-[1.3rem] bg-[#DCEBFF] p-5"><div className="flex items-center gap-2 text-[#4B4382]"><Flame className="size-5" /><p className="text-sm font-semibold">이번 주 칼로리</p></div><p className="mt-5 font-display text-3xl leading-none text-[#2B3561]">{Math.round(totals.calories).toLocaleString()} kcal</p></article>
          <article className="rounded-[1.3rem] bg-[#FCE4EE] p-5"><p className="text-sm font-semibold text-[#C06A84]">오늘 단백질</p><div className="mt-5 flex flex-wrap items-end gap-2"><p className="font-display text-3xl leading-none text-[#2B3561]">{Math.round(todayProtein)} g</p><p className="mb-1 text-sm text-[#8A8FA8]">/ {target} g</p>{target > 0 && todayProtein >= target && <Badge className="mb-1 bg-[#FCE4EE] text-[#4A5590] hover:bg-[#FCE4EE]">목표 달성</Badge>}</div><Progress value={target > 0 ? Math.min(100, todayProtein / target * 100) : 0} aria-label="오늘 단백질 달성률" className="mt-3 bg-[#EFE9F4] [&_[data-slot=progress-indicator]]:bg-[#E85D8E]" /><p className="mt-2 text-sm text-[#8A8FA8]">{target > 0 && todayProtein < target ? `${Math.round(target - todayProtein)} g 더 필요 · 이번 주 ${Math.round(totals.protein)} g` : `이번 주 ${Math.round(totals.protein)} g`}</p></article>
          <article className="rounded-[1.3rem] bg-[#FFF3B0] p-5"><p className="text-sm font-semibold text-[#A66A1E]">영양정보 미확정</p><p className="mt-5 font-display text-3xl leading-none text-[#2B3561]">{totals.unresolved}개</p><p className="mt-2 text-sm text-[#8A8FA8]">평가 시 GPT가 추정합니다.</p></article>
        </div>

        <div className="grid gap-5 lg:grid-cols-[minmax(300px,0.75fr)_minmax(0,1.25fr)]">
          <div className="grid h-fit gap-5">
          <form onSubmit={submitMeal} className="rounded-[1.3rem] border bg-white p-5 sm:p-6">
            <h3 className="flex items-center gap-2 font-bold text-[#2F3660]"><Utensils className="size-5 text-[#E85D8E]" />먹은 음식 입력</h3>
            <div className="mt-5 grid grid-cols-2 gap-3"><label className="grid gap-1.5 text-sm font-medium">날짜<Input required type="date" value={meal.eaten_on} onChange={(e) => setMeal({ ...meal, eaten_on: e.target.value })} /></label><label className="grid gap-1.5 text-sm font-medium">구분<select value={meal.meal_type} onChange={(e) => { const picked = e.target.value as MealType; rememberMealType(picked); setMeal({ ...meal, meal_type: picked }) }} className="h-9 rounded-md border bg-transparent px-3 text-sm">{Object.entries(mealLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label></div>
            <label className="mt-4 grid gap-1.5 text-sm font-medium">음식과 양<Input required list="known-foods" maxLength={200} placeholder="예: 닭가슴살 200g" value={meal.food_name} onChange={(e) => changeFood(e.target.value)} /></label><datalist id="known-foods">{foods.map((food) => <option key={food.id} value={food.display_name} />)}</datalist>
            {matchFood(meal.food_name) && <p className="mt-2 text-xs font-medium text-[#E85D8E]">저장된 영양정보를 자동으로 불러왔습니다.</p>}
            <div className="mt-4 grid grid-cols-2 gap-3"><label className="grid gap-1.5 text-sm font-medium">칼로리 (선택)<Input type="number" min={0} max={5000} step="0.1" inputMode="decimal" placeholder="모르면 비워두기" value={meal.calories_kcal ?? ""} onChange={(e) => setMeal({ ...meal, calories_kcal: e.target.value === "" ? null : Number(e.target.value) })} /></label><label className="grid gap-1.5 text-sm font-medium">단백질 g (선택)<Input type="number" min={0} max={500} step="0.1" inputMode="decimal" placeholder="모르면 비워두기" value={meal.protein_g ?? ""} onChange={(e) => setMeal({ ...meal, protein_g: e.target.value === "" ? null : Number(e.target.value) })} /></label></div>
            <Button type="submit" disabled={saving || !meal.food_name.trim()} className="mt-5 h-11 w-full bg-[#2B3561] hover:bg-[#3A4578]"><Save />{saving ? "저장 중" : "식단 기록"}</Button>
          </form>
          {dietPrompt && <section aria-labelledby="diet-done-heading" className={`rounded-[1.3rem] border p-5 ${dietDone ? "border-[#CFE3D6] bg-[#F1F8F3]" : "border-[#F0D3E0] bg-[#FFF2F7]"}`}>
            <h3 id="diet-done-heading" className="font-bold text-[#2F3660]">{dietDone ? "오늘 식단 기록 완료" : "오늘 먹은 것을 다 적었나요?"}</h3>
            <p className="mt-1 text-sm text-[#5A6185]">오늘 기록 {todayMealCount}건 · 단백질 {Math.round(todayProtein)} g</p>
            <p className="mt-1 text-xs text-[#8A8FA8]">{dietDone ? "오늘 체크리스트의 ‘식단 기록’이 완료로 표시됐습니다." : "기록 완료를 누르면 오늘 체크리스트의 ‘식단 기록’이 완료됩니다."}</p>
            {dietDone
              ? <Button type="button" variant="ghost" size="sm" disabled={settling} onClick={() => void settleDiet(false)} className="mt-3 text-[#5A6185]"><Undo2 />완료 취소</Button>
              : <Button type="button" disabled={settling} onClick={() => void settleDiet(true)} className="mt-3 h-11 w-full rounded-xl bg-[#E85D8E] text-white hover:bg-[#D94C7E]"><Check />{settling ? "처리 중" : "기록 완료"}</Button>}
          </section>}
          </div>

          <section className="rounded-[1.3rem] border bg-white p-4 sm:p-6"><div className="flex items-center justify-between gap-3"><div><h3 className="font-bold text-[#2F3660]">이번 주 식사</h3><p className="mt-1 text-sm text-[#8A8FA8]">같은 음식은 다음 입력부터 영양값이 자동 완성됩니다.</p></div></div>
            {grouped.length ? <div className="mt-4 space-y-5">{grouped.map(([day, entries]) => <div key={day}><p className="mb-2 text-sm font-bold text-[#5A6185]">{formatDate(`${day}T12:00:00+09:00`, { month: "long", day: "numeric", weekday: "short" })}</p><ProteinBar value={proteinByDay[day] ?? 0} target={target} /><div className="space-y-2">{entries!.map((item) => <article key={item.id} className="flex items-start gap-3 rounded-xl bg-[#FBF9FC] p-3"><Badge variant="secondary" className="mt-0.5 shrink-0">{mealLabels[item.meal_type]}</Badge><div className="min-w-0 flex-1"><p className="font-medium break-words">{item.food_name}</p><p className="mt-1 text-xs text-[#8A8FA8]">{nutrition(item.calories_kcal, " kcal")} · 단백질 {nutrition(item.protein_g, "g")}{item.nutrition_source === "GPT" || item.nutrition_source === "MIXED" ? " · GPT 추정" : ""}</p></div><Button type="button" size="icon" variant="ghost" aria-label={`${item.food_name} 삭제`} onClick={() => void removeMeal(item.id)} className="size-9 shrink-0 text-[#C06A84]"><Trash2 /></Button></article>)}</div></div>)}</div> : <div className="mt-4 rounded-xl border border-dashed px-4 py-10 text-center text-sm text-[#8A8FA8]">이번 주 식사 기록이 없습니다.</div>}
          </section>
        </div>

        <section className="rounded-[1.3rem] border border-[#F0D3E0] bg-[#FFF2F7] p-5 sm:p-6"><div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center"><div><h3 className="flex items-center gap-2 font-bold text-[#2F3660]"><Sparkles className="size-5 text-[#E85D8E]" />이번 주 식단 평가</h3><p className="mt-2 text-sm leading-6 text-[#5A6185]">기록된 식사량과 최근 몸무게를 함께 참고합니다. 빠진 날짜나 식사는 먹지 않은 것으로 간주하지 않습니다.</p></div><Button type="button" disabled={analyzing || meals.length === 0} onClick={() => void runAnalysis()} className="h-11 shrink-0 bg-[#2B3561] hover:bg-[#3A4578]">{analyzing ? <LoaderCircle className="animate-spin" /> : <Sparkles />}{analyzing ? "평가 중" : "GPT로 평가하기"}</Button></div>
          {review && <div className="mt-5 space-y-4 border-t border-[#E3DCEA] pt-5">
            <p className="leading-7 text-[#2F3660]">{review.summary}</p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              <Stat label="기록한 날" value={`${weekStats.days}일`} />
              <Stat label="단백질 목표 달성" value={`${weekStats.proteinHit} / ${weekStats.days}일`} good={weekStats.days > 0 && weekStats.proteinHit === weekStats.days} />
              <Stat label="일평균 단백질" value={`${Math.round(weekStats.avgProtein)} g`} sub={`목표 ${target} g`} good={weekStats.avgProtein >= target} />
              <Stat label="일평균 칼로리" value={`${Math.round(weekStats.avgCalories)} kcal`} sub={`목표 ${calorieTargetValue} kcal · 초과 ${weekStats.calorieOver}일`} good={weekStats.avgCalories <= calorieTargetValue} />
            </div>
            {review.biggest_issue && <div className="rounded-xl border border-[#F7C6D3] bg-[#FFF1F4] p-4"><h4 className="font-bold text-[#A63A5C]">이번 주 가장 큰 문제</h4><p className="mt-2 text-sm leading-6 text-[#7B4A5A]">{review.biggest_issue}</p></div>}
            {review.next_week_actions && review.next_week_actions.length > 0 && <div className="rounded-xl border border-[#D7C8F0] bg-[#FCE4EE] p-4"><h4 className="font-bold text-[#4A5590]">다음 주에 바꿀 것</h4><ol className="mt-2 space-y-2 text-sm leading-6 text-[#2F3660]">{review.next_week_actions.map((item, index) => <li key={item} className="flex gap-2"><span className="grid size-6 shrink-0 place-items-center rounded-full bg-[#E85D8E] text-xs font-bold text-white">{index + 1}</span><span>{item}</span></li>)}</ol></div>}
            <div className="grid gap-4 md:grid-cols-3"><ReviewList title="좋았던 점" items={review.good_points} tone="good" /><ReviewList title="피하는 게 나은 음식" items={review.avoid_foods} tone="avoid" /><ReviewList title="양을 줄일 음식" items={review.limit_foods} tone="limit" /></div>
          </div>}
          <p className="mt-4 text-xs leading-5 text-[#8A8FA8]">GPT 영양값은 일반적인 양을 바탕으로 한 추정치이며, BMI와 식단 평가는 의료 진단을 대신하지 않습니다.</p>
        </section>

        <section className="rounded-[1.3rem] border bg-white p-5 sm:p-6"><h3 className="font-bold text-[#2F3660]">하루 목표</h3><p className="mt-1 text-sm text-[#8A8FA8]">날짜별 달성도와 GPT 식단 평가가 이 값을 기준으로 합니다.</p><div className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end"><label className="grid gap-1.5 text-sm font-medium">단백질 (g / 일)<Input aria-label="하루 단백질 목표 그램" type="number" min={0} max={500} step="1" inputMode="numeric" value={proteinTarget} onChange={(e) => setProteinTarget(e.target.value)} className="h-11" /></label><label className="grid gap-1.5 text-sm font-medium">칼로리 (kcal / 일)<Input aria-label="하루 칼로리 목표" type="number" min={0} max={10000} step="10" inputMode="numeric" value={calorieTarget} onChange={(e) => setCalorieTarget(e.target.value)} className="h-11" /></label><Button type="button" variant="outline" disabled={saving || targetsUnchanged} onClick={() => void updateTargets()} className="h-11">저장</Button></div></section>
      </TabsContent>

      <TabsContent value="weight" className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-3">
          <article className="rounded-[1.3rem] bg-[#DCEBFF] p-5"><div className="flex items-center gap-2 text-[#4B4382]"><Scale className="size-5" /><p className="text-sm font-semibold">최근 몸무게</p></div><p className="mt-5 font-display text-3xl leading-none text-[#2B3561]">{latest ? `${latest.weight_kg.toFixed(1)} kg` : "기록 없음"}</p>{latest && <p className="mt-2 text-sm text-[#5A6185]">{formatDate(`${latest.measured_on}T12:00:00+09:00`, { year: "numeric", month: "long", day: "numeric" })}</p>}</article>
          <article className="rounded-[1.3rem] bg-[#FCE4EE] p-5"><div className="flex items-center gap-2 text-[#C06A84]"><Activity className="size-5" /><p className="text-sm font-semibold">현재 BMI</p></div><div className="mt-5 flex flex-wrap items-end gap-2"><p className="font-display text-3xl leading-none text-[#2B3561]">{bmi ? bmi.toFixed(1) : "—"}</p>{bmi && <Badge className="mb-1 bg-[#FCE4EE] text-[#4A5590] hover:bg-[#FCE4EE]">{bmiLabel(bmi)}</Badge>}</div><p className="mt-2 text-sm text-[#8A8FA8]">대한비만학회 성인 기준 참고 분류이며 의료 진단은 아닙니다.</p></article>
          <article className="rounded-[1.3rem] bg-[#FFF3B0] p-5"><div className="flex items-center gap-2 text-[#A66A1E]"><Ruler className="size-5" /><p className="text-sm font-semibold">키</p></div><div className="mt-4 flex items-center gap-2"><Input aria-label="키 센티미터" type="number" min={51} max={250} step="0.1" value={height} onChange={(e) => setHeight(e.target.value)} className="h-11" /><span className="shrink-0 text-sm text-[#5A6185]">cm</span></div><Button type="button" variant="outline" disabled={saving} onClick={() => void updateHeight()} className="mt-3 h-10 w-full">키 저장</Button></article>
        </div>
        <InjectionCard state={injections} record={recordInjection} shift={shiftInjection} remove={removeInjection} />
        <div className="grid gap-5 lg:grid-cols-[minmax(280px,0.7fr)_minmax(0,1.5fr)]">
          <form onSubmit={submitWeight} className="rounded-[1.3rem] border bg-white p-5 sm:p-6"><div className="flex items-center gap-2 text-[#E85D8E]"><CalendarDays className="size-5" /><h3 className="font-bold text-[#2F3660]">측정값 입력</h3></div><label className="mt-5 grid gap-1.5 text-sm font-medium">측정일<Input required type="date" value={measuredOn} onChange={(e) => setMeasuredOn(e.target.value)} /></label><label className="mt-4 grid gap-1.5 text-sm font-medium">몸무게 (kg)<Input required type="number" min={20} max={400} step="0.1" inputMode="decimal" placeholder="예: 72.4" value={weight} onChange={(e) => setWeight(e.target.value)} /></label><Button type="submit" disabled={saving || !weight} className="mt-5 h-11 w-full bg-[#2B3561]"><Save />{saving ? "저장 중" : "기록 저장"}</Button></form>
          <section className="min-w-0 rounded-[1.3rem] border bg-white p-4 sm:p-6"><h3 className="font-bold text-[#2F3660]">주간 변화</h3>{chartData.length ? <ChartContainer config={chartConfig} className="mt-4 h-[280px] w-full aspect-auto"><LineChart accessibilityLayer data={chartData} margin={{ top: 14, right: 12 }}><CartesianGrid vertical={false} strokeDasharray="3 3" /><XAxis dataKey="stamp" type="number" scale="time" domain={[chartData[0].stamp, chartEnd]} ticks={chartData.map((item) => item.stamp)} tickFormatter={shortDay} tickLine={false} axisLine={false} /><YAxis domain={["dataMin - 2", "dataMax + 2"]} tickLine={false} axisLine={false} width={38} />{injectionMarks.map((stamp) => <ReferenceLine key={stamp} x={stamp} stroke="#7A6BC9" strokeWidth={hoveredInjection === stamp ? 2.5 : 1.5} strokeDasharray="4 3" label={<InjectionMarker stamp={stamp} active={hoveredInjection === stamp} onHover={(on) => setHoveredInjection(on ? stamp : null)} />} />)}<ChartTooltip cursor={false} content={<ChartTooltipContent labelFormatter={(_, payload) => payload?.[0]?.payload?.label} formatter={(value) => `${Number(value).toFixed(1)} kg`} />} /><Line type="monotone" dataKey="weight" stroke="var(--color-weight)" strokeWidth={3} dot={{ fill: "var(--color-weight)", r: 4 }} /></LineChart></ChartContainer> : <div className="mt-4 grid h-[280px] place-items-center rounded-xl border border-dashed text-sm text-[#8A8FA8]">첫 몸무게를 기록해 보세요.</div>}</section>
        </div>
      </TabsContent>
    </Tabs>
  </section>
}

// The ▼ on an injection line. Recharts passes the line's box as viewBox. Hovering (or tapping)
// anywhere along the line shows that day in a small bubble kept inside the chart.
function InjectionMarker({ viewBox, stamp, active, onHover }: {
  viewBox?: { x?: number; y?: number; height?: number }
  stamp: number
  active: boolean
  onHover: (on: boolean) => void
}) {
  const chartWidth = useChartWidth() ?? 0
  const x = viewBox?.x ?? 0
  const y = viewBox?.y ?? 0
  const text = `${formatDate(new Date(stamp).toISOString(), { month: "long", day: "numeric", weekday: "short" })} 마운자로`
  const width = 132
  const left = Math.min(Math.max(x - width / 2, 4), Math.max(chartWidth - width - 4, 4))
  return <g onMouseEnter={() => onHover(true)} onMouseLeave={() => onHover(false)} onClick={() => onHover(!active)}>
    <rect x={x - 9} y={y - 14} width={18} height={(viewBox?.height ?? 0) + 14} fill="transparent" pointerEvents="all" />
    <text x={x} y={y - 3} textAnchor="middle" fontSize={10} fill="#7A6BC9">▼</text>
    {active && <g pointerEvents="none"><rect x={left} y={y + 4} width={width} height={24} rx={8} fill="#2B3561" /><text x={left + width / 2} y={y + 20} textAnchor="middle" fontSize={12} fontWeight={600} fill="#ffffff">{text}</text></g>}
  </g>
}

function Stat({ label, value, sub, good }: { label: string; value: string; sub?: string; good?: boolean }) {
  return <div className={`rounded-xl p-3 ${good ? "bg-[#DCEBFF]" : "bg-white"}`}><p className="text-xs font-semibold text-[#8A8FA8]">{label}</p><p className="mt-1 font-display text-lg text-[#2B3561]">{value}</p>{sub && <p className="mt-0.5 text-xs text-[#A3A7BC]">{sub}</p>}</div>
}

function ProteinBar({ value, target }: { value: number; target: number }) {
  const reached = target > 0 && value >= target
  return <div className="mb-2 flex items-center gap-3"><Progress value={target > 0 ? Math.min(100, value / target * 100) : 0} aria-label="단백질 달성률" className={`h-1.5 flex-1 bg-[#EFE9F4] ${reached ? "[&_[data-slot=progress-indicator]]:bg-[#E85D8E]" : "[&_[data-slot=progress-indicator]]:bg-[#D7C8F0]"}`} /><span className={`shrink-0 text-xs font-semibold tabular-nums ${reached ? "text-[#4A5590]" : "text-[#8A8FA8]"}`}>단백질 {Math.round(value)} / {target} g</span></div>
}

function ReviewList({ title, items, tone }: { title: string; items: string[]; tone: "good" | "avoid" | "limit" }) {
  const colors = tone === "good" ? "border-[#F0D3E0] bg-white" : tone === "avoid" ? "border-[#F7C6D3] bg-[#FFF1F4]" : "border-[#F2DE9A] bg-[#FFFBEA]"
  return <div className={`rounded-xl border p-4 ${colors}`}><h4 className="font-bold text-[#2F3660]">{title}</h4>{items.length ? <ul className="mt-2 space-y-2 text-sm leading-6 text-[#5A6185]">{items.map((item) => <li key={item}>• {item}</li>)}</ul> : <p className="mt-2 text-sm text-[#A3A7BC]">해당 없음</p>}</div>
}
