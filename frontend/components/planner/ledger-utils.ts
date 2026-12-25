import type { LedgerCategory, LedgerNecessity } from "@/lib/types"
import { formatDate } from "@/components/planner/helpers"

export const necessityOrder: LedgerNecessity[] = ["ESSENTIAL", "FLEXIBLE", "AVOIDABLE"]
export const necessityMeta: Record<LedgerNecessity, { label: string; hint: string; chip: string; bar: string; selected: string; color: string }> = {
  ESSENTIAL: { label: "꼭 필요", hint: "월세·공과금·식비처럼 반드시 나가는 돈", chip: "bg-[#E4EEFF] text-[#3F5FA8]", bar: "bg-[#8AB4FF]", selected: "border-[#8AB4FF] bg-[#EEF4FF]", color: "#8AB4FF" },
  FLEXIBLE: { label: "줄일 수 있음", hint: "필요했지만 덜 쓸 수 있었던 돈", chip: "bg-[#FFF1CC] text-[#8A6A12]", bar: "bg-[#F2C94C]", selected: "border-[#F2C94C] bg-[#FFF8E1]", color: "#F2C94C" },
  AVOIDABLE: { label: "안 써도 됐음", hint: "없어도 괜찮았던 돈", chip: "bg-[#FFD0E1] text-[#C0456B]", bar: "bg-[#F48FB1]", selected: "border-[#F48FB1] bg-[#FFEEF4]", color: "#F48FB1" },
}

// What an expense was for. The list mirrors the backend's LedgerEntryInput.category.
export const categoryOrder: LedgerCategory[] = ["FOOD", "TRANSPORT", "HOBBY", "SOCIAL", "ETC"]
export const categoryMeta: Record<LedgerCategory, { label: string; hint: string }> = {
  FOOD: { label: "식대", hint: "식사, 카페, 장보기, 배달" },
  TRANSPORT: { label: "교통비", hint: "버스·지하철, 택시, 주유" },
  HOBBY: { label: "취미", hint: "운동, 게임, 책, 구독" },
  SOCIAL: { label: "모임·경조사", hint: "약속, 선물, 축의금·조의금" },
  ETC: { label: "기타", hint: "그 밖의 지출" },
}
export const UNCATEGORIZED = "분류 없음"

// Ledger summaries follow the pay cycle: each period starts on payday and ends the day before the next one.
export const PAY_DAY = 25

export const won = (value: number) => `${new Intl.NumberFormat("ko-KR").format(value)}원`
// Thousands separators for an amount field that keeps only its digits.
export const formatDigits = (digits: string) => digits ? new Intl.NumberFormat("ko-KR").format(Number(digits)) : ""
export const dayLabel = (day: string, options: Intl.DateTimeFormatOptions) => formatDate(`${day}T12:00:00+09:00`, options)

// Short axis labels: 1.2억, 350만.
export function compactWon(value: number) {
  const size = Math.abs(value)
  if (size >= 100_000_000) return `${Math.round(value / 10_000_000) / 10}억`
  if (size >= 10_000) return `${Math.round(value / 10_000).toLocaleString("ko-KR")}만`
  return `${value}`
}

export function cycleStart(day: string, offset: number) {
  const [year, month, date] = day.split("-").map(Number)
  const index = year * 12 + (month - 1) + (date >= PAY_DAY ? 0 : -1) + offset
  return `${Math.floor(index / 12)}-${String(index % 12 + 1).padStart(2, "0")}-${PAY_DAY}`
}

export function cycleEnd(start: string) {
  const [year, month] = start.split("-").map(Number)
  const next = new Date(Date.UTC(year, month, PAY_DAY))
  next.setUTCDate(next.getUTCDate() - 1)
  return next.toISOString().slice(0, 10)
}
