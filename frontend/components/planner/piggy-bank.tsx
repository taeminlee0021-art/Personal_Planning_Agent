"use client"

import { CSSProperties, FormEvent, useEffect, useId, useRef, useState } from "react"
import { PartyPopper, Pencil, Save, X } from "lucide-react"
import { dayLabel, formatDigits, won } from "@/components/planner/ledger-utils"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

const MAX_GOAL = 1_000_000_000_000
// Vertical extent of the pig's body in the drawing; the fill rises between them.
const BODY_TOP = 50
const BODY_BOTTOM = 174
const WAVE = `M-60 0 ${"q15 -7 30 0 t30 0 ".repeat(6)}V230 H-60 Z`
const CONFETTI_COLORS = ["#F48FB1", "#FFD66B", "#8AB4FF", "#7CC79A", "#B9A7F0"]
const CONFETTI = Array.from({ length: 22 }, (_, index) => {
  const angle = (index / 22) * Math.PI * 2
  const reach = 70 + (index % 4) * 22
  return {
    color: CONFETTI_COLORS[index % CONFETTI_COLORS.length],
    dx: Math.round(Math.cos(angle) * reach),
    dy: Math.round(Math.sin(angle) * reach * 0.8 - 30),
    turn: (index % 2 ? 1 : -1) * (240 + index * 20),
    delay: (index % 5) * 0.04,
  }
})

// One per saved "resisted" entry: drives the coin drop, and the confetti when it reaches the goal.
export interface PiggyBurst { key: number; amount: number; reached: boolean }

// Counts towards the new total so the number rolls like coins being added; it starts from zero on open.
function useCountUp(value: number) {
  const [shown, setShown] = useState(0)
  const current = useRef(0)
  useEffect(() => {
    const from = current.current
    if (from === value) return
    const instant = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    const began = performance.now()
    let frame = requestAnimationFrame(function tick(now: number) {
      const progress = instant ? 1 : Math.min(1, (now - began) / 1100)
      current.current = Math.round(from + (value - from) * (1 - Math.pow(1 - progress, 3)))
      setShown(current.current)
      if (progress < 1) frame = requestAnimationFrame(tick)
    })
    return () => cancelAnimationFrame(frame)
  }, [value])
  return shown
}

export function PiggyBank({ target, periodStart, periodEnd, saved, count, burst, saveGoal }: {
  target: number | null
  periodStart: string
  periodEnd: string
  saved: number
  count: number
  burst: PiggyBurst | null
  saveGoal: (amount: number) => Promise<void>
}) {
  const clipId = useId()
  const card = useRef<HTMLElement>(null)
  const shown = useCountUp(saved)
  const [editing, setEditing] = useState(false)
  const [digits, setDigits] = useState("")
  const [saving, setSaving] = useState(false)

  // The form sits below the piggy bank on phones, so bring the coin drop into view.
  useEffect(() => {
    if (burst) card.current?.scrollIntoView({ behavior: "smooth", block: "center" })
  }, [burst])

  const reached = target !== null && saved >= target
  const percent = target ? Math.floor(saved / target * 100) : 0
  const ratio = target ? Math.min(1, shown / target) : 0
  // A first coin still shows as a sliver; a full pig is covered past its top edge.
  const level = shown <= 0 ? -0.1 : ratio >= 1 ? 1.1 : Math.max(0.07, ratio)
  const surface = BODY_BOTTOM - (BODY_BOTTOM - BODY_TOP) * level
  const coins = burst ? (burst.amount >= 50_000 ? 3 : burst.amount >= 10_000 ? 2 : 1) : 0
  const amount = Number(digits || 0)
  const canSave = amount > 0 && amount <= MAX_GOAL && amount !== target
  const range = { year: "numeric", month: "long", day: "numeric" } as const

  function startEdit() { setDigits(target ? String(target) : ""); setEditing(true) }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!canSave) return
    setSaving(true)
    try { await saveGoal(amount); setEditing(false) } catch { /* the toast already explained it */ } finally { setSaving(false) }
  }

  const goalForm = <form onSubmit={submit} className="mt-3 flex flex-wrap gap-2">
    <span className="relative min-w-0 flex-1 basis-40"><Input autoFocus={editing} aria-label="1년 목표 금액" inputMode="numeric" autoComplete="off" value={formatDigits(digits)} onChange={(event) => setDigits(event.target.value.replace(/\D/g, "").replace(/^0+/, "").slice(0, 13))} placeholder="예: 3,000,000" className="h-11 bg-white pr-9 text-right text-base tabular-nums" /><span className="pointer-events-none absolute inset-y-0 right-3 grid place-items-center text-sm text-[#8A8FA8]">원</span></span>
    <Button type="submit" disabled={saving || !canSave} className="h-11 shrink-0 bg-[#E85D8E] text-white hover:bg-[#D94C7E]"><Save />{saving ? "저장 중" : "목표 저장"}</Button>
    {editing && <Button type="button" variant="outline" aria-label="목표 수정 취소" onClick={() => setEditing(false)} className="h-11 shrink-0"><X /></Button>}
    {amount > MAX_GOAL && <p role="alert" className="basis-full text-xs text-[#C0456B]">목표는 1조 원 이하로 입력해 주세요.</p>}
  </form>

  return <section ref={card} aria-labelledby="piggy-heading" className="piggy-anim mb-6 scroll-mt-4 rounded-[1.35rem] border border-[#F6D9A8] bg-gradient-to-br from-[#FFF8E6] via-[#FFF3F7] to-[#F6F1FF] p-4 sm:p-5">
    <div className="flex flex-col items-center gap-3 sm:flex-row sm:items-center sm:gap-6">
      <div className="relative w-36 shrink-0 sm:w-40">
        <svg viewBox="0 0 240 200" role="img" aria-label={target ? `저금통이 ${Math.min(percent, 100)}% 찼습니다` : "저금통"} className="h-auto w-full overflow-visible">
          <defs><clipPath id={clipId}><ellipse cx="116" cy="112" rx="84" ry="62" /></clipPath></defs>
          {/* Two identical keyframes alternate so each new coin restarts the bump without remounting the fill. */}
          <g style={{ transformBox: "fill-box", transformOrigin: "50% 100%", animation: burst ? `${burst.key % 2 ? "piggy-bump-a" : "piggy-bump-b"} 1.2s ease-out` : undefined }}>
            <path d="M34 106c-15-3-20-18-9-23 9-4 14 8 5 11" fill="none" stroke="#F48FB1" strokeWidth="5" strokeLinecap="round" />
            {[56, 86, 128, 158].map((x) => <rect key={x} x={x} y="158" width="22" height="30" rx="9" fill="#F7A9C4" />)}
            <path d="M148 60l14-32 22 36z" fill="#F7A9C4" stroke="#F48FB1" strokeWidth="4" strokeLinejoin="round" />
            <ellipse cx="116" cy="112" rx="84" ry="62" fill="#FFEAF1" />
            <g clipPath={`url(#${clipId})`}>
              <g style={{ transform: `translateY(${surface}px)`, transition: "transform 1.1s cubic-bezier(.22,1,.36,1) .3s" }}>
                <path className="piggy-wave" d={WAVE} fill={reached ? "#FFC94D" : "#FFD98A"} />
              </g>
            </g>
            <ellipse cx="116" cy="112" rx="84" ry="62" fill="none" stroke="#F48FB1" strokeWidth="4" />
            <rect x="90" y="57" width="42" height="7" rx="3.5" fill="#C0456B" />
            <circle cx="166" cy="98" r="5" fill="#2B3561" /><circle cx="167.5" cy="96.5" r="1.6" fill="#fff" />
            <circle cx="158" cy="120" r="9" fill="#F9A8C4" opacity=".65" />
            <rect x="184" y="98" width="36" height="30" rx="14" fill="#F7A9C4" stroke="#F48FB1" strokeWidth="4" />
            <circle cx="196" cy="113" r="3" fill="#C0456B" /><circle cx="208" cy="113" r="3" fill="#C0456B" />
          </g>
          {burst && Array.from({ length: coins }, (_, index) => <g key={`${burst.key}-${index}`} className="piggy-coin" style={{ animationDelay: `${index * 0.17}s` }}>
            <circle cx="111" cy="40" r="12" fill="#FFD66B" stroke="#E0A526" strokeWidth="3" />
            <text x="111" y="45" textAnchor="middle" fontSize="13" fontWeight="700" fill="#A36A00">₩</text>
          </g>)}
        </svg>
        {burst && <span key={`plus-${burst.key}`} aria-hidden className="piggy-plus pointer-events-none absolute -top-1 left-1/2 whitespace-nowrap rounded-full bg-[#2B3561] px-2.5 py-1 text-xs font-bold text-white shadow">+{won(burst.amount)}</span>}
        {burst?.reached && <span key={`confetti-${burst.key}`} aria-hidden className="pointer-events-none absolute left-1/2 top-1/2">
          {CONFETTI.map((piece, index) => <i key={index} className="piggy-confetti absolute block h-2.5 w-1.5 rounded-[2px]" style={{ background: piece.color, animationDelay: `${0.55 + piece.delay}s`, "--dx": `${piece.dx}px`, "--dy": `${piece.dy}px`, "--turn": `${piece.turn}deg` } as CSSProperties} />)}
        </span>}
      </div>

      <div className="min-w-0 flex-1 text-center sm:text-left">
        <div className="flex items-center justify-center gap-2 sm:justify-start">
          <h3 id="piggy-heading" className="font-display text-lg text-[#2B3561]">절제 저금통</h3>
          {reached && <span className="inline-flex items-center gap-1 rounded-full bg-[#FFD66B] px-2 py-0.5 text-xs font-bold text-[#7A5200]"><PartyPopper className="size-3.5" />목표 달성</span>}
          {target !== null && !editing && <Button type="button" size="icon" variant="ghost" aria-label="1년 목표 수정" onClick={startEdit} className="size-7 text-[#8A8FA8]"><Pencil className="size-3.5" /></Button>}
        </div>
        <p className="text-xs text-[#8A8FA8]">{dayLabel(periodStart, range)} ~ {dayLabel(periodEnd, range)} · 사고 싶었지만 참은 돈</p>

        {target === null ? <>
          <p className="mt-3 text-sm text-[#5A6185]">{saved > 0 ? <>지금까지 <strong className="text-[#2B3561]">{won(shown)}</strong>을 참았어요. </> : null}1년 동안 참아서 모을 목표 금액을 정해 보세요.</p>
          {goalForm}
        </> : <>
          <p className="mt-2 whitespace-nowrap font-bold tabular-nums text-[#2B3561]"><span className="text-2xl sm:text-3xl">{formatDigits(String(shown)) || "0"}</span><span className="text-base text-[#8A8FA8] sm:text-lg"> / {won(target)}</span></p>
          <div role="progressbar" aria-label="1년 목표 달성률" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.min(percent, 100)} className="mt-2 h-3 overflow-hidden rounded-full bg-white/80 shadow-inner"><div className="h-full rounded-full bg-gradient-to-r from-[#FFD66B] to-[#F48FB1]" style={{ width: `${ratio * 100}%`, transition: "width 1.1s cubic-bezier(.22,1,.36,1) .3s" }} /></div>
          <p className="mt-2 text-sm text-[#5A6185]"><strong className="text-[#2B3561]">{percent}%</strong> · 참은 소비 {count}번 · {reached ? (saved > target ? `목표보다 ${won(saved - target)} 더 모았어요` : "목표를 꼭 채웠어요") : `목표까지 ${won(target - saved)}`}</p>
          {editing && goalForm}
        </>}
      </div>
    </div>
  </section>
}
