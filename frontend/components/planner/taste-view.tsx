"use client"

import { FormEvent, useState } from "react"
import { ArrowLeftRight, Pencil, Plus, Save, ThumbsDown, ThumbsUp, Trash2, X } from "lucide-react"
import type { TasteItem, TasteKind } from "@/lib/types"
import { LoadingCards } from "@/components/planner/shared"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

const MAX_CONTENT = 200
const sides: { kind: TasteKind; title: string; other: string; placeholder: string; empty: string; card: string; head: string; badge: string; button: string; icon: typeof ThumbsUp }[] = [
  { kind: "LIKE", title: "좋아하는 것", other: "싫어하는 것으로 옮기기", placeholder: "예: 비 오는 날 창가 자리", empty: "좋아하는 것을 떠오르는 대로 적어 보세요.", card: "border-[#F0D3E0]", head: "bg-[#FFF2F7] text-[#C2497A]", badge: "bg-[#FFE4EE] text-[#C2497A]", button: "bg-[#E85D8E] text-white hover:bg-[#D94C7E]", icon: ThumbsUp },
  { kind: "DISLIKE", title: "싫어하는 것", other: "좋아하는 것으로 옮기기", placeholder: "예: 약속 시간에 늦는 것", empty: "싫어하는 것도 솔직하게 적어 보세요.", card: "border-[#D9D5EE]", head: "bg-[#F4F1FB] text-[#5B4DB0]", badge: "bg-[#E9E4F8] text-[#5B4DB0]", button: "bg-[#7A6BC9] text-white hover:bg-[#6A5BB9]", icon: ThumbsDown },
]

export function TasteView({ loading, items, addItem, saveItem, removeItem }: {
  loading: boolean
  items: TasteItem[]
  addItem: (kind: TasteKind, content: string) => Promise<boolean>
  saveItem: (item: TasteItem, kind: TasteKind, content: string) => Promise<boolean>
  removeItem: (id: number) => Promise<void>
}) {
  const [drafts, setDrafts] = useState<Record<TasteKind, string>>({ LIKE: "", DISLIKE: "" })
  const [adding, setAdding] = useState<TasteKind | null>(null)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editText, setEditText] = useState("")
  const [busyId, setBusyId] = useState<number | null>(null)

  async function submit(event: FormEvent, kind: TasteKind) {
    event.preventDefault()
    const content = drafts[kind].trim()
    if (!content || adding !== null) return
    setAdding(kind)
    try { if (await addItem(kind, content)) setDrafts((current) => ({ ...current, [kind]: "" })) } finally { setAdding(null) }
  }

  async function change(item: TasteItem, kind: TasteKind, content: string) {
    if (!content.trim() || busyId !== null) return
    setBusyId(item.id)
    try { if (await saveItem(item, kind, content.trim())) setEditingId(null) } finally { setBusyId(null) }
  }

  if (loading) return <LoadingCards />

  return <section aria-labelledby="taste-heading">
    <div className="mb-6"><p className="mb-1 text-sm font-semibold text-[#E85D8E]">MY TASTE</p><h2 id="taste-heading" className="font-display text-xl text-[#2B3561] md:text-2xl">좋아하는 것과 싫어하는 것을 나눠 적어요</h2><p className="mt-2 text-sm text-[#8A8FA8]">사소한 것도 괜찮아요. 떠오를 때마다 한 줄씩 적어 두고 양쪽을 나란히 보면 내 취향이 보입니다.</p></div>

    <div className="grid gap-6 lg:grid-cols-2">
      {sides.map((side) => {
        const list = items.filter((item) => item.kind === side.kind)
        const Icon = side.icon
        const headingId = `taste-${side.kind.toLowerCase()}-heading`
        return <section key={side.kind} aria-labelledby={headingId} className={`h-fit min-w-0 overflow-hidden rounded-[1.35rem] border bg-white ${side.card}`}>
          <div className={`flex items-center justify-between gap-3 px-4 py-3 sm:px-5 ${side.head}`}><h3 id={headingId} className="flex items-center gap-2 font-bold"><Icon className="size-5" />{side.title}</h3><span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold tabular-nums ${side.badge}`}>{list.length}개</span></div>
          <form onSubmit={(event) => void submit(event, side.kind)} className="flex gap-2 border-b border-[#F3EFF7] p-4 sm:px-5">
            <Input aria-label={`${side.title} 적기`} autoComplete="off" maxLength={MAX_CONTENT} value={drafts[side.kind]} onChange={(event) => setDrafts((current) => ({ ...current, [side.kind]: event.target.value }))} placeholder={side.placeholder} className="h-11 min-w-0 flex-1 bg-[#FBF9FC] text-base" />
            <Button type="submit" disabled={adding !== null || !drafts[side.kind].trim()} className={`h-11 shrink-0 ${side.button}`}><Plus />{adding === side.kind ? "추가 중" : "추가"}</Button>
          </form>
          {list.length === 0 ? <p className="px-4 py-10 text-center text-sm text-[#8A8FA8]">{side.empty}</p> : <ul className="divide-y divide-[#F3EFF7]">{list.map((item) => <li key={item.id} className="flex items-center gap-2 px-4 py-2.5 sm:px-5">
            {editingId === item.id
              ? <form onSubmit={(event) => { event.preventDefault(); void change(item, item.kind, editText) }} className="flex min-w-0 flex-1 gap-2"><Input autoFocus aria-label={`${side.title} 내용 수정`} maxLength={MAX_CONTENT} value={editText} onChange={(event) => setEditText(event.target.value)} className="h-10 min-w-0 flex-1 text-base" /><Button type="submit" size="icon" aria-label="수정 저장" disabled={busyId !== null || !editText.trim()} className="size-10 shrink-0 bg-[#2B3561] hover:bg-[#3A4578]"><Save className="size-4" /></Button><Button type="button" size="icon" variant="outline" aria-label="수정 취소" onClick={() => setEditingId(null)} className="size-10 shrink-0"><X className="size-4" /></Button></form>
              : <>
                <p className="min-w-0 flex-1 break-words font-medium text-[#2F3660]">{item.content}</p>
                <div className="flex shrink-0 gap-0.5">
                  <Button type="button" size="icon" variant="ghost" aria-label={`${item.content} ${side.other}`} title={side.other} disabled={busyId !== null} onClick={() => void change(item, item.kind === "LIKE" ? "DISLIKE" : "LIKE", item.content)} className="size-8 text-[#8A8FA8]"><ArrowLeftRight className="size-4" /></Button>
                  <Button type="button" size="icon" variant="ghost" aria-label={`${item.content} 수정`} onClick={() => { setEditText(item.content); setEditingId(item.id) }} className="size-8 text-[#5A6185]"><Pencil className="size-4" /></Button>
                  <AlertDialog><AlertDialogTrigger asChild><Button type="button" size="icon" variant="ghost" aria-label={`${item.content} 삭제`} className="size-8 text-[#C06A84]"><Trash2 className="size-4" /></Button></AlertDialogTrigger><AlertDialogContent><AlertDialogHeader><AlertDialogTitle>이 항목을 삭제할까요?</AlertDialogTitle><AlertDialogDescription>‘{item.content}’ 항목이 {side.title}에서 삭제되며 되돌릴 수 없습니다.</AlertDialogDescription></AlertDialogHeader><AlertDialogFooter><AlertDialogCancel>취소</AlertDialogCancel><AlertDialogAction variant="destructive" onClick={() => void removeItem(item.id)}>삭제</AlertDialogAction></AlertDialogFooter></AlertDialogContent></AlertDialog>
                </div>
              </>}
          </li>)}</ul>}
        </section>
      })}
    </div>
  </section>
}
