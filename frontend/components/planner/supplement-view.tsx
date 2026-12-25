"use client"

import { FormEvent, useState } from "react"
import { Check, ChevronLeft, ChevronRight, Frown, Pill, Plus, Smile, Trash2, Undo2 } from "lucide-react"
import type { Supplement, SupplementState, TodayItem } from "@/lib/types"
import { dateKey, formatDate } from "@/components/planner/helpers"
import { LoadingCards } from "@/components/planner/shared"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"

const RECENT_DAYS = 14
const noon = (day: string) => `${day}T12:00:00+09:00`

function shiftDay(day: string, offset: number) {
  const value = new Date(noon(day))
  value.setUTCDate(value.getUTCDate() + offset)
  return dateKey(value)
}

// How often a day was dizzy, drawn as a bar so "taken" and "not taken" can be compared at a glance.
function RateRow({ label, days, dizzy, color }: { label: string; days: number; dizzy: number; color: string }) {
  const percent = days ? Math.round(dizzy / days * 100) : 0
  return <div className="flex items-center gap-2 text-xs text-[#5A6185]">
    <span className="w-14 shrink-0">{label}</span>
    <span aria-hidden="true" className="h-2 min-w-0 flex-1 overflow-hidden rounded-full bg-[#EFE9F4]"><span className="block h-full rounded-full" style={{ width: `${percent}%`, backgroundColor: color }} /></span>
    <span className="w-24 shrink-0 text-right tabular-nums">{days ? <>{days}일 중 <strong className="text-[#2F3660]">{dizzy}일</strong></> : "기록 없음"}</span>
  </div>
}

// The two answers to "were you dizzy after that day's supplements?"; pressing the chosen one again clears it.
function DizzyButtons({ label, dizzy, disabled, answer }: { label: string; dizzy: boolean | null; disabled: boolean; answer: (value: boolean | null) => void }) {
  return <div role="group" aria-label={label} className="mt-3 grid grid-cols-2 gap-2">
    <Button type="button" variant="outline" aria-pressed={dizzy === false} disabled={disabled} onClick={() => answer(dizzy === false ? null : false)} className={`h-11 min-w-0 gap-1.5 px-2 text-sm ${dizzy === false ? "border-[#7CC79A] bg-[#E3F4EA] text-[#2F7A4F] hover:bg-[#D6EEDF] hover:text-[#2F7A4F]" : "bg-white text-[#5A6185]"}`}><Smile />괜찮았어요</Button>
    <Button type="button" variant="outline" aria-pressed={dizzy === true} disabled={disabled} onClick={() => answer(dizzy === true ? null : true)} className={`h-11 min-w-0 gap-1.5 px-2 text-sm ${dizzy === true ? "border-[#F4A3C0] bg-[#FDE7EF] text-[#C2497A] hover:bg-[#FBD9E6] hover:text-[#C2497A]" : "bg-white text-[#5A6185]"}`}><Frown />어지러웠어요</Button>
  </div>
}

export function SupplementView({ loading, state, addSupplement, removeSupplement, toggleIntake, setDizzy, todayPrompt, setTodayDone }: {
  // Today's "영양제 기록" checklist item; "기록 완료" on this page settles it.
  todayPrompt: TodayItem | undefined
  setTodayDone: (completed: boolean) => Promise<void>
  loading: boolean
  state: SupplementState
  addSupplement: (name: string) => Promise<boolean>
  removeSupplement: (id: number) => Promise<boolean>
  toggleIntake: (id: number, day: string, taken: boolean) => Promise<boolean>
  setDizzy: (day: string, dizzy: boolean | null) => Promise<boolean>
}) {
  const today = dateKey(new Date())
  const [day, setDay] = useState(today)
  const [name, setName] = useState("")
  const [adding, setAdding] = useState(false)
  const [pending, setPending] = useState<number | "dizzy" | "done" | null>(null)

  const record = state.days.find((item) => item.record_date === day)
  const takenIds = new Set(record?.taken_ids ?? [])
  const dizzy = record?.dizzy ?? null
  // A removed supplement still shows on the days it was taken, so an old tick can be seen and undone.
  const shown = state.supplements.filter((item) => item.archived_on === null || takenIds.has(item.id))
  const byId = new Map<number, Supplement>(state.supplements.map((item) => [item.id, item]))
  const compared = state.summary
    .filter((item) => item.taken_days + item.skipped_days > 0 && byId.has(item.supplement_id))
    .map((item) => ({ ...item, gap: (item.taken_days ? item.taken_dizzy_days / item.taken_days : 0) - (item.skipped_days ? item.skipped_dizzy_days / item.skipped_days : 0) }))
    .sort((left, right) => right.gap - left.gap || left.supplement_id - right.supplement_id)
  const answeredDays = state.days.filter((item) => item.dizzy !== null).length
  const dayText = formatDate(noon(day), { month: "long", day: "numeric", weekday: "short" })
  const done = todayPrompt?.status === "COMPLETED"
  // Dizziness shows up later, so each day is asked about on the following day.
  const yesterday = shiftDay(today, -1)
  const yesterdayRecord = state.days.find((item) => item.record_date === yesterday)
  const yesterdayNames = (yesterdayRecord?.taken_ids ?? []).map((id) => byId.get(id)?.name).filter(Boolean)
  const askYesterday = state.supplements.length > 0 && day !== yesterday && (yesterdayRecord?.dizzy ?? null) === null

  async function submit(event: FormEvent) {
    event.preventDefault()
    const value = name.trim()
    if (!value) return
    setAdding(true)
    try { if (await addSupplement(value)) setName("") } finally { setAdding(false) }
  }

  async function settle(completed: boolean) {
    if (pending !== null) return
    setPending("done")
    try { await setTodayDone(completed) } finally { setPending(null) }
  }

  async function run(key: number | "dizzy", action: () => Promise<boolean>) {
    if (pending !== null) return
    setPending(key)
    try { await action() } finally { setPending(null) }
  }

  if (loading) return <LoadingCards />

  return <section aria-labelledby="supplement-heading">
    <div className="mb-6"><p className="mb-1 text-sm font-semibold text-[#E85D8E]">SUPPLEMENTS</p><h2 id="supplement-heading" className="font-display text-xl text-[#2B3561] md:text-2xl">먹은 영양제와 그날의 컨디션을 남겨요</h2><p className="mt-2 text-sm text-[#8A8FA8]">목록을 만들어 두고 그날 먹은 것에 체크합니다. 어지러웠는지는 다음 날 답하고, 쌓이면 어떤 영양제를 먹은 날 어지러운지 비교해 볼 수 있습니다.</p></div>

    {askYesterday && <div className="mb-6 rounded-[1.35rem] border border-[#F2DE9A] bg-[#FFFBEA] p-4 sm:p-5">
      <p className="text-sm font-bold text-[#2F3660]">어제({formatDate(noon(yesterday), { month: "long", day: "numeric" })}) 먹고 나서 어지러웠나요?</p>
      <p className="mt-1 break-words text-xs leading-5 text-[#6B5410]">어제 먹은 것: {yesterdayNames.length ? yesterdayNames.join(", ") : "체크한 것 없음"}</p>
      <div className="sm:max-w-md"><DizzyButtons label="어제 먹고 나서 어지러웠는지" dizzy={null} disabled={pending !== null} answer={(value) => void run("dizzy", () => setDizzy(yesterday, value))} /></div>
    </div>}

    <div className="grid gap-6 lg:grid-cols-2">
      <div className="h-fit rounded-[1.35rem] border border-[#F0D3E0] bg-white p-5 shadow-[0_8px_24px_rgba(34,64,53,0.08)] sm:p-6">
        <div className="flex items-center justify-between gap-2">
          <Button type="button" size="icon" variant="ghost" aria-label="이전 날" onClick={() => setDay(shiftDay(day, -1))} className="size-9 shrink-0 rounded-full"><ChevronLeft /></Button>
          <p className="min-w-0 text-center font-bold text-[#2F3660]">{dayText}{day === today && <span className="ml-2 rounded-full bg-[#FFE4EE] px-2 py-0.5 text-xs font-semibold text-[#C2497A]">오늘</span>}</p>
          <Button type="button" size="icon" variant="ghost" aria-label="다음 날" disabled={day >= today} onClick={() => setDay(shiftDay(day, 1))} className="size-9 shrink-0 rounded-full"><ChevronRight /></Button>
        </div>

        <h3 className="mt-5 flex items-center gap-2 text-sm font-bold text-[#2F3660]"><Pill className="size-4 text-[#E85D8E]" />먹은 영양제{shown.length > 0 && <span className="font-medium text-[#8A8FA8]">{takenIds.size} / {shown.length}</span>}</h3>
        {shown.length ? <ul className="mt-3 divide-y divide-[#F3EFF7]">{shown.map((item) => { const taken = takenIds.has(item.id); return <li key={item.id} className="flex items-center gap-3 py-2.5">
          <Checkbox id={`supplement-${item.id}`} checked={taken} disabled={pending !== null} onCheckedChange={() => void run(item.id, () => toggleIntake(item.id, day, !taken))} className="size-6 shrink-0 rounded-[6px] border-[#8A8FA8] data-[state=checked]:border-[#E85D8E] data-[state=checked]:bg-[#E85D8E] data-[state=checked]:text-white" />
          <label htmlFor={`supplement-${item.id}`} className={`min-w-0 flex-1 break-words font-medium ${taken ? "text-[#2F3660]" : "text-[#5A6185]"}`}>{item.name}{item.archived_on !== null && <span className="ml-2 rounded-full bg-[#F3EFF7] px-2 py-0.5 text-xs font-medium text-[#8A8FA8]">목록에서 뺌</span>}</label>
          {item.archived_on === null && <AlertDialog><AlertDialogTrigger asChild><Button type="button" size="icon" variant="ghost" aria-label={`${item.name} 삭제`} className="size-8 shrink-0 text-[#C06A84] opacity-70 hover:opacity-100"><Trash2 className="size-4" /></Button></AlertDialogTrigger><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>{item.name}을(를) 목록에서 뺄까요?</AlertDialogTitle><AlertDialogDescription>매일 체크하는 목록에서 사라집니다. 지금까지 먹은 날의 기록은 비교를 위해 남고, 같은 이름으로 다시 추가하면 이어집니다.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel>취소</AlertDialogCancel><AlertDialogAction variant="destructive" onClick={() => void removeSupplement(item.id)}>빼기</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>}
        </li> })}</ul> : <p className="mt-3 rounded-xl border border-dashed px-4 py-6 text-center text-sm text-[#8A8FA8]">아직 등록한 영양제가 없습니다. 아래에 이름을 적어 추가해 보세요.</p>}

        <form onSubmit={submit} className="mt-3 flex gap-2">
          <Input aria-label="추가할 영양제 이름" maxLength={60} value={name} onChange={(event) => setName(event.target.value)} placeholder="예: 마그네슘" className="h-11 min-w-0 flex-1 bg-[#FBF9FC] text-base" />
          <Button type="submit" disabled={adding || !name.trim()} className="h-11 shrink-0 bg-[#F48FB1] text-[#2B3561] hover:bg-[#F27AA5]"><Plus />추가</Button>
        </form>

        {day === today ? <>
          <div className={`mt-5 rounded-2xl border p-4 ${done ? "border-[#CFE3D6] bg-[#F1F8F3]" : "border-[#F0D3E0] bg-[#FFF2F7]"}`}>
            <p className="text-sm font-bold text-[#2F3660]">{done ? "오늘 영양제 기록 완료" : "오늘 먹은 걸 다 체크했나요?"}</p>
            <p className="mt-1 text-xs leading-5 text-[#8A8FA8]">{done ? "오늘 체크리스트의 ‘영양제 기록’이 완료로 표시됐습니다. 완료한 뒤에도 체크는 고칠 수 있습니다." : "기록 완료를 누르면 오늘 체크리스트의 ‘영양제 기록’이 완료됩니다. 하나도 안 먹은 날도 눌러 주세요."}</p>
            {todayPrompt === undefined ? <p className="mt-2 text-xs text-[#8A8FA8]">오늘 체크리스트를 불러온 뒤에 누를 수 있습니다.</p> : done
              ? <Button type="button" variant="ghost" size="sm" disabled={pending !== null} onClick={() => void settle(false)} className="mt-3 text-[#5A6185]"><Undo2 />완료 취소</Button>
              : <Button type="button" disabled={pending !== null} onClick={() => void settle(true)} className="mt-3 h-11 w-full rounded-xl bg-[#E85D8E] text-white hover:bg-[#D94C7E]"><Check />{pending === "done" ? "처리 중" : "기록 완료"}</Button>}
          </div>
          <p className="mt-3 rounded-2xl bg-[#FBF9FC] px-4 py-3 text-xs leading-5 text-[#8A8FA8]">오늘 먹고 나서 어지러웠는지는 내일 이 화면에서 물어봅니다.</p>
        </> : <div className="mt-5 rounded-2xl bg-[#FBF9FC] p-4">
          <p className="text-sm font-bold text-[#2F3660]">이날 먹고 나서 어지러웠나요?</p>
          <DizzyButtons label="이날 먹고 나서 어지러웠는지" dizzy={dizzy} disabled={pending !== null} answer={(value) => void run("dizzy", () => setDizzy(day, value))} />
          <p className="mt-2 text-xs leading-5 text-[#8A8FA8]">같은 버튼을 다시 누르면 답이 지워집니다.</p>
        </div>}
      </div>

      <div className="grid h-fit gap-6">
        <div className="rounded-[1.35rem] border bg-white p-5 sm:p-6">
          <h3 className="font-bold text-[#2F3660]">어지러운 날과 비교</h3>
          <p className="mt-1 text-sm text-[#8A8FA8]">{answeredDays ? "먹은 날과 안 먹은 날 가운데 어지러웠던 날이 며칠인지 나란히 봅니다. 차이가 큰 순서입니다." : "어지러웠는지 답한 날이 쌓이면 영양제별로 비교해 보여 드립니다."}</p>
          {compared.length > 0 && <ul className="mt-4 grid gap-4">{compared.map((item) => <li key={item.supplement_id}>
            <p className="break-words text-sm font-semibold text-[#2F3660]">{byId.get(item.supplement_id)?.name}{byId.get(item.supplement_id)?.archived_on !== null && <span className="ml-2 text-xs font-medium text-[#8A8FA8]">목록에서 뺌</span>}</p>
            <div className="mt-1.5 grid gap-1"><RateRow label="먹은 날" days={item.taken_days} dizzy={item.taken_dizzy_days} color="#E85D8E" /><RateRow label="안 먹은 날" days={item.skipped_days} dizzy={item.skipped_dizzy_days} color="#A99BE0" /></div>
          </li>)}</ul>}
          <p className="mt-4 border-t border-[#EFE9F4] pt-3 text-xs leading-5 text-[#8A8FA8]">답한 날만 세고, 체크하지 않은 날은 안 먹은 날로 봅니다. 며칠 치로는 우연일 수 있으니 2주 이상 모으고, 의심되는 것을 하나씩 빼 보면 더 분명해집니다. 참고용 기록이며, 증상이 계속되거나 심하면 의사나 약사와 상의하세요.</p>
        </div>

        <div className="rounded-[1.35rem] border bg-white p-5 sm:p-6">
          <h3 className="font-bold text-[#2F3660]">최근 기록</h3>
          {state.days.length ? <ul className="mt-3 divide-y divide-[#F3EFF7]">{state.days.slice(0, RECENT_DAYS).map((item) => <li key={item.record_date}>
            <button type="button" onClick={() => setDay(item.record_date)} aria-current={item.record_date === day ? "date" : undefined} className={`flex w-full items-start gap-3 rounded-lg px-1 py-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F4A3C0] ${item.record_date === day ? "bg-[#FFF2F7]" : "hover:bg-[#FBF9FC]"}`}>
              <span className="w-20 shrink-0 text-sm font-semibold text-[#2F3660]">{formatDate(noon(item.record_date), { month: "numeric", day: "numeric", weekday: "short" })}</span>
              <span className="min-w-0 flex-1 break-words text-sm text-[#5A6185]">{item.taken_ids.length ? item.taken_ids.map((id) => byId.get(id)?.name).filter(Boolean).join(", ") : "먹은 것 없음"}</span>
              <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold ${item.dizzy === true ? "bg-[#FDE7EF] text-[#C2497A]" : item.dizzy === false ? "bg-[#E3F4EA] text-[#2F7A4F]" : "bg-[#F3EFF7] text-[#8A8FA8]"}`}>{item.dizzy === true ? "어지러움" : item.dizzy === false ? "괜찮음" : "답 없음"}</span>
            </button>
          </li>)}</ul> : <p className="mt-3 rounded-xl border border-dashed px-4 py-6 text-center text-sm text-[#8A8FA8]">아직 기록이 없습니다.</p>}
        </div>
      </div>
    </div>
  </section>
}
