import { formatDate } from "@/components/planner/helpers"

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
