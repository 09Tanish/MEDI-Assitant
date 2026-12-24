// Confirmed values of one test over time (Phase 12, §15). Server-built series only (GET /labs/trends/<test>):
// incompatible units and censored values are excluded by the server and listed, never plotted. Dots only (no
// interpolation between measurements), real time spacing, and each value keeps the range printed on ITS OWN report:
// a range band is drawn only when every plotted report printed the same limits in the unit of the chart (lib/rangeBand).
// PO-01: the band of a one-sided range reaches to the edge of the chart; a limit that is itself outside is dashed.
import { CartesianGrid, ReferenceArea, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts"
import type { RangeUsed, Trend } from "@/lib/health"
import { rangeBand, sharedRange } from "@/lib/rangeBand"
import { AccessibleChartTable } from "./AccessibleChartTable"
import { excludedText, fmtDate, fmtDelta, fmtValue, rangeText } from "./status"

const pct = (v?: string | null) => (v ? ` (${fmtDelta(v)}%)` : "")
const day = (d: string) => Date.parse(d + "T00:00:00Z")

// The state comes from the server (range_comparison); these are only its words.
const PLACE: Record<string, string> = { within_reference_range: "Within", below_reference_range: "Below",
  above_reference_range: "Above", outside_reference_range: "Outside" }
const NO_BAND = { none_printed: "The reports printed no range for this test, so no band is drawn.",
  different: "Reports printed different ranges, so no band is drawn; each report's own range is in the table.",
  other_unit: "Some reports printed their range in another unit than this chart, so no band is drawn; each report's own range is in the table.",
  not_usable: "The printed range cannot be drawn, so there is no band; its text is in the table." }
// Being inside a printed range is a comparison with one laboratory's numbers, never a statement about a person's health.
const CAUTION = "A value inside a laboratory's printed range does not by itself mean good health."

function edgeText(r: RangeUsed, unit: string): string {
  const out = [r.low != null && !r.low_inclusive ? r.low : null, r.high != null && !r.high_inclusive ? r.high : null].filter(Boolean)
  return out.length ? ` ${out.join(" and ")} ${unit} ${out.length > 1 ? "themselves are" : "itself is"} not inside it (dashed line).` : ""
}

export function HistoricalTrendChart({ trend, height = 240 }: { trend: Trend; height?: number }) {
  const pts = trend.points.filter((p) => p.plotted && p.sample_date && p.plot_value != null)
    .map((p) => ({ t: day(p.sample_date!), v: Number(p.plot_value), p }))
  const { range, why } = sharedRange(trend.points)
  const axis = rangeBand(pts.map((p) => p.v), range)
  const unit = trend.plot_unit ?? ""
  const compared = trend.points.some((p) => p.range_comparison !== undefined)
  const placed = pts.map((x) => PLACE[x.p.range_comparison ?? ""]).filter(Boolean)
  const places = ["Within", "Below", "Above", "Outside"].map((k) => [placed.filter((x) => x === k).length, k.toLowerCase()] as const).filter(([c]) => c)
  const summary = pts.length === 0 ? `${trend.test_name}: ${trend.points.length ? `${trend.points.length} recorded, none can be put on one chart. ${excludedText(trend.points[trend.points.length - 1].excluded_reason)}.` : "no values recorded."}`
    : `${trend.test_name}: ${pts.length} confirmed value${pts.length > 1 ? "s" : ""} in ${unit}, from ` +
      `${fmtDate(pts[0].p.sample_date)} to ${fmtDate(pts[pts.length - 1].p.sample_date)}.` +
      (trend.excluded_count ? ` ${trend.excluded_count} not plotted (see table).` : "") +
      (places.length ? ` Compared with the range printed on each report: ${places.map(([c, k]) => `${c} ${k}`).join(", ")}.` : "") +
      (range ? ` The shaded band is the range printed on these reports: ${rangeText(range)} ${unit}.${edgeText(range, unit)}` : "")
  return (
    <AccessibleChartTable caption={`${trend.test_name} history`} summary={summary}
      note={pts.length === 0 ? null : [why ? NO_BAND[why] : null, placed.length ? CAUTION : null].filter(Boolean).join(" ") || null}
      columns={["Sample date", "Value as reported", "Range printed on that report", ...(compared ? ["Compared with that range"] : []),
        "Plotted", "Change from previous plotted value", "Note"]}
      rows={trend.points.map((p) => [fmtDate(p.sample_date), fmtValue(p.value_as_reported, p.comparator, p.unit_as_reported),
        p.reported_range ?? "None printed", ...(compared ? [PLACE[p.range_comparison ?? ""] ?? "Not compared"] : []),
        p.plotted ? `${p.plot_value} ${unit}` : "Not plotted",
        p.change_from_previous ? fmtDelta(p.change_from_previous.delta, p.change_from_previous.unit) + pct(p.change_from_previous.percent?.value) : "—",
        p.excluded_reason ? excludedText(p.excluded_reason) : ""])}>
      {pts.length > 0 ? (
        <div style={{ height }}>
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
              <XAxis dataKey="t" type="number" scale="time" domain={["dataMin - 1296000000", "dataMax + 1296000000"]}
                tickFormatter={(t) => new Date(t).toLocaleDateString(undefined, { month: "short", year: "2-digit", timeZone: "UTC" })}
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
                    {d.p.change_from_previous && <p>Change: {fmtDelta(d.p.change_from_previous.delta, d.p.change_from_previous.unit)}{pct(d.p.change_from_previous.percent?.value)}</p>}
                    <p className="text-muted-foreground">Printed range: {d.p.reported_range ?? "none"}
                      {PLACE[d.p.range_comparison ?? ""] ? ` (${PLACE[d.p.range_comparison!].toLowerCase()})` : ""}</p>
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
