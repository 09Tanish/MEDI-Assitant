// Confirmed values of one test over time (Phase 12, §15). Server-built series only (GET /labs/trends/<test>):
// incompatible units and censored values are excluded by the server and listed, never plotted. Dots only (no
// interpolation between measurements), real time spacing, and each value keeps the range printed on ITS OWN report:
// a range band is drawn only when every plotted report printed the same limits in the unit of the chart (lib/rangeBand).
// PO-01: the band of a one-sided range reaches to the edge of the chart; a limit that is itself outside is dashed.
import { CartesianGrid, ReferenceArea, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts"
import { useTexts } from "@/i18n/page"
import { healthCharts } from "@/i18n/pages/healthCharts"
import { healthStatus } from "@/i18n/pages/healthStatus"
import type { RangeUsed, Trend } from "@/lib/health"
import { rangeBand, sharedRange } from "@/lib/rangeBand"
import { AccessibleChartTable } from "./AccessibleChartTable"
import { excludedText, fmtDate, fmtDelta, fmtValue, rangeText } from "./status"

const pct = (v?: string | null) => (v ? ` (${fmtDelta(v)}%)` : "")
const day = (d: string) => Date.parse(d + "T00:00:00Z")

// The state comes from the server (range_comparison); these are only its words.
const PLACE = { within_reference_range: "within", below_reference_range: "below",
  above_reference_range: "above", outside_reference_range: "outside" } as const
const COUNT = { within: "countWithin", below: "countBelow", above: "countAbove", outside: "countOutside" } as const
const placeOf = (state: string | null | undefined) => PLACE[(state ?? "") as keyof typeof PLACE]

type T = (key: keyof typeof healthCharts.texts, values?: Record<string, string | number>) => string
function edgeText(r: RangeUsed, unit: string, t: T): string {
  const out = [r.low != null && !r.low_inclusive ? r.low : null, r.high != null && !r.high_inclusive ? r.high : null].filter((x): x is string => !!x)
  return out.length > 1 ? ` ${t("edgeTwo", { low: out[0], high: out[1], unit })}` : out.length ? ` ${t("edgeOne", { limit: out[0], unit })}` : ""
}

export function HistoricalTrendChart({ trend, height = 240 }: { trend: Trend; height?: number }) {
  const { t } = useTexts(healthCharts)
  const { t: st } = useTexts(healthStatus)
  const pts = trend.points.filter((p) => p.plotted && p.sample_date && p.plot_value != null)
    .map((p) => ({ t: day(p.sample_date!), v: Number(p.plot_value), p }))
  const { range, why } = sharedRange(trend.points)
  const axis = rangeBand(pts.map((p) => p.v), range)
  const unit = trend.plot_unit ?? ""
  const compared = trend.points.some((p) => p.range_comparison !== undefined)
  const placed = pts.map((x) => placeOf(x.p.range_comparison)).filter(Boolean)
  const places = (["within", "below", "above", "outside"] as const).map((k) => [placed.filter((x) => x === k).length, k] as const).filter(([c]) => c)
  const name = trend.test_name
  const summary = pts.length === 0 ? trend.points.length ? t("noneOnChart", { name, count: trend.points.length,
    reason: excludedText(trend.points[trend.points.length - 1].excluded_reason, st) }) : t("noValues", { name })
    : t(pts.length > 1 ? "summaryMany" : "summaryOne", { name, count: pts.length, unit,
      from: fmtDate(pts[0].p.sample_date), to: fmtDate(pts[pts.length - 1].p.sample_date) }) +
      (trend.excluded_count ? ` ${t("summaryExcluded", { count: trend.excluded_count })}` : "") +
      (places.length ? ` ${t("summaryPlaces", { places: places.map(([count, k]) => t(COUNT[k], { count })).join(", ") })}` : "") +
      (range ? ` ${t("summaryBand", { range: rangeText(range, st), unit })}${edgeText(range, unit, t)}` : "")
  return (
    <AccessibleChartTable caption={t("historyCaption", { name })} summary={summary}
      note={pts.length === 0 ? null : [why ? t(`noBand.${why}`) : null, placed.length ? t("caution") : null].filter(Boolean).join(" ") || null}
      columns={[t("sampleDate"), t("colValue"), t("colRange"), ...(compared ? [t("colCompared")] : []),
        t("colPlotted"), t("colChange"), t("note")]}
      rows={trend.points.map((p) => [fmtDate(p.sample_date), fmtValue(p.value_as_reported, p.comparator, p.unit_as_reported),
        p.reported_range ?? t("nonePrinted"), ...(compared ? [placeOf(p.range_comparison) ? t(placeOf(p.range_comparison)) : t("notCompared")] : []),
        p.plotted ? `${p.plot_value} ${unit}` : t("notPlotted"),
        p.change_from_previous ? fmtDelta(p.change_from_previous.delta, p.change_from_previous.unit) + pct(p.change_from_previous.percent?.value) : "—",
        p.excluded_reason ? excludedText(p.excluded_reason, st) : ""])}>
      {pts.length > 0 ? (
        <div style={{ height }}>
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
              <XAxis dataKey="t" type="number" scale="time" domain={["dataMin - 1296000000", "dataMax + 1296000000"]}
                tickFormatter={(at) => new Date(at).toLocaleDateString(undefined, { month: "short", year: "2-digit", timeZone: "UTC" })}
                tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
              <YAxis dataKey="v" type="number" domain={axis!.domain} ticks={axis!.ticks} interval={0} width={52}
                tick={{ fontSize: 11, fill: "var(--muted-foreground)" }}
                label={{ value: unit, angle: -90, position: "insideLeft", fontSize: 11, fill: "var(--muted-foreground)" }} />
              {range && <ReferenceArea y1={axis!.y1} y2={axis!.y2} fill="var(--status-within-fill)" fillOpacity={0.12}
                className="pv-range-band" />}
              {range && axis!.low != null && <ReferenceLine y={axis!.low} stroke="var(--status-within-fill)" strokeWidth={1.5}
                strokeDasharray={range.low_inclusive ? undefined : "5 4"} className="pv-range-low" />}
              {range && axis!.high != null && <ReferenceLine y={axis!.high} stroke="var(--status-within-fill)" strokeWidth={1.5}
                strokeDasharray={range.high_inclusive ? undefined : "5 4"} className="pv-range-high" />}
              <Tooltip cursor={false} content={({ payload }) => {
                const d = payload?.[0]?.payload as (typeof pts)[number] | undefined
                if (!d) return null
                return (
                  <div className="rounded-lg border bg-popover px-3 py-2 text-xs text-popover-foreground shadow">
                    <p className="font-semibold">{fmtDate(d.p.sample_date)}</p>
                    <p>{d.p.plot_value} {unit}</p>
                    {d.p.change_from_previous && <p>{t("change", { change: fmtDelta(d.p.change_from_previous.delta, d.p.change_from_previous.unit) + pct(d.p.change_from_previous.percent?.value) })}</p>}
                    <p className="text-muted-foreground">{t("tooltipRange", { range: d.p.reported_range ?? t("noRange") })}
                      {placeOf(d.p.range_comparison) ? ` (${t(placeOf(d.p.range_comparison)).toLowerCase()})` : ""}</p>
                  </div>
                )
              }} />
              <Scatter data={pts} fill="var(--chart-1)" isAnimationActive={false} />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      ) : null}
    </AccessibleChartTable>
  )
}
