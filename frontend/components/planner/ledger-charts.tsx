"use client"

import { useMemo, useState } from "react"
import { Bar, BarChart, CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts"
import type { AssetSnapshot, LedgerCategory, LedgerEntry } from "@/lib/types"
import { categoryMeta, categoryOrder, compactWon, cycleStart, dayLabel, necessityMeta, won } from "@/components/planner/ledger-utils"
import { ChartContainer, ChartLegend, ChartLegendContent, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"

// The travel fund is a fraction of the total, so the two share one chart through a
// switch instead of one axis on which the smaller line would lie flat.
const assetSeries = {
  amount: { label: "자산", color: "#7A6BC9" },
  travel: { label: "여행 자금", color: "#E08A3C" },
} as const
type AssetSeries = keyof typeof assetSeries
const flowConfig = {
  income: { label: "수입", color: "#8AB4FF" },
  expense: { label: "지출", color: "#F48FB1" },
  saving: { label: "저축·투자", color: "#7CC79A" },
} satisfies ChartConfig
// Skipped purchases moved no money, so they stay out of the flow chart.
const flowKey = { INCOME: "income", EXPENSE: "expense", SAVING: "saving", RESISTED: null, CARD_BILL: null } as const
// Stacked from the bottom in this order; the keys also sort the legend the same way.
const levelConfig = {
  level1: { label: necessityMeta.ESSENTIAL.label, color: necessityMeta.ESSENTIAL.color },
  level2: { label: necessityMeta.FLEXIBLE.label, color: necessityMeta.FLEXIBLE.color },
  level3: { label: necessityMeta.AVOIDABLE.label, color: necessityMeta.AVOIDABLE.color },
} satisfies ChartConfig
const levelKey = { ESSENTIAL: "level1", FLEXIBLE: "level2", AVOIDABLE: "level3" } as const
const CYCLES = 6
const MAX_ASSET_POINTS = 24

export function LedgerCharts({ assets, entries, today }: { assets: AssetSnapshot[]; entries: LedgerEntry[]; today: string }) {
  const [picked, setPicked] = useState<AssetSeries>("amount")
  const hasTravel = assets.some((item) => item.travel_amount > 0)
  const series: AssetSeries = hasTravel ? picked : "amount"
  const assetConfig = { value: assetSeries[series] } satisfies ChartConfig
  const assetData = useMemo(() => assets.slice(-MAX_ASSET_POINTS).map((item) => ({
    label: dayLabel(item.snapshot_date, { year: "2-digit", month: "numeric" }),
    value: series === "travel" ? item.travel_amount : item.amount,
  })), [assets, series])
  const flowData = useMemo(() => Array.from({ length: CYCLES }, (_, index) => {
    const start = cycleStart(today, index - CYCLES + 1)
    const totals = { label: `${Number(start.slice(5, 7))}월 주기`, income: 0, expense: 0, saving: 0 }
    for (const entry of entries) {
      const key = flowKey[entry.entry_type]
      if (key && cycleStart(entry.entry_date, 0) === start) totals[key] += entry.amount
    }
    return totals
  }), [entries, today])
  const [category, setCategory] = useState<LedgerCategory | "ALL">("ALL")
  const levelData = useMemo(() => Array.from({ length: CYCLES }, (_, index) => {
    const start = cycleStart(today, index - CYCLES + 1)
    const totals = { label: `${Number(start.slice(5, 7))}월`, level1: 0, level2: 0, level3: 0 }
    for (const entry of entries) {
      if (entry.entry_type !== "EXPENSE" || !entry.necessity) continue
      if ((category === "ALL" || entry.category === category) && cycleStart(entry.entry_date, 0) === start) totals[levelKey[entry.necessity]] += entry.amount
    }
    return totals
  }), [entries, today, category])
  const hasLevels = levelData.some((item) => item.level1 + item.level2 + item.level3 > 0)
  const hasFlow = flowData.some((item) => item.income + item.expense + item.saving > 0)
  const valueOf = (item: AssetSnapshot) => series === "travel" ? item.travel_amount : item.amount
  const growth = assets.length > 1 ? valueOf(assets[assets.length - 1]) - valueOf(assets[0]) : null

  return <section aria-label="가계부 그래프" className="mb-6 grid gap-5 rounded-[1.35rem] border bg-white p-4 sm:p-5 lg:grid-cols-2">
    <div className="min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-bold text-[#2F3660]">{series === "travel" ? "여행 자금 변화" : "자산 변화"}</h3>
        {hasTravel && <div role="group" aria-label="그래프에 보일 항목" className="flex rounded-full bg-[#F3EFF7] p-0.5 text-xs font-semibold">{(Object.keys(assetSeries) as AssetSeries[]).map((key) => <button key={key} type="button" aria-pressed={series === key} onClick={() => setPicked(key)} className={`rounded-full px-3 py-1 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F4A3C0] ${series === key ? "bg-white text-[#2F3660] shadow-sm" : "text-[#8A8FA8] hover:text-[#5A6185]"}`}>{assetSeries[key].label}</button>)}</div>}
      </div>
      <p className="mt-1 text-sm text-[#8A8FA8]">{growth === null ? "월급날마다 적은 자산이 선으로 이어집니다." : <>첫 기록보다 <strong className={growth < 0 ? "text-[#C0456B]" : "text-[#2B3561]"}>{growth < 0 ? "-" : "+"}{won(Math.abs(growth))}</strong></>}</p>
      {assetData.length ? <ChartContainer config={assetConfig} className="mt-3 aspect-auto h-[240px] w-full">
        <LineChart accessibilityLayer data={assetData} margin={{ top: 8, right: 12, left: 4 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" />
          <XAxis dataKey="label" tickLine={false} axisLine={false} />
          <YAxis tickFormatter={compactWon} domain={["auto", "auto"]} tickLine={false} axisLine={false} width={52} />
          <ChartTooltip cursor={false} content={<ChartTooltipContent formatter={(value) => won(Number(value))} />} />
          <Line type="monotone" dataKey="value" stroke="var(--color-value)" strokeWidth={3} dot={{ fill: "var(--color-value)", r: 4 }} />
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
    <div className="min-w-0 border-t border-[#EFE9F4] pt-5 lg:col-span-2">
      <h3 className="font-bold text-[#2F3660]">분류별 지출, 얼마나 필요했나</h3>
      <p className="mt-1 text-sm text-[#8A8FA8]">분류를 고르면 최근 {CYCLES}번의 월급 주기 동안 꼭 필요했던 돈과 안 써도 됐던 돈이 어떻게 달라졌는지 보입니다.</p>
      <div role="group" aria-label="그래프에 보일 지출 분류" className="mt-3 flex flex-wrap gap-1.5">{(["ALL", ...categoryOrder] as const).map((key) => <button key={key} type="button" aria-pressed={category === key} onClick={() => setCategory(key)} className={`h-9 rounded-full border px-3 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#F4A3C0] ${category === key ? "border-[#2B3561] bg-[#2B3561] text-white" : "border-[#E3DCEA] bg-white text-[#5A6185] hover:bg-[#FBF9FC]"}`}>{key === "ALL" ? "전체" : categoryMeta[key].label}</button>)}</div>
      {hasLevels ? <ChartContainer config={levelConfig} className="mt-3 aspect-auto h-[240px] w-full">
        <BarChart accessibilityLayer data={levelData} margin={{ top: 8, right: 4, left: 4 }}>
          <CartesianGrid vertical={false} strokeDasharray="3 3" />
          <XAxis dataKey="label" tickLine={false} axisLine={false} />
          <YAxis tickFormatter={compactWon} tickLine={false} axisLine={false} width={48} />
          <ChartTooltip cursor={false} content={<ChartTooltipContent formatter={(value, name) => `${levelConfig[name as keyof typeof levelConfig]?.label ?? name} ${won(Number(value))}`} />} />
          <ChartLegend content={<ChartLegendContent />} />
          <Bar dataKey="level1" stackId="level" fill="var(--color-level1)" />
          <Bar dataKey="level2" stackId="level" fill="var(--color-level2)" />
          <Bar dataKey="level3" stackId="level" fill="var(--color-level3)" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ChartContainer> : <div className="mt-3 grid h-[240px] place-items-center rounded-xl border border-dashed px-4 text-center text-sm text-[#8A8FA8]">{category === "ALL" ? "지출을 적기 시작하면 주기별 막대가 그려집니다." : `최근 ${CYCLES}번의 주기에 ‘${categoryMeta[category].label}’로 적은 지출이 없습니다.`}</div>}
    </div>
  </section>
}
