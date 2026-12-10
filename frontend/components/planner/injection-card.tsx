"use client"

import { FormEvent, useState } from "react"
import { CalendarPlus, ChevronsRight, Syringe, Trash2, Undo2 } from "lucide-react"
import type { InjectionState } from "@/lib/types"
import { dateKey, formatDate } from "@/components/planner/helpers"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

const HISTORY = 8
const label = (day: string, options: Intl.DateTimeFormatOptions) => formatDate(`${day}T12:00:00+09:00`, options)
const daysBetween = (from: string, to: string) => Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86_400_000)

// Mounjaro schedule: the backend plans the next day two weeks after the latest injection
// and lets it be pushed back a week at a time, which shifts every later day with it.
export function InjectionCard({ state, record, shift, remove }: {
  state: InjectionState
  record: (day: string) => Promise<void>
  shift: (weeks: 1 | -1) => Promise<void>
  remove: (id: number) => Promise<void>
}) {
  const today = dateKey(new Date())
  const [day, setDay] = useState(today)
  const [busy, setBusy] = useState(false)
  const next = state.next_due_date
  const remaining = next ? daysBetween(today, next) : null
  const longestGap = Math.max(0, ...state.records.map((item) => item.gap_days ?? 0))
  const sinceLast = state.records.length ? daysBetween(state.records[0].injected_on, today) : null

  async function run(action: () => Promise<void>) {
    setBusy(true)
    try { await action() } finally { setBusy(false) }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (day) void run(() => record(day))
  }

  return <section aria-labelledby="injection-heading" className="rounded-[1.3rem] border border-[#D7C8F0] bg-[#F7F4FD] p-5 sm:p-6">
    <div className="flex items-center gap-2 text-[#5B4EA8]"><Syringe className="size-5" /><h3 id="injection-heading" className="font-bold text-[#2F3660]">마운자로 일정</h3></div>
    <p className="mt-1 text-sm text-[#8A8FA8]">맞은 날로부터 {state.interval_days / 7}주 뒤가 다음 예정일입니다. 예정일은 1주일씩 미룰 수 있고, 이후 예정일도 함께 밀립니다.</p>

    <div className="mt-4 grid gap-5 lg:grid-cols-2">
      <div className="min-w-0">
        {next ? <div className="rounded-2xl bg-white p-4">
          <p className="text-xs font-semibold text-[#8A8FA8]">다음 예정일</p>
          <div className="mt-1 flex flex-wrap items-end gap-2">
            <p className="font-display text-3xl leading-none text-[#2B3561]">{label(next, { month: "long", day: "numeric", weekday: "short" })}</p>
            <Badge className={`mb-0.5 hover:bg-inherit ${remaining !== null && remaining <= 0 ? "bg-[#FFD0E1] text-[#C0456B]" : "bg-[#E8E3FB] text-[#5B4EA8]"}`}>{remaining === 0 ? "오늘" : remaining !== null && remaining < 0 ? `${-remaining}일 지남` : `D-${remaining}`}</Badge>
            {state.postponed_weeks > 0 && <Badge variant="outline" className="mb-0.5">{state.postponed_weeks}주 미룸</Badge>}
          </div>
          {state.upcoming_dates.length > 1 && <p className="mt-2 text-sm text-[#5A6185]">이후 예정: {state.upcoming_dates.slice(1).map((item) => label(item, { month: "numeric", day: "numeric" })).join(" → ")}</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button type="button" disabled={busy} onClick={() => void run(() => shift(1))} className="h-10 bg-[#7A6BC9] text-white hover:bg-[#6A5BB9]"><ChevronsRight />1주일 미루기</Button>
            {state.postponed_weeks > 0 && <Button type="button" variant="outline" disabled={busy} onClick={() => void run(() => shift(-1))} className="h-10"><Undo2 />미루기 취소</Button>}
          </div>
        </div> : <div className="rounded-2xl border border-dashed bg-white px-4 py-6 text-center text-sm text-[#8A8FA8]">맞은 날짜를 저장하면 다음 예정일이 계산됩니다.</div>}

        {/* Stacked on phones: beside the button the date field was too narrow to show the whole date. */}
        <form onSubmit={submit} className="mt-3 grid gap-2 sm:flex sm:flex-wrap sm:items-end">
          <label className="grid min-w-0 flex-1 gap-1.5 text-sm font-medium">맞은 날짜<Input required type="date" max={today} value={day} onChange={(event) => setDay(event.target.value)} className="h-10 bg-white" /></label>
          <Button type="submit" disabled={busy || !day} className="h-10 w-full bg-[#2B3561] hover:bg-[#3A4578] sm:w-auto"><CalendarPlus />{day === today ? "오늘 맞았어요" : "맞은 날짜 저장"}</Button>
        </form>
      </div>

      <div className="min-w-0">
        <div className="flex items-center justify-between gap-3"><h4 className="text-sm font-bold text-[#2F3660]">맞은 기록</h4><p className="text-xs text-[#8A8FA8]">{sinceLast !== null && `마지막 접종 후 ${sinceLast}일`}{longestGap > 0 && ` · 가장 긴 간격 ${longestGap}일`}</p></div>
        {state.records.length ? <ul className="mt-2 divide-y divide-[#EFE9F4] rounded-2xl bg-white">{state.records.slice(0, HISTORY).map((item) => <li key={item.id} className="flex items-center gap-3 px-4 py-2.5">
          <p className="min-w-0 flex-1 font-medium tabular-nums text-[#2F3660]">{label(item.injected_on, { year: "2-digit", month: "numeric", day: "numeric", weekday: "short" })}</p>
          {item.gap_days !== null && <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${item.gap_days > state.interval_days ? "bg-[#DDF3E4] text-[#2F7A4F]" : "bg-[#F3EFF7] text-[#5A6185]"}`}>{item.gap_days}일 만에</span>}
          <AlertDialog><AlertDialogTrigger asChild><Button type="button" size="icon" variant="ghost" aria-label={`${item.injected_on} 기록 삭제`} className="size-8 shrink-0 text-[#C06A84]"><Trash2 className="size-4" /></Button></AlertDialogTrigger><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>이 기록을 삭제할까요?</AlertDialogTitle><AlertDialogDescription>{label(item.injected_on, { month: "long", day: "numeric" })} 기록이 삭제되고 다음 예정일이 다시 계산됩니다.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel>취소</AlertDialogCancel><AlertDialogAction variant="destructive" onClick={() => void run(() => remove(item.id))}>삭제</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>
        </li>)}</ul> : <div className="mt-2 rounded-2xl border border-dashed bg-white px-4 py-6 text-center text-sm text-[#8A8FA8]">아직 기록이 없습니다.</div>}
      </div>
    </div>
  </section>
}
