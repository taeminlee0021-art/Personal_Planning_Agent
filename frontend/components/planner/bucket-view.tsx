"use client"

import { FormEvent, useState } from "react"
import { Check, Pencil, Plus, Save, Star, Trash2, X } from "lucide-react"
import type { BucketDraft, BucketItem } from "@/lib/types"
import { formatDate } from "@/components/planner/helpers"
import { LoadingCards } from "@/components/planner/shared"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

// The list was asked for one year; items of other years stay stored but are not shown here.
export const BUCKET_YEAR = 2027
const MAX_TITLE = 120

export function BucketView({ loading, items, addItem, saveItem, removeItem }: {
  loading: boolean
  items: BucketItem[]
  addItem: (title: string) => Promise<void>
  saveItem: (item: BucketItem, change: Partial<BucketDraft>) => Promise<void>
  removeItem: (id: number) => Promise<void>
}) {
  const [title, setTitle] = useState("")
  const [adding, setAdding] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [draft, setDraft] = useState("")
  const [busyId, setBusyId] = useState<number | null>(null)
  // The item ticked off most recently in this visit gets the stamp animation.
  const [stampedId, setStampedId] = useState<number | null>(null)

  const list = items.filter((item) => item.year === BUCKET_YEAR)
  const waiting = list.filter((item) => !item.completed)
  const achieved = list.filter((item) => item.completed).sort((a, b) => (b.completed_on ?? "").localeCompare(a.completed_on ?? "") || b.id - a.id)
  const percent = list.length ? Math.round(achieved.length / list.length * 100) : 0

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!title.trim()) return
    setAdding(true)
    try { await addItem(title.trim()); setTitle("") } catch { /* the toast already explained it */ } finally { setAdding(false) }
  }

  async function toggle(item: BucketItem) {
    setBusyId(item.id)
    try { await saveItem(item, { completed: !item.completed }); setStampedId(item.completed ? null : item.id) } catch { /* toast shown */ } finally { setBusyId(null) }
  }

  async function rename(item: BucketItem) {
    if (!draft.trim()) return
    setBusyId(item.id)
    try { await saveItem(item, { title: draft.trim() }); setEditingId(null) } catch { /* toast shown */ } finally { setBusyId(null) }
  }

  function row(item: BucketItem, order: number | null) {
    const editing = editingId === item.id
    return <li key={item.id} className="flex items-center gap-3 px-4 py-3 sm:px-5">
      <button type="button" role="checkbox" aria-checked={item.completed} aria-label={`${item.title} ${item.completed ? "달성 취소" : "달성"}`} disabled={busyId === item.id} onClick={() => void toggle(item)} className={`grid size-7 shrink-0 place-items-center rounded-lg border-2 transition ${item.completed ? "border-[#2B3561] bg-[#2B3561] text-white" : "border-[#B9BCD0] bg-white hover:border-[#E85D8E]"}`}>{item.completed && <Check className="size-4" />}</button>
      {editing
        ? <form onSubmit={(event) => { event.preventDefault(); void rename(item) }} className="flex min-w-0 flex-1 gap-2"><Input autoFocus aria-label="버킷리스트 내용 수정" maxLength={MAX_TITLE} value={draft} onChange={(event) => setDraft(event.target.value)} className="h-10 min-w-0 flex-1 text-base" /><Button type="submit" size="icon" aria-label="수정 저장" disabled={busyId === item.id || !draft.trim()} className="size-10 shrink-0 bg-[#2B3561] hover:bg-[#3A4578]"><Save className="size-4" /></Button><Button type="button" size="icon" variant="outline" aria-label="수정 취소" onClick={() => setEditingId(null)} className="size-10 shrink-0"><X className="size-4" /></Button></form>
        : <>
          <div className="min-w-0 flex-1">
            <p className="break-words font-medium text-[#2F3660]">{order !== null && <span className="mr-2 font-display text-[#E85D8E]">{order}</span>}{item.title}</p>
            {item.completed_on && <span className={`mt-1 inline-flex items-center gap-1 rounded-full bg-[#FFF1CC] px-2 py-0.5 text-[0.7rem] font-semibold text-[#8A6A12] ${stampedId === item.id ? "bucket-stamp" : ""}`}><Star className="size-3 fill-current" />{formatDate(`${item.completed_on}T12:00:00+09:00`, { month: "long", day: "numeric" })} 달성</span>}
          </div>
          <div className="flex shrink-0 gap-0.5">
            <Button type="button" size="icon" variant="ghost" aria-label={`${item.title} 수정`} onClick={() => { setDraft(item.title); setEditingId(item.id) }} className="size-8 text-[#5A6185]"><Pencil className="size-4" /></Button>
            <AlertDialog><AlertDialogTrigger asChild><Button type="button" size="icon" variant="ghost" aria-label={`${item.title} 삭제`} className="size-8 text-[#C06A84]"><Trash2 className="size-4" /></Button></AlertDialogTrigger><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>이 항목을 삭제할까요?</AlertDialogTitle><AlertDialogDescription>‘{item.title}’ 항목이 버킷리스트에서 삭제되며 되돌릴 수 없습니다.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel>취소</AlertDialogCancel><AlertDialogAction variant="destructive" onClick={() => void removeItem(item.id)}>삭제</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>
          </div>
        </>}
    </li>
  }

  return <section aria-labelledby="bucket-heading">
    <div className="mb-6"><p className="mb-1 text-sm font-semibold text-[#E85D8E]">BUCKET LIST {BUCKET_YEAR}</p><h2 id="bucket-heading" className="font-display text-xl text-[#2B3561] md:text-2xl">{BUCKET_YEAR}년에 꼭 해보고 싶은 것</h2><p className="mt-2 text-sm text-[#8A8FA8]">크고 작은 것 가리지 말고 적어 두고, 이룰 때마다 하나씩 체크해요.</p></div>

    <div className="grid gap-6 lg:grid-cols-[minmax(280px,0.75fr)_minmax(0,1.25fr)]">
      <div className="grid h-fit gap-4">
        <section aria-label="달성 현황" className="rounded-[1.35rem] border border-[#F6D9A8] bg-gradient-to-br from-[#FFF8E6] via-[#FFF3F7] to-[#F6F1FF] p-5">
          <p className="text-xs font-semibold text-[#8A6A12]">{BUCKET_YEAR}년 달성</p>
          <p className="mt-1 font-bold tabular-nums text-[#2B3561]"><span className="text-4xl">{achieved.length}</span><span className="text-xl text-[#8A8FA8]"> / {list.length}</span></p>
          <div role="progressbar" aria-label="버킷리스트 달성률" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent} className="mt-3 h-3 overflow-hidden rounded-full bg-white/80 shadow-inner"><div className="h-full rounded-full bg-gradient-to-r from-[#FFD66B] to-[#F48FB1] transition-[width] duration-700" style={{ width: `${percent}%` }} /></div>
          <p className="mt-2 text-sm text-[#5A6185]">{list.length === 0 ? "아직 적은 것이 없어요. 첫 번째를 적어 보세요." : waiting.length === 0 ? `${BUCKET_YEAR}년 버킷리스트를 모두 이뤘어요!` : `${percent}% · 아직 ${waiting.length}개가 기다리고 있어요`}</p>
        </section>

        <form onSubmit={submit} className="rounded-[1.35rem] border border-[#F0D3E0] bg-white p-5 shadow-[0_8px_24px_rgba(34,64,53,0.08)]">
          <label className="grid gap-1.5 text-sm font-medium">하고 싶은 것<Input required autoComplete="off" maxLength={MAX_TITLE} value={title} onChange={(event) => setTitle(event.target.value)} placeholder="예: 하프 마라톤 완주, 혼자 여행 가기" className="h-11 text-base" /></label>
          <Button type="submit" disabled={adding || !title.trim()} className="mt-3 h-11 w-full bg-[#2B3561] hover:bg-[#3A4578]"><Plus />{adding ? "추가 중" : "버킷리스트에 추가"}</Button>
        </form>
      </div>

      <div className="grid min-w-0 gap-4">
        <section className="min-w-0 rounded-[1.35rem] border bg-white" aria-label="아직 못 이룬 것">
          <div className="flex items-center justify-between gap-3 border-b border-[#EFE9F4] px-4 py-3 sm:px-5"><h3 className="font-bold text-[#2F3660]">하고 싶은 것</h3><p className="text-sm text-[#8A8FA8]">{waiting.length}개</p></div>
          {loading ? <div className="p-4"><LoadingCards /></div> : waiting.length === 0 ? <div className="px-4 py-10 text-center"><p className="font-medium text-[#5A6185]">{list.length === 0 ? "버킷리스트가 비어 있습니다" : "남은 항목이 없습니다"}</p><p className="mt-1 text-sm text-[#A3A7BC]">{list.length === 0 ? "왼쪽에서 하고 싶은 것을 적어 보세요." : "새로 하고 싶은 것이 생기면 더 적어 보세요."}</p></div> : <ul className="divide-y divide-[#F3EFF7]">{waiting.map((item, index) => row(item, index + 1))}</ul>}
        </section>

        {achieved.length > 0 && <section className="min-w-0 rounded-[1.35rem] border border-[#CFE3D6] bg-[#F7FBF8]" aria-label="이룬 것">
          <div className="flex items-center justify-between gap-3 border-b border-[#DDEDE2] px-4 py-3 sm:px-5"><h3 className="font-bold text-[#2F3660]">이룬 것</h3><p className="text-sm text-[#2F7A4F]">{achieved.length}개</p></div>
          <ul className="divide-y divide-[#E6F1EA]">{achieved.map((item) => row(item, null))}</ul>
        </section>}
      </div>
    </div>
  </section>
}
