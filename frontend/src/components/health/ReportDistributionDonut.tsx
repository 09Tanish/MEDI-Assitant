// Distribution of one report's confirmed results by the deterministic printed-range comparison (Phase 12, §12).
// Segments use status colours AND are labelled in the legend with words, counts and icons; a table is available.
import { Cell, Pie, PieChart, ResponsiveContainer } from "recharts"
import { useTexts } from "@/i18n/page"
import { healthCharts } from "@/i18n/pages/healthCharts"
import type { ReportSummary } from "@/lib/health"
import { AccessibleChartTable } from "./AccessibleChartTable"
import { BUCKET, TONE_FILL } from "./status"

export function ReportDistributionDonut({ s }: { s: ReportSummary }) {
  const { t } = useTexts(healthCharts)
  const data = s.distribution.filter((d) => d.count > 0)
  const total = s.totals.observations
  const summary = t("donutSummary", { total, list: s.distribution.map((d) => `${d.count} ${d.label.toLowerCase()}`).join(", ") })
  return (
    <AccessibleChartTable caption={t("donutCaption")} summary={summary}
      columns={[t("comparison"), t("resultsColumn"), t("share")]}
      rows={s.distribution.map((d) => [d.label, String(d.count), total ? `${Math.round((d.count / total) * 100)}%` : "—"])}>
      <div className="@container"><div className="flex flex-col items-center gap-4 @md:flex-row">
        <div className="relative size-44 shrink-0">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={data} dataKey="count" nameKey="label" innerRadius="62%" outerRadius="100%" paddingAngle={data.length > 1 ? 2 : 0}
                stroke={data.length > 1 ? "var(--card)" : "none"} strokeWidth={2} isAnimationActive={false}>
                {data.map((d) => <Cell key={d.key} fill={TONE_FILL[BUCKET[d.key].tone]} />)}
              </Pie>
            </PieChart>
          </ResponsiveContainer>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center" aria-hidden="true">
            <span className="text-3xl font-bold tabular-nums">{total}</span>
            <span className="text-xs text-muted-foreground">{t("results")}</span>
          </div>
        </div>
        <ul className="flex w-full flex-col gap-2" aria-hidden="true">
          {s.distribution.map((d) => {
            const b = BUCKET[d.key]
            const Icon = b.icon
            return (
              <li key={d.key} className="flex items-center gap-2 text-sm">
                <span className="size-3 shrink-0 rounded-sm" style={{ background: TONE_FILL[b.tone] }} />
                <Icon className="size-4 shrink-0 text-muted-foreground" />
                <span className="flex-1">{d.label}</span>
                <span className="font-semibold tabular-nums">{d.count}</span>
              </li>
            )
          })}
        </ul>
      </div></div>
    </AccessibleChartTable>
  )
}
