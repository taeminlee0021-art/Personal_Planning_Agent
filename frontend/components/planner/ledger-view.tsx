"use client"

import { FormEvent, useEffect, useMemo, useRef, useState } from "react"
import { ChartLine, Check, ChevronDown, ChevronLeft, ChevronRight, Landmark, LoaderCircle, Pencil, PiggyBank, Plane, Plus, Save, Sparkles, Trash2, Undo2, Wallet, X } from "lucide-react"
import type { AssetSnapshot, LedgerCategory, LedgerDraft, LedgerEntry, LedgerEntryType, LedgerGoal, LedgerNecessity, LedgerReview, SavingPlanState, TodayItem } from "@/lib/types"
import { dateKey } from "@/components/planner/helpers"
import { LedgerCharts } from "@/components/planner/ledger-charts"
import { PAY_DAY, UNCATEGORIZED, categoryMeta, categoryOrder, cycleEnd, cycleStart, dayLabel, formatDigits, necessityMeta, necessityOrder, won } from "@/components/planner/ledger-utils"
import { SavingPlan } from "@/components/planner/saving-plan"
import { PiggyBank as PiggyBankCard, type PiggyBurst } from "@/components/planner/piggy-bank"
import { LoadingCards } from "@/components/planner/shared"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"

const MAX_AMOUNT = 1_000_000_000
const MAX_ASSET = 1_000_000_000_000

const typeOrder: LedgerEntryType[] = ["EXPENSE", "INCOME", "SAVING", "RESISTED", "CARD_BILL"]
// "sign" is what the amount shows in the list; savings are set aside rather than spent, so they carry none.
const typeMeta: Record<LedgerEntryType, { label: string; short: string; placeLabel: string; amountLabel: string; placeholder: string; chip: string; amount: string; sign: string }> = {
  EXPENSE: { label: "지출", short: "지출", placeLabel: "사용처", amountLabel: "금액", placeholder: "예: 점심 식사, 편의점, 택시", chip: "bg-[#F3EFF7] text-[#5A6185]", amount: "text-[#2B3561]", sign: "-" },
  INCOME: { label: "수입", short: "수입", placeLabel: "들어온 곳", amountLabel: "금액", placeholder: "예: 월급, 중고 판매", chip: "bg-[#E4EEFF] text-[#3F5FA8]", amount: "text-[#3F5FA8]", sign: "+" },
  SAVING: { label: "저축·투자", short: "저축", placeLabel: "넣은 곳", amountLabel: "금액", placeholder: "예: 적금, 주식, 연금저축", chip: "bg-[#DDF3E4] text-[#2F7A4F]", amount: "text-[#2F7A4F]", sign: "" },
  // A purchase that was wanted but skipped: no money moved, so it is kept out of every total except the piggy bank.
  RESISTED: { label: "절제", short: "절제", placeLabel: "사고 싶었던 것", amountLabel: "참은 금액", placeholder: "예: 배달 야식, 새 운동화, 택시", chip: "bg-[#FFF1CC] text-[#8A6A12]", amount: "text-[#B7791F]", sign: "" },
  // A card payment for purchases that were never entered here: it leaves the account, so it lowers the money left,
  // but it is not this cycle's spending and stays out of the statistics, the charts and the review.
  CARD_BILL: { label: "전월 카드값", short: "카드값", placeLabel: "어떤 카드값인가요", amountLabel: "결제 금액", placeholder: "예: 11월 사용분 카드 결제", chip: "bg-[#E9E4F8] text-[#5B4DB0]", amount: "text-[#5B4DB0]", sign: "-" },
}

const sumOf = (items: LedgerEntry[], type: LedgerEntryType) => items.reduce((sum, entry) => entry.entry_type === type ? sum + entry.amount : sum, 0)

export function LedgerView({ loading, entries, assets, goal, todayPrompt, assetPrompt, focusAsset, onAssetFocused, addEntry, editEntry, removeEntry, setTodayDone, saveAsset, removeAsset, saveGoal, reviews, analyzeCycle, savingPlan, saveSavingPlan, startSavingCycle, setSavingCheck, removeSavingCycle }: {
  loading: boolean
  entries: LedgerEntry[]
  assets: AssetSnapshot[]
  goal: LedgerGoal | null
  todayPrompt: TodayItem | undefined
  // Today's payday "자산 기록" item; it exists only on the 25th and completes when the total is saved.
  assetPrompt: TodayItem | undefined
  // True when the page was opened from that item: jump to the asset field once.
  focusAsset: boolean
  onAssetFocused: () => void
  addEntry: (value: LedgerDraft) => Promise<void>
  editEntry: (id: number, value: LedgerDraft) => Promise<void>
  removeEntry: (id: number) => Promise<void>
  setTodayDone: (completed: boolean) => Promise<void>
  saveAsset: (day: string, amount: number, travelAmount: number) => Promise<void>
  removeAsset: (id: number) => Promise<void>
  saveGoal: (amount: number) => Promise<void>
  reviews: LedgerReview[]
  analyzeCycle: (cycleStart: string) => Promise<void>
  // Null while loading, and on a backend that does not have the savings plan yet.
  savingPlan: SavingPlanState | null
  saveSavingPlan: (items: { name: string; amount: number }[]) => Promise<boolean>
  startSavingCycle: (cycleStart: string) => Promise<boolean>
  setSavingCheck: (id: number, completed: boolean) => Promise<boolean>
  removeSavingCycle: (cycleStart: string) => Promise<boolean>
}) {
  const today = dateKey(new Date())
  const formRef = useRef<HTMLFormElement>(null)
  const [entryDate, setEntryDate] = useState(today)
  const [entryType, setEntryType] = useState<LedgerEntryType>("EXPENSE")
  const [place, setPlace] = useState("")
  const [amountDigits, setAmountDigits] = useState("")
  // Deliberately unselected: every expense gets a conscious judgment.
  const [necessity, setNecessity] = useState<LedgerNecessity | null>(null)
  const [category, setCategory] = useState<LedgerCategory | null>(null)
  const [tab, setTab] = useState<"ledger" | "plan">("ledger")
  const [reviewing, setReviewing] = useState(false)
  const [reviewOpen, setReviewOpen] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [saving, setSaving] = useState(false)
  const [settling, setSettling] = useState(false)
  const [offset, setOffset] = useState(0)
  const [showCharts, setShowCharts] = useState(false)
  const [burst, setBurst] = useState<PiggyBurst | null>(null)
  // The necessity level whose expenses are listed under "지출은 얼마나 꼭 필요했나요".
  const [openLevel, setOpenLevel] = useState<LedgerNecessity | null>(null)

  const amount = Number(amountDigits || 0)
  const canSave = place.trim().length > 0 && amount > 0 && amount <= MAX_AMOUNT && (entryType !== "EXPENSE" || (necessity !== null && category !== null))
  const done = todayPrompt?.status === "COMPLETED"
  const assetPending = assetPrompt !== undefined && assetPrompt.status !== "COMPLETED"
  function goToAsset() {
    const input = document.getElementById(ASSET_INPUT_ID)
    input?.scrollIntoView({ block: "center", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })
    input?.focus({ preventScroll: true })
  }
  useEffect(() => {
    if (!focusAsset || loading) return
    goToAsset()
    onAssetFocused()
  }, [focusAsset, loading, onAssetFocused])

  const start = cycleStart(today, offset)
  const end = cycleEnd(start)
  const period = useMemo(() => entries.filter((entry) => entry.entry_date >= start && entry.entry_date <= end), [entries, start, end])
  const summary = useMemo(() => {
    const byLevel: Record<LedgerNecessity, number> = { ESSENTIAL: 0, FLEXIBLE: 0, AVOIDABLE: 0 }
    for (const entry of period) if (entry.entry_type === "EXPENSE" && entry.necessity) byLevel[entry.necessity] += entry.amount
    return { income: sumOf(period, "INCOME"), expense: sumOf(period, "EXPENSE"), saving: sumOf(period, "SAVING"), resisted: sumOf(period, "RESISTED"), resistedCount: period.filter((entry) => entry.entry_type === "RESISTED").length, cardBill: sumOf(period, "CARD_BILL"), cardBillCount: period.filter((entry) => entry.entry_type === "CARD_BILL").length, byLevel, reducible: byLevel.FLEXIBLE + byLevel.AVOIDABLE }
  }, [period])
  // The expenses behind each necessity level, largest first, shown when that level is opened.
  const levelEntries = useMemo(() => {
    const groups: Record<LedgerNecessity, LedgerEntry[]> = { ESSENTIAL: [], FLEXIBLE: [], AVOIDABLE: [] }
    for (const entry of period) if (entry.entry_type === "EXPENSE" && entry.necessity) groups[entry.necessity].push(entry)
    for (const level of necessityOrder) groups[level].sort((left, right) => right.amount - left.amount || right.entry_date.localeCompare(left.entry_date) || right.id - left.id)
    return groups
  }, [period])
  // Each category's spending split by how necessary it was; expenses saved before categories existed are grouped apart.
  const byCategory = useMemo(() => {
    const rows = new Map<LedgerCategory | "NONE", { total: number; byLevel: Record<LedgerNecessity, number> }>()
    for (const entry of period) {
      if (entry.entry_type !== "EXPENSE" || !entry.necessity) continue
      const key = entry.category ?? "NONE"
      const row = rows.get(key) ?? { total: 0, byLevel: { ESSENTIAL: 0, FLEXIBLE: 0, AVOIDABLE: 0 } }
      row.total += entry.amount
      row.byLevel[entry.necessity] += entry.amount
      rows.set(key, row)
    }
    return [...rows.entries()].map(([key, row]) => ({ key, label: key === "NONE" ? UNCATEGORIZED : categoryMeta[key].label, ...row })).sort((left, right) => right.total - left.total)
  }, [period])
  const days = useMemo(() => {
    const groups = new Map<string, LedgerEntry[]>()
    for (const entry of period) groups.set(entry.entry_date, [...(groups.get(entry.entry_date) ?? []), entry])
    return [...groups.entries()]
  }, [period])
  const review = reviews.find((item) => item.cycle_start === start)
  // Savings rows written by ticking an item in the savings plan.
  const planEntryIds = useMemo(() => new Set((savingPlan?.cycles ?? []).flatMap((cycle) => cycle.checks.flatMap((check) => check.ledger_entry_id ?? []))), [savingPlan])
  const cycleText = `${dayLabel(start, { month: "numeric", day: "numeric" })} ~ ${dayLabel(end, { month: "numeric", day: "numeric" })}`
  const expenseCount = period.filter((entry) => entry.entry_type === "EXPENSE").length
  // The review describes the records as they were; say so when they have changed since.
  const reviewStale = review !== undefined && (review.expense_total !== summary.expense || review.expense_count !== expenseCount)
  const todayEntries = entries.filter((entry) => entry.entry_date === today)
  const totalsText = (items: LedgerEntry[], always: LedgerEntryType | null) => typeOrder
    .map((type) => ({ type, total: sumOf(items, type) }))
    .filter(({ type, total }) => total > 0 || type === always)
    .map(({ type, total }) => `${typeMeta[type].short} ${won(total)}`).join(" · ")
  const share = (value: number) => summary.expense ? Math.round(value / summary.expense * 100) : 0
  // Money still on hand: what came in, minus what was spent, what was set aside, and any card payment for purchases never entered here.
  const balance = summary.income - summary.expense - summary.saving - summary.cardBill
  const savingRate = summary.income ? Math.round(summary.saving / summary.income * 100) : 0
  // The payday total belongs to the first day of the cycle being shown.
  const cycleAsset = assets.find((item) => item.snapshot_date === start)
  const previousAsset = assets.filter((item) => item.snapshot_date < start).at(-1)
  // The piggy bank adds up what was resisted during the goal year in progress, not the pay cycle on screen.
  const piggy = useMemo(() => {
    const kept = goal ? entries.filter((entry) => entry.entry_type === "RESISTED" && entry.entry_date >= goal.period_start && entry.entry_date <= goal.period_end) : []
    return { saved: kept.reduce((sum, entry) => sum + entry.amount, 0), count: kept.length }
  }, [entries, goal])

  function resetForm() { setPlace(""); setAmountDigits(""); setNecessity(null); setCategory(null); setEditingId(null) }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!canSave) return
    const draft: LedgerDraft = { entry_date: entryDate, entry_type: entryType, place: place.trim(), amount, necessity: entryType === "EXPENSE" ? necessity : null, category: entryType === "EXPENSE" ? category : null }
    setSaving(true)
    try {
      if (editingId !== null) await editEntry(editingId, draft)
      else {
        await addEntry(draft)
        // A new skipped purchase inside the goal year drops a coin, with confetti when it first reaches the goal.
        if (goal && draft.entry_type === "RESISTED" && draft.entry_date >= goal.period_start && draft.entry_date <= goal.period_end) {
          const target = goal.target_amount
          setBurst((previous) => ({ key: (previous?.key ?? 0) + 1, amount: draft.amount, reached: target !== null && piggy.saved < target && piggy.saved + draft.amount >= target }))
        }
      }
      resetForm()
    } catch {
      // The failure toast was already shown; keep the form so the entry can be retried.
    } finally { setSaving(false) }
  }

  function startEdit(entry: LedgerEntry) {
    setEditingId(entry.id); setEntryDate(entry.entry_date); setEntryType(entry.entry_type)
    setPlace(entry.place); setAmountDigits(String(entry.amount)); setNecessity(entry.necessity); setCategory(entry.category)
    formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" })
  }

  async function remove(id: number) {
    await removeEntry(id)
    if (editingId === id) resetForm()
  }

  async function runReview() {
    if (reviewing) return
    setReviewing(true)
    try { await analyzeCycle(start) } finally { setReviewing(false) }
  }

  async function settle(completed: boolean) {
    setSettling(true)
    try { await setTodayDone(completed) } finally { setSettling(false) }
  }

  const tile = "flex min-w-0 items-center justify-between gap-3 rounded-2xl px-4 py-3 sm:block sm:p-3"
  const tileAmount = "whitespace-nowrap text-lg font-bold tabular-nums sm:mt-1"

  return <section aria-labelledby="ledger-heading">
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div><p className="mb-1 text-sm font-semibold text-[#E85D8E]">LEDGER</p><h2 id="ledger-heading" className="font-display text-xl text-[#2B3561] md:text-2xl">돈이 어디로 가는지 적어봐요</h2><p className="mt-2 text-sm text-[#8A8FA8]">쓴 돈마다 꼭 필요했는지 표시하면, 돈이 모이지 않는 이유가 보입니다.</p></div>
      {tab === "ledger" && <Button type="button" variant={showCharts ? "default" : "outline"} aria-pressed={showCharts} onClick={() => setShowCharts(!showCharts)} className={`h-10 rounded-full ${showCharts ? "bg-[#2B3561] hover:bg-[#3A4578]" : ""}`}><ChartLine />{showCharts ? "그래프 닫기" : "그래프로 보기"}</Button>}
    </div>

    <div role="tablist" aria-label="가계부 화면" className="mb-6 grid grid-cols-2 gap-1 rounded-2xl bg-[#F6F2F9] p-1 sm:w-80">
      {(["ledger", "plan"] as const).map((id) => <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={`h-11 rounded-xl text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F4A3C0] ${tab === id ? "bg-white text-[#2B3561] shadow-sm" : "text-[#8A8FA8] hover:text-[#4A5590]"}`}>{id === "ledger" ? "가계부" : "저축 계획"}</button>)}
    </div>

    {tab === "plan" ? <SavingPlan plan={savingPlan} loading={loading} today={today} savePlan={saveSavingPlan} startCycle={startSavingCycle} setCheck={setSavingCheck} removeCycle={removeSavingCycle} /> : <>
    {goal && <PiggyBankCard target={goal.target_amount} periodStart={goal.period_start} periodEnd={goal.period_end} saved={piggy.saved} count={piggy.count} burst={burst} saveGoal={saveGoal} />}

    {showCharts && <LedgerCharts assets={assets} entries={entries} today={today} />}

    <div className="grid gap-6 lg:grid-cols-[minmax(300px,0.8fr)_minmax(0,1.2fr)]">
      <div className="grid h-fit gap-4">
        <form ref={formRef} onSubmit={submit} className="scroll-mt-4 rounded-[1.35rem] border border-[#F0D3E0] bg-white p-5 shadow-[0_8px_24px_rgba(34,64,53,0.08)] sm:p-6">
          <h3 className="flex items-center gap-2 font-bold text-[#2F3660]"><Wallet className="size-5 text-[#E85D8E]" />{editingId !== null ? "기록 수정" : "가계부 쓰기"}</h3>

          {/* Five choices share a narrow column, so each shows its short name and announces the full one. */}
          <div role="radiogroup" aria-label="지출, 수입, 저축·투자, 절제 또는 전월 카드값" className="mt-5 grid grid-cols-5 gap-1 rounded-2xl bg-[#F6F2F9] p-1">
            {typeOrder.map((type) => <button key={type} type="button" role="radio" aria-label={typeMeta[type].label} aria-checked={entryType === type} onClick={() => setEntryType(type)} className={`h-11 whitespace-nowrap rounded-xl text-[0.8rem] font-semibold transition ${entryType === type ? "bg-white text-[#2B3561] shadow-sm" : "text-[#8A8FA8] hover:text-[#4A5590]"}`}>{typeMeta[type].short}</button>)}
          </div>

          <label className="mt-4 grid gap-1.5 text-sm font-medium">날짜<Input required type="date" max={today} value={entryDate} onChange={(event) => setEntryDate(event.target.value)} className="h-11" /></label>
          <label className="mt-4 grid gap-1.5 text-sm font-medium">{typeMeta[entryType].placeLabel}<Input required autoComplete="off" maxLength={120} value={place} onChange={(event) => setPlace(event.target.value)} placeholder={typeMeta[entryType].placeholder} className="h-11 text-base" /></label>
          <label className="mt-4 grid gap-1.5 text-sm font-medium">{typeMeta[entryType].amountLabel}<span className="relative"><Input required inputMode="numeric" autoComplete="off" value={formatDigits(amountDigits)} onChange={(event) => setAmountDigits(event.target.value.replace(/\D/g, "").replace(/^0+/, "").slice(0, 10))} placeholder="0" className="h-11 pr-9 text-right text-base tabular-nums" /><span className="pointer-events-none absolute inset-y-0 right-3 grid place-items-center text-sm text-[#8A8FA8]">원</span></span></label>
          {amount > MAX_AMOUNT && <p role="alert" className="mt-1 text-xs text-[#C0456B]">금액은 10억 원 이하로 입력해 주세요.</p>}

          {entryType === "EXPENSE" && <fieldset className="mt-4">
            <legend className="text-sm font-medium">어디에 쓴 돈인가요?</legend>
            <div role="radiogroup" aria-label="지출 분류" className="mt-2 flex flex-wrap gap-2">
              {categoryOrder.map((item) => <button key={item} type="button" role="radio" aria-checked={category === item} title={categoryMeta[item].hint} onClick={() => setCategory(item)} className={`h-10 rounded-full border px-3.5 text-sm font-semibold transition ${category === item ? "border-[#2B3561] bg-[#2B3561] text-white" : "border-[#E3DCEA] bg-white text-[#5A6185] hover:bg-[#FBF9FC]"}`}>{categoryMeta[item].label}</button>)}
            </div>
            {category !== null && <p className="mt-1.5 text-xs text-[#8A8FA8]">{categoryMeta[category].hint}</p>}
          </fieldset>}
          {entryType === "EXPENSE" && <fieldset className="mt-4">
            <legend className="text-sm font-medium">꼭 써야 했던 돈인가요?</legend>
            <div role="radiogroup" aria-label="필수 지출 레벨" className="mt-2 grid gap-2">
              {necessityOrder.map((level) => <button key={level} type="button" role="radio" aria-checked={necessity === level} onClick={() => setNecessity(level)} className={`flex min-h-12 items-center gap-3 rounded-xl border px-3 py-2 text-left transition ${necessity === level ? necessityMeta[level].selected : "border-[#EFE9F4] bg-white hover:bg-[#FBF9FC]"}`}>
                <span className={`grid size-5 shrink-0 place-items-center rounded-full border-2 ${necessity === level ? "border-[#2B3561] bg-[#2B3561] text-white" : "border-[#B9BCD0] bg-white"}`}>{necessity === level && <Check className="size-3" />}</span>
                <span className="min-w-0"><span className="block text-sm font-semibold text-[#2F3660]">{necessityMeta[level].label}</span><span className="block text-xs text-[#8A8FA8]">{necessityMeta[level].hint}</span></span>
              </button>)}
            </div>
          </fieldset>}
          {entryType === "SAVING" && <p className="mt-4 rounded-xl bg-[#F1F8F3] px-3 py-2 text-xs leading-5 text-[#2F7A4F]">적금·예금·주식·연금처럼 모아 두려고 옮긴 돈입니다. 지출로 세지 않고 따로 집계합니다.</p>}
          {entryType === "CARD_BILL" && <p className="mt-4 rounded-xl bg-[#F4F1FB] px-3 py-2 text-xs leading-5 text-[#5B4DB0]">가계부에 적지 않은 카드 사용분(가계부를 쓰기 전에 쓴 것)이 통장에서 빠져나갈 때 적어요. 남은 돈에서만 빼고, 지출 통계·그래프·AI 평가에는 넣지 않습니다. 이미 지출로 적은 카드 사용분은 두 번 빠지지 않게 여기에 다시 적지 마세요.</p>}
          {entryType === "RESISTED" && <p className="mt-4 rounded-xl bg-[#FFF8E1] px-3 py-2 text-xs leading-5 text-[#8A6A12]">사고 싶었지만 참은 것과 그 값을 적어요. 실제로 쓴 돈이 아니라서 지출·수입에는 넣지 않고, 위쪽 절제 저금통에 쌓입니다.</p>}

          <div className="mt-5 flex gap-2">
            {editingId !== null && <Button type="button" variant="outline" onClick={resetForm} className="h-11"><X />취소</Button>}
            <Button type="submit" disabled={saving || !canSave} className="h-11 flex-1 bg-[#2B3561] hover:bg-[#3A4578]">{editingId !== null ? <Save /> : <Plus />}{saving ? "저장 중" : editingId !== null ? "수정 저장" : entryType === "RESISTED" ? "저금통에 넣기" : "기록 추가"}</Button>
          </div>
        </form>

        <section aria-labelledby="ledger-done-heading" className={`rounded-[1.35rem] border p-5 ${done ? "border-[#CFE3D6] bg-[#F1F8F3]" : "border-[#F0D3E0] bg-[#FFF2F7]"}`}>
          <h3 id="ledger-done-heading" className="font-bold text-[#2F3660]">{done ? "오늘 가계부 작성 완료" : "오늘 쓴 돈을 다 적었나요?"}</h3>
          <p className="mt-1 text-sm text-[#5A6185]">오늘 {totalsText(todayEntries, "EXPENSE")} · {todayEntries.length}건</p>
          <p className="mt-1 text-xs text-[#8A8FA8]">{done ? "오늘 체크리스트의 ‘가계부 쓰기’가 완료로 표시됐습니다." : "작성 완료를 누르면 오늘 체크리스트의 ‘가계부 쓰기’가 완료됩니다. 쓴 돈이 없는 날도 눌러 주세요."}</p>
          {done
            ? <Button type="button" variant="ghost" size="sm" disabled={settling} onClick={() => void settle(false)} className="mt-3 text-[#5A6185]"><Undo2 />완료 취소</Button>
            : <Button type="button" disabled={settling} onClick={() => void settle(true)} className="mt-3 h-11 w-full rounded-xl bg-[#E85D8E] text-white hover:bg-[#D94C7E]"><Check />{settling ? "처리 중" : "작성 완료"}</Button>}
          {assetPending && <div className="mt-3 rounded-xl border border-[#D7C8F0] bg-white p-3">
            <p className="text-sm font-semibold text-[#2F3660]">오늘은 월급날이에요</p>
            <p className="mt-1 text-xs leading-5 text-[#5A6185]">체크리스트의 ‘자산 기록’은 위 버튼이 아니라, 월급날 자산 금액을 저장하면 완료됩니다.</p>
            <Button type="button" variant="outline" size="sm" onClick={() => { setTab("ledger"); setOffset(0); window.setTimeout(goToAsset, 0) }} className="mt-2 h-9 rounded-full border-[#7A6BC9] text-[#5B4DB0]"><Landmark />자산 적으러 가기</Button>
          </div>}
        </section>

        {/* Kept small here; the review itself opens in a dialog only when asked for. */}
        <section aria-labelledby="ledger-review-heading" className="flex items-center justify-between gap-3 rounded-[1.35rem] border border-[#EFE9F4] bg-white px-4 py-3">
          <div className="min-w-0"><h3 id="ledger-review-heading" className="flex items-center gap-1.5 text-sm font-bold text-[#2F3660]"><Sparkles className="size-4 shrink-0 text-[#E85D8E]" />AI 가계부 평가</h3><p className="mt-0.5 text-xs text-[#8A8FA8]">{cycleText} 주기 · {review ? `${dayLabel(dateKey(review.updated_at), { month: "numeric", day: "numeric" })} 평가${reviewStale ? ", 이후 기록 바뀜" : ""}` : "아직 평가 전"}</p></div>
          <Dialog open={reviewOpen} onOpenChange={setReviewOpen}>
            <DialogTrigger asChild><Button type="button" size="sm" variant="outline" className="h-9 shrink-0 rounded-full">{review ? "평가 보기" : "평가하기"}</Button></DialogTrigger>
            <DialogContent className="max-h-[88svh] overflow-y-auto rounded-[1.35rem] sm:max-w-2xl">
              <DialogHeader><DialogTitle className="flex items-center gap-2 text-left text-[#2F3660]"><Sparkles className="size-5 shrink-0 text-[#E85D8E]" />{cycleText} 가계부 평가</DialogTitle><DialogDescription className="text-left leading-6">분류와 필요도를 바탕으로 돈이 어디서 새는지 짚어 줍니다.{offset === 0 && " 아직 진행 중인 주기라 지금까지 적은 기록만으로 평가합니다."} 평가할 때 이 주기에 적은 사용처와 금액이 OpenAI로 전송됩니다.</DialogDescription></DialogHeader>
              <div>
                <Button type="button" disabled={reviewing || expenseCount === 0} onClick={() => void runReview()} className="h-11 w-full bg-[#2B3561] hover:bg-[#3A4578] sm:w-auto">{reviewing ? <LoaderCircle className="animate-spin" /> : <Sparkles />}{reviewing ? "평가 중 (최대 1분)" : review ? "다시 평가하기" : "GPT로 평가하기"}</Button>
                {expenseCount === 0 && <p className="mt-2 text-xs text-[#8A8FA8]">이 주기에 적은 지출이 있어야 평가할 수 있습니다.</p>}
              </div>
              {review && <div className="space-y-4 border-t border-[#E3DCEA] pt-4">
                {reviewStale && <p role="status" className="rounded-xl border border-[#F2DE9A] bg-[#FFFBEA] px-3 py-2 text-xs leading-5 text-[#8A6A12]">평가한 뒤에 지출 기록이 바뀌었습니다. 아래 내용은 {won(review.expense_total)} · {review.expense_count}건을 기준으로 한 평가입니다.</p>}
                <p className="break-words leading-7 text-[#2F3660]">{review.summary}</p>
                {review.biggest_issue && <div className="rounded-xl border border-[#F7C6D3] bg-[#FFF1F4] p-4"><h4 className="font-bold text-[#A63A5C]">가장 크게 샌 곳</h4><p className="mt-2 break-words text-sm leading-6 text-[#7B4A5A]">{review.biggest_issue}</p></div>}
                {review.next_actions.length > 0 && <div className="rounded-xl border border-[#D7C8F0] bg-[#FBF9FC] p-4"><h4 className="font-bold text-[#4A5590]">다음 주기에 바꿀 것</h4><ol className="mt-2 space-y-2 text-sm leading-6 text-[#2F3660]">{review.next_actions.map((item, index) => <li key={`${index}:${item}`} className="flex gap-2"><span className="grid size-6 shrink-0 place-items-center rounded-full bg-[#E85D8E] text-xs font-bold text-white">{index + 1}</span><span className="min-w-0 break-words">{item}</span></li>)}</ol></div>}
                <div className="grid gap-4 sm:grid-cols-2"><ReviewList title="줄일 수 있는 지출" items={review.cut_candidates} tone="cut" /><ReviewList title="잘한 점" items={review.good_points} tone="good" /></div>
                <p className="text-xs text-[#8A8FA8]">{dayLabel(dateKey(review.updated_at), { month: "long", day: "numeric" })} 평가 · AI가 쓴 참고 의견이며 금융 상품 추천은 하지 않습니다.</p>
              </div>}
            </DialogContent>
          </Dialog>
        </section>
      </div>

      <div className="grid min-w-0 gap-4">
        <section aria-label="월급 주기 요약" className="rounded-[1.35rem] border bg-white p-4 sm:p-5">
          <div className="flex items-center justify-between gap-3">
            <Button type="button" variant="outline" size="icon" aria-label="이전 월급 주기" onClick={() => setOffset(offset - 1)} className="size-9 shrink-0"><ChevronLeft /></Button>
            <div className="min-w-0 text-center"><p className="font-display text-lg text-[#2B3561]">{dayLabel(start, { month: "long", day: "numeric" })} ~ {dayLabel(end, { month: "long", day: "numeric" })}</p><p className="text-xs text-[#8A8FA8]">{offset === 0 ? "이번 월급 주기" : "지난 월급 주기"} · 매월 {PAY_DAY}일 시작</p></div>
            <Button type="button" variant="outline" size="icon" aria-label="다음 월급 주기" disabled={offset >= 0} onClick={() => setOffset(offset + 1)} className="size-9 shrink-0"><ChevronRight /></Button>
          </div>

          {/* Rows on phones so an amount never breaks mid-number; a two-by-two grid once there is room. */}
          <div className="mt-4 grid gap-2 sm:grid-cols-2">
            <div className={`${tile} bg-[#E4EEFF]`}><p className="text-xs font-semibold text-[#3F5FA8]">수입</p><p className={`${tileAmount} text-[#2B3561]`}>{won(summary.income)}</p></div>
            <div className={`${tile} bg-[#FFE4EE]`}><p className="text-xs font-semibold text-[#C0456B]">지출</p><p className={`${tileAmount} text-[#2B3561]`}>{won(summary.expense)}</p></div>
            <div className={`${tile} bg-[#DDF3E4]`}><p className="flex items-center gap-1 text-xs font-semibold text-[#2F7A4F]"><PiggyBank className="size-3.5" />저축·투자</p><p className={`${tileAmount} text-[#2B3561]`}>{won(summary.saving)}</p></div>
            <div className={`${tile} bg-[#E8E3FB]`}><p className="text-xs font-semibold text-[#5B4EA8]">남은 돈</p><p className={`${tileAmount} ${balance < 0 ? "text-[#C0456B]" : "text-[#2B3561]"}`}>{balance < 0 ? "-" : ""}{won(Math.abs(balance))}</p></div>
          </div>
          {summary.resistedCount > 0 && <div className="mt-2 flex items-center justify-between gap-3 rounded-2xl bg-[#FFF1CC] px-4 py-3"><p className="text-xs font-semibold text-[#8A6A12]">참은 소비 {summary.resistedCount}번</p><p className="whitespace-nowrap text-lg font-bold tabular-nums text-[#2B3561]">{won(summary.resisted)}</p></div>}
          {summary.cardBillCount > 0 && <div className="mt-2 flex items-center justify-between gap-3 rounded-2xl bg-[#F4F1FB] px-4 py-3"><p className="text-xs font-semibold text-[#5B4DB0]">전월 카드값 {summary.cardBillCount}건<span className="block font-normal text-[#8A8FA8]">지출 통계에는 넣지 않음</span></p><p className="whitespace-nowrap text-lg font-bold tabular-nums text-[#2B3561]">-{won(summary.cardBill)}</p></div>}
          <p className="mt-2 text-xs text-[#8A8FA8]">남은 돈 = 수입 − 지출 − 저축·투자{summary.cardBillCount > 0 && " − 전월 카드값"}{summary.income > 0 && ` · 수입의 ${savingRate}%를 저축·투자했습니다`}</p>

          <AssetCard key={`${start}:${cycleAsset?.amount ?? "none"}:${cycleAsset?.travel_amount ?? "none"}`} day={start} current={cycleAsset} previous={previousAsset} saveAsset={saveAsset} removeAsset={removeAsset} pendingPrompt={assetPending && start === today} />

          <div className="mt-5 border-t border-[#EFE9F4] pt-4">
            <h3 className="text-sm font-bold text-[#2F3660]">지출은 얼마나 꼭 필요했나요</h3>
            {summary.expense === 0 ? <p className="mt-2 text-sm text-[#A3A7BC]">이 주기에 기록한 지출이 없습니다.</p> : <>
              <div role="img" aria-label={necessityOrder.map((level) => `${necessityMeta[level].label} ${share(summary.byLevel[level])}%`).join(", ")} className="mt-3 flex h-3 overflow-hidden rounded-full bg-[#F3EFF7]">{necessityOrder.map((level) => summary.byLevel[level] > 0 && <span key={level} className={necessityMeta[level].bar} style={{ width: `${summary.byLevel[level] / summary.expense * 100}%` }} />)}</div>
              <p className="mt-2 text-xs text-[#8A8FA8]">항목을 누르면 어떤 지출이 들어 있는지 볼 수 있어요.</p>
              <ul className="mt-2 grid gap-1">{necessityOrder.map((level) => {
                const items = levelEntries[level]
                const open = openLevel === level && items.length > 0
                return <li key={level}>
                  <button type="button" aria-expanded={open} aria-controls={`ledger-level-${level}`} disabled={items.length === 0} onClick={() => setOpenLevel(open ? null : level)} className={`-mx-2 flex min-h-10 w-[calc(100%+1rem)] flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-xl px-2 py-1.5 text-left text-sm transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F4A3C0] enabled:hover:bg-[#FBF9FC] ${open ? "bg-[#FBF9FC]" : ""}`}>
                    <span className="flex items-center gap-1.5 whitespace-nowrap"><span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${necessityMeta[level].chip}`}>{necessityMeta[level].label}</span><span className="text-xs text-[#8A8FA8]">{items.length}건</span>{items.length > 0 && <ChevronDown aria-hidden="true" className={`size-4 shrink-0 text-[#8A8FA8] transition-transform ${open ? "rotate-180" : ""}`} />}</span>
                    <span className="ml-auto shrink-0 whitespace-nowrap tabular-nums text-[#2F3660]"><span className="font-semibold">{won(summary.byLevel[level])}</span><span className="ml-2 inline-block w-10 text-right text-[#8A8FA8]">{share(summary.byLevel[level])}%</span></span>
                  </button>
                  {open && <ul id={`ledger-level-${level}`} aria-label={`${necessityMeta[level].label} 지출 내역`} className="mb-2 mt-1 divide-y divide-[#F3EFF7] rounded-xl border border-[#EFE9F4] bg-white">{items.map((entry) => <li key={entry.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                    <div className="min-w-0 flex-1"><p className="break-words font-medium text-[#2F3660]">{entry.place}</p><p className="mt-0.5 text-xs text-[#8A8FA8]">{dayLabel(entry.entry_date, { month: "numeric", day: "numeric", weekday: "short" })} · {entry.category ? categoryMeta[entry.category].label : UNCATEGORIZED}</p></div>
                    <p className="shrink-0 font-semibold tabular-nums text-[#2F3660]">{won(entry.amount)}</p>
                  </li>)}</ul>}
                </li>
              })}</ul>
              <p className="mt-3 rounded-xl bg-[#FBF9FC] px-3 py-2 text-sm text-[#5A6185]">줄일 수 있었던 돈은 <strong className="text-[#2B3561]">{won(summary.reducible)}</strong>으로, 지출의 {share(summary.reducible)}%입니다.</p>
            </>}
          </div>

          <div className="mt-5 border-t border-[#EFE9F4] pt-4">
            <h3 className="text-sm font-bold text-[#2F3660]">어디에 얼마나 썼나요</h3>
            {byCategory.length === 0 ? <p className="mt-2 text-sm text-[#A3A7BC]">이 주기에 기록한 지출이 없습니다.</p> : <ul className="mt-3 grid gap-4">{byCategory.map((row) => <li key={row.key}>
              <div className="flex items-baseline justify-between gap-3 text-sm"><span className="font-semibold text-[#2F3660]">{row.label}</span><span className="tabular-nums text-[#2F3660]"><span className="font-semibold">{won(row.total)}</span><span className="ml-2 inline-block w-10 text-right text-[#8A8FA8]">{share(row.total)}%</span></span></div>
              <div role="img" aria-label={necessityOrder.map((level) => `${necessityMeta[level].label} ${won(row.byLevel[level])}`).join(", ")} className="mt-1.5 flex h-2.5 overflow-hidden rounded-full bg-[#F3EFF7]">{necessityOrder.map((level) => row.byLevel[level] > 0 && <span key={level} className={necessityMeta[level].bar} style={{ width: `${row.byLevel[level] / row.total * 100}%` }} />)}</div>
              <p className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-xs text-[#5A6185]">{necessityOrder.filter((level) => row.byLevel[level] > 0).map((level) => <span key={level} className="inline-flex items-center gap-1.5"><span aria-hidden="true" className={`size-2 rounded-full ${necessityMeta[level].bar}`} />{necessityMeta[level].label}<span className="font-semibold tabular-nums text-[#2F3660]">{won(row.byLevel[level])}</span></span>)}</p>
            </li>)}</ul>}
          </div>
        </section>

        <section className="min-w-0 rounded-[1.35rem] border bg-white" aria-label="가계부 기록">
          <div className="flex items-center justify-between gap-3 border-b border-[#EFE9F4] px-4 py-3 sm:px-5"><h3 className="font-bold text-[#2F3660]">기록</h3><p className="text-sm text-[#8A8FA8]">{period.length}건</p></div>
          {loading ? <div className="p-4"><LoadingCards /></div> : period.length === 0 ? <div className="px-4 py-12 text-center"><p className="font-medium text-[#5A6185]">이 주기에 적은 기록이 없습니다</p><p className="mt-1 text-sm text-[#A3A7BC]">오늘 쓴 돈부터 하나씩 적어 보세요.</p></div> : <ul>{days.map(([day, items]) => <li key={day}>
            <div className="flex items-center justify-between gap-3 bg-[#FBF9FC] px-4 py-2 text-xs font-semibold text-[#8A8FA8] sm:px-5"><span className="shrink-0">{dayLabel(day, { month: "long", day: "numeric", weekday: "short" })}</span><span className="text-right tabular-nums">{totalsText(items, null)}</span></div>
            <ul className="divide-y divide-[#F3EFF7]">{items.map((entry) => {
              const meta = typeMeta[entry.entry_type]
              const level = entry.entry_type === "EXPENSE" && entry.necessity ? necessityMeta[entry.necessity] : null
              return <li key={entry.id} className={`flex items-center gap-2 px-4 py-3 sm:gap-3 sm:px-5 ${editingId === entry.id ? "bg-[#FFF8FB]" : ""}`}>
                <div className="min-w-0 flex-1"><p className="break-words font-medium text-[#2F3660]">{entry.place}</p><p className="mt-1 flex flex-wrap gap-1">{entry.entry_type === "EXPENSE" && <span className="rounded-full bg-[#F3EFF7] px-2 py-0.5 text-[0.7rem] font-semibold text-[#5A6185]">{entry.category ? categoryMeta[entry.category].label : UNCATEGORIZED}</span>}<span className={`rounded-full px-2 py-0.5 text-[0.7rem] font-semibold ${level ? level.chip : meta.chip}`}>{level ? level.label : meta.label}</span>{planEntryIds.has(entry.id) && <span className="rounded-full bg-[#DDF3E4] px-2 py-0.5 text-[0.7rem] font-semibold text-[#2F7A4F]">저축 계획에서 체크</span>}</p></div>
                <p className={`shrink-0 text-right font-bold tabular-nums ${meta.amount}`}>{meta.sign}{won(entry.amount)}</p>
                <div className="flex shrink-0 gap-0.5"><Button type="button" size="icon" variant="ghost" aria-label={`${entry.place} 수정`} onClick={() => startEdit(entry)} className="size-8 text-[#5A6185]"><Pencil className="size-4" /></Button><AlertDialog><AlertDialogTrigger asChild><Button type="button" size="icon" variant="ghost" aria-label={`${entry.place} 삭제`} className="size-8 text-[#C06A84]"><Trash2 className="size-4" /></Button></AlertDialogTrigger><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>이 기록을 삭제할까요?</AlertDialogTitle><AlertDialogDescription>{entry.place} · {won(entry.amount)} 기록이 삭제되며 되돌릴 수 없습니다.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel>취소</AlertDialogCancel><AlertDialogAction variant="destructive" onClick={() => void remove(entry.id)}>삭제</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog></div>
              </li>
            })}</ul>
          </li>)}</ul>}
        </section>
      </div>
    </div>
    </>}
  </section>
}

function ReviewList({ title, items, tone }: { title: string; items: string[]; tone: "good" | "cut" }) {
  return <div className={`rounded-xl border p-4 ${tone === "good" ? "border-[#CFE3D6] bg-[#F1F8F3]" : "border-[#F2DE9A] bg-[#FFFBEA]"}`}><h4 className="font-bold text-[#2F3660]">{title}</h4>{items.length ? <ul className="mt-2 space-y-2 text-sm leading-6 text-[#5A6185]">{items.map((item, index) => <li key={`${index}:${item}`} className="break-words">• {item}</li>)}</ul> : <p className="mt-2 text-sm text-[#A3A7BC]">해당 없음</p>}</div>
}

// One total per payday, with the travel fund next to it. It is keyed by the cycle and the saved amounts so the fields restart from the stored values.
const ASSET_INPUT_ID = "ledger-asset-amount"

function AssetCard({ day, current, previous, saveAsset, removeAsset, pendingPrompt }: {
  // True on payday while today's "자산 기록" item is still open.
  pendingPrompt: boolean
  day: string
  current: AssetSnapshot | undefined
  previous: AssetSnapshot | undefined
  saveAsset: (day: string, amount: number, travelAmount: number) => Promise<void>
  removeAsset: (id: number) => Promise<void>
}) {
  const [digits, setDigits] = useState(current ? String(current.amount) : "")
  const [travelDigits, setTravelDigits] = useState(current?.travel_amount ? String(current.travel_amount) : "")
  const [saving, setSaving] = useState(false)
  const amount = Number(digits || 0)
  const travel = Number(travelDigits || 0)
  // The total is required; the travel fund may stay empty and then counts as 0.
  const changed = digits !== "" && amount <= MAX_ASSET && travel <= MAX_ASSET && (amount !== current?.amount || travel !== (current?.travel_amount ?? 0))
  const diff = current && previous ? current.amount - previous.amount : null
  const travelDiff = current && previous && (current.travel_amount > 0 || previous.travel_amount > 0) ? current.travel_amount - previous.travel_amount : null
  const cleanDigits = (value: string) => value.replace(/\D/g, "").replace(/^0+(?=\d)/, "").slice(0, 13)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!changed) return
    setSaving(true)
    try { await saveAsset(day, amount, travel) } finally { setSaving(false) }
  }

  return <form onSubmit={submit} className={`mt-4 rounded-2xl border bg-[#FBF9FC] p-3 sm:p-4 ${pendingPrompt ? "border-[#7A6BC9] ring-2 ring-[#E4DDF7]" : "border-dashed border-[#D7C8F0]"}`}>
    <div className="flex items-center justify-between gap-2">
      <p className="flex items-center gap-1.5 text-sm font-bold text-[#2F3660]"><Landmark className="size-4 text-[#7A6BC9]" />{dayLabel(day, { month: "long", day: "numeric" })} 월급날 자산</p>
      {current && <AlertDialog><AlertDialogTrigger asChild><Button type="button" size="icon" variant="ghost" aria-label="자산 기록 삭제" className="size-7 text-[#C06A84]"><Trash2 className="size-4" /></Button></AlertDialogTrigger><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>이 자산 기록을 삭제할까요?</AlertDialogTitle><AlertDialogDescription>{dayLabel(day, { month: "long", day: "numeric" })} 자산 {won(current.amount)} 기록이 삭제됩니다.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel>취소</AlertDialogCancel><AlertDialogAction variant="destructive" onClick={() => void removeAsset(current.id)}>삭제</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>}
    </div>
    <p className="mt-1 text-xs text-[#8A8FA8]">통장·예적금·투자를 모두 더한 금액을 월급날마다 적어 두면 한 달 사이의 변화가 보입니다.</p>
    <div className="mt-3 flex gap-2">
      <span className="relative min-w-0 flex-1"><Input id={ASSET_INPUT_ID} aria-label="월급날 자산 금액" inputMode="numeric" autoComplete="off" value={formatDigits(digits)} onChange={(event) => setDigits(cleanDigits(event.target.value))} placeholder="0" className="h-11 bg-white pr-9 text-right text-base tabular-nums" /><span className="pointer-events-none absolute inset-y-0 right-3 grid place-items-center text-sm text-[#8A8FA8]">원</span></span>
      <Button type="submit" disabled={saving || !changed} className="h-11 shrink-0 bg-[#7A6BC9] text-white hover:bg-[#6A5BB9]"><Save />{saving ? "저장 중" : current ? "수정" : "저장"}</Button>
    </div>
    {pendingPrompt && <p className="mt-1 text-xs font-semibold text-[#5B4DB0]">금액을 적고 저장하면 오늘 체크리스트의 ‘자산 기록’이 완료됩니다.</p>}
    {amount > MAX_ASSET && <p role="alert" className="mt-1 text-xs text-[#C0456B]">자산은 1조 원 이하로 입력해 주세요.</p>}
    <label className="mt-3 flex items-center gap-2">
      <span className="flex shrink-0 items-center gap-1.5 text-sm font-semibold text-[#2F3660]"><Plane className="size-4 text-[#E08A3C]" />여행 자금</span>
      <span className="relative min-w-0 flex-1"><Input aria-label="여행 자금 금액" inputMode="numeric" autoComplete="off" value={formatDigits(travelDigits)} onChange={(event) => setTravelDigits(cleanDigits(event.target.value))} placeholder="0" className="h-10 bg-white pr-9 text-right text-base tabular-nums" /><span className="pointer-events-none absolute inset-y-0 right-3 grid place-items-center text-sm text-[#8A8FA8]">원</span></span>
    </label>
    <p className="mt-1 text-xs text-[#8A8FA8]">여행을 위해 모아 둔 돈을 따로 적습니다. 위 자산 금액에 더해지지 않고, 비워 두면 0원으로 저장됩니다.</p>
    {travel > MAX_ASSET && <p role="alert" className="mt-1 text-xs text-[#C0456B]">여행 자금은 1조 원 이하로 입력해 주세요.</p>}
    {diff !== null && previous && <p className="mt-2 text-sm text-[#5A6185]">{dayLabel(previous.snapshot_date, { month: "long", day: "numeric" })} 기록보다 <strong className={diff < 0 ? "text-[#C0456B]" : "text-[#2F7A4F]"}>{diff < 0 ? "-" : "+"}{won(Math.abs(diff))}</strong>{travelDiff !== null && <> · 여행 자금 <strong className={travelDiff < 0 ? "text-[#C0456B]" : "text-[#2F7A4F]"}>{travelDiff < 0 ? "-" : "+"}{won(Math.abs(travelDiff))}</strong></>}</p>}
  </form>
}
