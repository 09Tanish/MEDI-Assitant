// A small dot plot of compatible confirmed values (Phase 12). Dots only: nothing is drawn between measurements.
import { useTexts } from "@/i18n/page"
import { healthCharts } from "@/i18n/pages/healthCharts"
import type { TrendPoint } from "@/lib/health"
import { fmtDate } from "./status"

export function BiomarkerSparkline({ points, unit, label, width = 120, height = 32 }: {
  points: TrendPoint[]; unit: string | null; label: string; width?: number; height?: number
}) {
  const { t } = useTexts(healthCharts)
  const pts = points.filter((p) => p.plotted && p.plot_value != null && p.sample_date)
  if (pts.length === 0) return <span className="text-xs text-muted-foreground">{t("noPlottable")}</span>
  const vals = pts.map((p) => Number(p.plot_value))
  const times = pts.map((p) => Date.parse(p.sample_date! + "T00:00:00Z"))
  let lo = Math.min(...vals), hi = Math.max(...vals)
  if (lo === hi) { lo -= 1; hi += 1 }
  const t0 = Math.min(...times), t1 = Math.max(...times)
  const x = (at: number) => (t1 === t0 ? width / 2 : 5 + ((at - t0) / (t1 - t0)) * (width - 10))
  const y = (v: number) => 4 + (1 - (v - lo) / (hi - lo)) * (height - 8)
  const desc = t(pts.length > 1 ? "sparkMany" : "sparkOne", { label, count: pts.length, unit: unit ?? t("sameUnit"),
    points: pts.map((p) => t("sparkPoint", { value: String(p.plot_value), date: fmtDate(p.sample_date) })).join("; ") })
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={desc}>
      <line x1={0} x2={width} y1={height - 1} y2={height - 1} stroke="var(--chart-grid)" />
      {pts.map((p, i) => (
        <circle key={p.observation_id} cx={x(times[i])} cy={y(vals[i])} r={i === pts.length - 1 ? 3.5 : 2.5}
          fill={i === pts.length - 1 ? "var(--chart-1)" : "var(--chart-2)"} />
      ))}
    </svg>
  )
}
