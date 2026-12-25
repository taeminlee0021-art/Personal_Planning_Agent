"use client"

import { FormEvent, useState } from "react"
import { CheckCircle2, ChevronLeft, ChevronRight, Pencil, PiggyBank, Play, Plus, Save, Trash2, X } from "lucide-react"
import type { SavingPlanState } from "@/lib/types"
import { PAY_DAY, cycleEnd, cycleStart, dayLabel, formatDigits, won } from "@/components/planner/ledger-utils"
import { LoadingCards } from "@/components/planner/shared"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"

const MAX_ITEMS = 30
const MAX_AMOUNT = 1_000_000_000_000
type Row = { key: number; name: string; digits: string }

const cycleLabel = (start: string) => `${dayLabel(start, { month: "long", day: "numeric" })} ~ ${dayLabel(cycleEnd(start), { month: "long", day: "numeric" })}`
// Whole pay cycles between two paydays; negative when "start" is earlier.
function cycleOffset(start: string, current: string) {
  const index = (day: string) => Number(day.slice(0, 4)) * 12 + Number(day.slice(5, 7))
  return index(start) - index(current)
}

export function SavingPlan({ plan, loading, today, savePlan, startCycle, setCheck, removeCycle }: {
  plan: SavingPlanState | null
  loading: boolean
  today: string
  savePlan: (items: { name: string; amount: number }[]) => Promise<boolean>
  startCycle: (cycleStart: string) => Promise<boolean>
  setCheck: (id: number, completed: boolean) => Promise<boolean>
  removeCycle: (cycleStart: string) => Promise<boolean>
}) {
  const [rows, setRows] = useState<Row[] | null>(null)
  const [nextKey, setNextKey] = useState(1)
  const [busy, setBusy] = useState(false)
  const [offset, setOffset] = useState(0)

  if (plan === null) return loading ? <LoadingCards /> : <p className="rounded-2xl border border-dashed px-4 py-10 text-center text-sm text-[#8A8FA8]">저축 계획을 불러오지 못했습니다. 잠시 후 다시 열어 주세요.</p>

  const current = cycleStart(today, 0)
  const start = cycleStart(today, offset)
  const cycle = plan.cycles.find((item) => item.cycle_start === start)
  const planTotal = plan.items.reduce((sum, item) => sum + item.amount, 0)

  // Rows left completely empty are ignored; a row with only a name or only an amount blocks saving.
  const filled = (rows ?? []).filter((row) => row.name.trim() !== "" || row.digits !== "")
  const names = filled.map((row) => row.name.trim().toLowerCase())
  const duplicate = new Set(names).size !== names.length
  const incomplete = filled.some((row) => row.name.trim() === "" || row.digits === "" || Number(row.digits) > MAX_AMOUNT)
  const editTotal = filled.reduce((sum, row) => sum + Number(row.digits || 0), 0)

  function beginEdit() {
    const initial = plan!.items.map((item, index) => ({ key: index + 1, name: item.name, digits: String(item.amount) }))
    setRows(initial.length ? initial : [{ key: 1, name: "", digits: "" }])
    setNextKey(initial.length + 2)
  }
  function addRow() { setRows((value) => [...(value ?? []), { key: nextKey, name: "", digits: "" }]); setNextKey(nextKey + 1) }
  const changeRow = (key: number, patch: Partial<Row>) => setRows((value) => (value ?? []).map((row) => row.key === key ? { ...row, ...patch } : row))

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy || duplicate || incomplete) return
    setBusy(true)
    try { if (await savePlan(filled.map((row) => ({ name: row.name.trim(), amount: Number(row.digits) })))) setRows(null) } finally { setBusy(false) }
  }
  async function run(action: () => Promise<boolean>) {
    if (busy) return
    setBusy(true)
    try { await action() } finally { setBusy(false) }
  }

  const doneChecks = cycle?.checks.filter((item) => item.completed) ?? []
  const cycleTotal = cycle?.checks.reduce((sum, item) => sum + item.amount, 0) ?? 0
  const doneTotal = doneChecks.reduce((sum, item) => sum + item.amount, 0)
  const percent = cycleTotal ? Math.round(doneTotal / cycleTotal * 100) : 0
  const allDone = cycle !== undefined && doneChecks.length === cycle.checks.length

  return <div className="grid gap-6 xl:grid-cols-2">
    <section aria-labelledby="saving-plan-heading" className="h-fit rounded-[1.35rem] border border-[#F0D3E0] bg-white p-5 shadow-[0_8px_24px_rgba(34,64,53,0.08)] sm:p-6">
      <div className="flex items-center justify-between gap-3">
        <h3 id="saving-plan-heading" className="flex min-w-0 items-center gap-2 whitespace-nowrap font-bold text-[#2F3660]"><PiggyBank className="size-5 shrink-0 text-[#2F7A4F]" />매달 저축 계획</h3>
        {rows === null && plan.items.length > 0 && <Button type="button" variant="outline" size="sm" onClick={beginEdit} className="h-9 shrink-0 rounded-full"><Pencil />계획 수정</Button>}
      </div>
      <p className="mt-1 text-sm text-[#8A8FA8]">한 번 정해 두면 월급 주기마다 체크리스트로 꺼내 씁니다.</p>

      {rows === null ? plan.items.length === 0
        ? <div className="mt-5 rounded-2xl border border-dashed px-4 py-8 text-center"><p className="text-sm text-[#5A6185]">아직 저축 계획이 없습니다.</p><p className="mt-1 text-xs text-[#8A8FA8]">월급날마다 옮길 곳과 금액을 적어 보세요. 예: 주택청약 20,000원</p><Button type="button" onClick={beginEdit} className="mt-4 h-11 bg-[#2B3561] hover:bg-[#3A4578]"><Plus />계획 만들기</Button></div>
        : <>
          <div className="mt-5 flex items-center justify-between gap-3 rounded-2xl bg-[#DDF3E4] px-4 py-3"><p className="text-xs font-semibold text-[#2F7A4F]">계획 합계 · {plan.items.length}개</p><p className="whitespace-nowrap text-lg font-bold tabular-nums text-[#2B3561]">{won(planTotal)}</p></div>
          <ul className="mt-3 divide-y divide-[#F3EFF7]">{plan.items.map((item) => <li key={item.id} className="flex items-center justify-between gap-3 py-3"><span className="min-w-0 break-words font-medium text-[#2F3660]">{item.name}</span><span className="shrink-0 font-bold tabular-nums text-[#2F3660]">{won(item.amount)}</span></li>)}</ul>
        </>
        : <form onSubmit={submit} className="mt-5">
          <ul className="grid gap-2">{rows.map((row, index) => <li key={row.key} className="flex items-center gap-2">
            <Input aria-label={`${index + 1}번째 항목 이름`} maxLength={60} autoComplete="off" value={row.name} onChange={(event) => changeRow(row.key, { name: event.target.value })} placeholder="예: 주택청약" className="h-11 min-w-0 flex-1 text-base" />
            <span className="relative w-32 shrink-0 sm:w-36"><Input aria-label={`${index + 1}번째 항목 금액`} inputMode="numeric" autoComplete="off" value={formatDigits(row.digits)} onChange={(event) => changeRow(row.key, { digits: event.target.value.replace(/\D/g, "").replace(/^0+/, "").slice(0, 13) })} placeholder="0" className="h-11 pr-8 text-right text-base tabular-nums" /><span className="pointer-events-none absolute inset-y-0 right-3 grid place-items-center text-sm text-[#8A8FA8]">원</span></span>
            <Button type="button" size="icon" variant="ghost" aria-label={`${index + 1}번째 항목 삭제`} onClick={() => setRows(rows.filter((item) => item.key !== row.key))} className="size-9 shrink-0 text-[#C06A84]"><Trash2 className="size-4" /></Button>
          </li>)}</ul>
          <Button type="button" variant="outline" disabled={rows.length >= MAX_ITEMS} onClick={addRow} className="mt-3 h-10 w-full border-dashed text-[#5A6185]"><Plus />항목 추가</Button>
          {duplicate && <p role="alert" className="mt-2 text-xs text-[#C0456B]">같은 이름의 항목이 있습니다. 이름을 다르게 적어 주세요.</p>}
          {!duplicate && incomplete && <p role="alert" className="mt-2 text-xs text-[#C0456B]">이름과 금액을 모두 적어 주세요. 금액은 1조 원 이하입니다.</p>}
          <p className="mt-3 text-sm text-[#5A6185]">합계 <strong className="tabular-nums text-[#2B3561]">{won(editTotal)}</strong></p>
          <p className="mt-1 text-xs text-[#8A8FA8]">계획을 고쳐도 이미 시작한 주기의 체크리스트는 바뀌지 않습니다.</p>
          <div className="mt-4 flex gap-2"><Button type="button" variant="outline" onClick={() => setRows(null)} className="h-11"><X />취소</Button><Button type="submit" disabled={busy || duplicate || incomplete} className="h-11 flex-1 bg-[#2B3561] hover:bg-[#3A4578]"><Save />{busy ? "저장 중" : "계획 저장"}</Button></div>
        </form>}
    </section>

    <div className="grid h-fit min-w-0 gap-4">
      <section aria-label="월급 주기별 저축 체크" className="rounded-[1.35rem] border bg-white p-4 sm:p-5">
        <div className="flex items-center justify-between gap-3">
          <Button type="button" variant="outline" size="icon" aria-label="이전 월급 주기" onClick={() => setOffset(offset - 1)} className="size-9 shrink-0"><ChevronLeft /></Button>
          <div className="min-w-0 text-center"><p className="font-display text-lg text-[#2B3561]">{cycleLabel(start)}</p><p className="text-xs text-[#8A8FA8]">{offset === 0 ? "이번 월급 주기" : "지난 월급 주기"} · 매월 {PAY_DAY}일 시작</p></div>
          <Button type="button" variant="outline" size="icon" aria-label="다음 월급 주기" disabled={offset >= 0} onClick={() => setOffset(offset + 1)} className="size-9 shrink-0"><ChevronRight /></Button>
        </div>

        {cycle === undefined ? <div className="mt-4 rounded-2xl bg-[#F1F6FF] px-4 py-6 text-center">
          <p className="text-sm font-semibold text-[#2F3660]">이 주기는 아직 시작하지 않았습니다.</p>
          <p className="mt-1 text-xs text-[#8A8FA8]">{plan.items.length ? `지금 계획 ${plan.items.length}개(${won(planTotal)})를 복사해 체크리스트를 만듭니다.` : "왼쪽에서 저축 계획을 먼저 만들어 주세요."}</p>
          <Button type="button" disabled={busy || plan.items.length === 0 || rows !== null} onClick={() => void run(() => startCycle(start))} className="mt-4 h-11 rounded-full bg-[#3F8FE0] px-6 text-white hover:bg-[#2F7FD0]"><Play />이 주기 수행 시작</Button>
          {rows !== null && <p className="mt-2 text-xs text-[#8A8FA8]">계획 수정을 끝낸 뒤 시작할 수 있습니다.</p>}
        </div> : <>
          <div className="mt-4 flex items-center justify-between gap-3 text-sm"><span className="font-semibold text-[#2F3660]">진행률 {percent}%</span><span className="tabular-nums text-[#5A6185]">{won(doneTotal)} / {won(cycleTotal)}</span></div>
          <div role="progressbar" aria-label="저축 계획 진행률" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent} className="mt-1.5 h-2.5 overflow-hidden rounded-full bg-[#EFE9F4]"><div className="h-full rounded-full bg-gradient-to-r from-[#8AB4FF] to-[#7CC79A] transition-[width] duration-500 motion-reduce:transition-none" style={{ width: `${percent}%` }} /></div>
          {allDone && <p className="mt-3 flex items-center gap-2 rounded-2xl border border-[#BFE5CC] bg-[#EAF7EF] px-4 py-3 text-sm font-semibold text-[#2F7A4F]"><CheckCircle2 className="size-5 shrink-0" />이 주기 계획을 모두 수행했습니다.</p>}
          <p className="mt-3 rounded-xl bg-[#F1F8F3] px-3 py-2 text-xs leading-5 text-[#2F7A4F]">체크하면 가계부에 저축으로 자동 기록되고, 체크를 풀면 그 기록도 지워집니다.</p>
          <ul className="mt-2 divide-y divide-[#F3EFF7]">{cycle.checks.map((item) => <li key={item.id} className="flex items-center gap-3 py-3">
            <Checkbox id={`saving-check-${item.id}`} checked={item.completed} disabled={busy} onCheckedChange={() => void run(() => setCheck(item.id, !item.completed))} className="size-6 shrink-0 rounded-[6px] border-[#8A8FA8] data-[state=checked]:border-[#2F7A4F] data-[state=checked]:bg-[#2F7A4F] data-[state=checked]:text-white" />
            <div className="min-w-0 flex-1"><label htmlFor={`saving-check-${item.id}`} className={`block break-words font-medium ${item.completed ? "text-[#8A8FA8] line-through" : "text-[#2F3660]"}`}>{item.name}</label>{item.completed_on && <p className="text-xs text-[#8A8FA8]">{dayLabel(item.completed_on, { month: "numeric", day: "numeric" })} 완료{item.ledger_entry_id !== null && " · 가계부에 기록됨"}</p>}</div>
            <span className={`shrink-0 font-bold tabular-nums ${item.completed ? "text-[#2F7A4F]" : "text-[#2F3660]"}`}>{won(item.amount)}</span>
          </li>)}</ul>
          <div className="mt-2 flex items-center justify-between gap-3 border-t border-[#EFE9F4] pt-3">
            <p className="text-xs leading-5 text-[#8A8FA8]">{doneChecks.length} / {cycle.checks.length} 완료 · 시작할 때의 계획 그대로 보존됩니다.</p>
            <AlertDialog><AlertDialogTrigger asChild><Button type="button" size="sm" variant="ghost" className="shrink-0 text-[#C06A84]"><Trash2 className="size-4" />기록 삭제</Button></AlertDialogTrigger><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>이 주기의 수행 기록을 삭제할까요?</AlertDialogTitle><AlertDialogDescription>{cycleLabel(start)} 체크리스트와 완료 표시 {doneChecks.length}개, 체크하면서 가계부에 자동으로 적힌 저축 기록이 함께 삭제되며 되돌릴 수 없습니다. 삭제한 뒤에는 지금 계획으로 다시 시작할 수 있습니다.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel>취소</AlertDialogCancel><AlertDialogAction variant="destructive" onClick={() => void run(() => removeCycle(start))}>삭제</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>
          </div>
        </>}
      </section>

      {plan.cycles.length > 0 && <section aria-label="수행 기록" className="rounded-[1.35rem] border bg-white p-4 sm:p-5">
        <h3 className="font-bold text-[#2F3660]">수행 기록</h3>
        <ul className="mt-2 divide-y divide-[#F3EFF7]">{plan.cycles.map((item) => {
          const done = item.checks.filter((check) => check.completed)
          const total = item.checks.reduce((sum, check) => sum + check.amount, 0)
          const selected = item.cycle_start === start
          return <li key={item.cycle_start}><button type="button" aria-current={selected ? "true" : undefined} onClick={() => setOffset(Math.min(0, cycleOffset(item.cycle_start, current)))} className={`flex w-full items-center justify-between gap-3 rounded-lg px-2 py-2.5 text-left text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F4A3C0] ${selected ? "bg-[#FFF2F7]" : "hover:bg-[#FBF9FC]"}`}>
            <span className="min-w-0"><span className="block font-semibold text-[#2F3660]">{cycleLabel(item.cycle_start)}</span><span className="block text-xs tabular-nums text-[#8A8FA8]">{won(done.reduce((sum, check) => sum + check.amount, 0))} / {won(total)}</span></span>
            <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-semibold ${done.length === item.checks.length ? "bg-[#DDF3E4] text-[#2F7A4F]" : "bg-[#F3EFF7] text-[#5A6185]"}`}>{done.length}/{item.checks.length} 완료</span>
          </button></li>
        })}</ul>
      </section>}
    </div>
  </div>
}
