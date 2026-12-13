"use client"

import { useMemo } from "react"
import { Bar, BarChart, CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts"
import type { AssetSnapshot, LedgerEntry } from "@/lib/types"
import { compactWon, cycleStart, dayLabel, won } from "@/components/planner/ledger-utils"
import { ChartContainer, ChartLegend, ChartLegendContent, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"

const assetConfig = { amount: { label: "자산", color: "#7A6BC9" } } satisfies ChartConfig
const flowConfig = {
  income: { label: "수입", color: "#8AB4FF" },
  expense: { label: "지출", color: "#F48FB1" },
  saving: { label: "저축·투자", color: "#7CC79A" },
} satisfies ChartConfig
// Skipped purchases moved no money, so they stay out of the flow chart.
const flowKey = { INCOME: "income", EXPENSE: "expense", SAVING: "saving", RESISTED: null } as const
const CYCLES = 6
const MAX_ASSET_POINTS = 24

export function LedgerCharts({ assets, entries, today }: { assets: AssetSnapshot[]; entries: LedgerEntry[]; today: string }) {
  const assetData = useMemo(() => assets.slice(-MAX_ASSET_POINTS).map((item) => ({
    label: dayLabel(item.snapshot_date, { year: "2-digit", month: "numeric" }), amount: item.amount,
  })), [assets])
  const flowData = useMemo(() => Array.from({ length: CYCLES }, (_, index) => {
    const start = cycleStart(today, index - CYCLES + 1)
    const totals = { label: `${Number(start.slice(5, 7))}월 주기`, income: 0, expense: 0, saving: 0 }
    for (const entry of entries) {
      const key = flowKey[entry.entry_type]
      if (key && cycleStart(entry.entry_date, 0) === start) totals[key] += entry.amount
    }
    return totals
  }), [entries, today])
  const hasFlow = flowData.some((item) => item.income + item.expense + item.saving > 0)
  const growth = assets.length > 1 ? assets[assets.length - 1].amount - assets[0].amount : null

  return <section aria-label="가계부 그래프" className="mb-6 grid gap-5 rounded-[1.35rem] border bg-white p-4 sm:p-5 lg:grid-cols-2">
    <div className="min-w-0">
      <h3 className="font-bold text-[#2F3660]">자산 변화</h3>
      <p className="mt-1 text-sm text-[#8A8FA8]">{growth === null ? "월급날마다 적은 자산이 선으로 이어집니다." : <>첫 기록보다 <strong className={growth < 0 ? "text-[#C0456B]" : "text-[#2B3561]"}>{growth < 0 ? "-" : "+"}{won(Math.abs(growth))}</strong></>}</p>
      {assetData.length ? <ChartContainer config={assetConfig} className="mt-3 aspect-auto h-[240px] w-full">
        <LineChart accessibilityLayer data={assetData} margin={{ top: 8, right: 12, left: 4 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" />
          <XAxis dataKey="label" tickLine={false} axisLine={false} />
          <YAxis tickFormatter={compactWon} domain={["auto", "auto"]} tickLine={false} axisLine={false} width={52} />
          <ChartTooltip cursor={false} content={<ChartTooltipContent formatter={(value) => won(Number(value))} />} />
          <Line type="monotone" dataKey="amount" stroke="var(--color-amount)" strokeWidth={3} dot={{ fill: "var(--color-amount)", r: 4 }} />
        </LineChart>
      </ChartContainer> : <div className="mt-3 grid h-[240px] place-items-center rounded-xl border border-dashed px-4 text-center text-sm text-[#8A8FA8]">아직 기록한 자산이 없습니다. 요약 아래의 ‘월급날 자산’ 칸에 적어 보세요.</div>}
    </div>
    <div className="min-w-0 border-t border-[#EFE9F4] pt-5 lg:border-l lg:border-t-0 lg:pl-5 lg:pt-0">
      <h3 className="font-bold text-[#2F3660]">월급 주기별 수입·지출·저축</h3>
      <p className="mt-1 text-sm text-[#8A8FA8]">최근 {CYCLES}번의 월급 주기를 나란히 봅니다.</p>
      {hasFlow ? <ChartContainer config={flowConfig} className="mt-3 aspect-auto h-[240px] w-full">
        <BarChart accessibilityLayer data={flowData} margin={{ top: 8, right: 4, left: 4 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" />
          <XAxis dataKey="label" tickLine={false} axisLine={false} tickFormatter={(value: string) => value.replace(" 주기", "")} />
          <YAxis tickFormatter={compactWon} tickLine={false} axisLine={false} width={48} />
          <ChartTooltip cursor={false} content={<ChartTooltipContent formatter={(value, name) => `${flowConfig[name as keyof typeof flowConfig]?.label ?? name} ${won(Number(value))}`} />} />
          <ChartLegend content={<ChartLegendContent />} />
          {/* Same order as the legend, which Recharts sorts by key. */}
          <Bar dataKey="expense" fill="var(--color-expense)" radius={4} />
          <Bar dataKey="income" fill="var(--color-income)" radius={4} />
          <Bar dataKey="saving" fill="var(--color-saving)" radius={4} />
        </BarChart>
      </ChartContainer> : <div className="mt-3 grid h-[240px] place-items-center rounded-xl border border-dashed px-4 text-center text-sm text-[#8A8FA8]">가계부를 적기 시작하면 주기별 막대가 그려집니다.</div>}
    </div>
  </section>
}
