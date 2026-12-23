// Confirmed values of one test over time (Phase 12, §15). Server-built series only (GET /labs/trends/<test>):
// incompatible units and censored values are excluded by the server and listed, never plotted. Dots only (no
// interpolation between measurements), real time spacing, and each value keeps the range printed on ITS OWN report:
// a range band is drawn only when every plotted report printed the same range text.
import { CartesianGrid, ReferenceArea, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts"
import type { RangeUsed, Trend } from "@/lib/health"
import { AccessibleChartTable } from "./AccessibleChartTable"
import { excludedText, fmtDate, fmtDelta, fmtValue } from "./status"

const pct = (v?: string | null) => (v ? ` (${fmtDelta(v)}%)` : "")
const day = (d: string) => Date.parse(d + "T00:00:00Z")

export function HistoricalTrendChart({ trend, range, height = 240 }: { trend: Trend; range?: RangeUsed | null
  height?: number }) {
  const pts = trend.points.filter((p) => p.plotted && p.sample_date && p.plot_value != null)
    .map((p) => ({ t: day(p.sample_date!), v: Number(p.plot_value), p }))
  const ranges = new Set(trend.points.filter((p) => p.plotted).map((p) => p.reported_range ?? ""))
  const sameRange = ranges.size === 1 && range && (range.low != null || range.high != null)
  const unit = trend.plot_unit ?? ""
  const summary = pts.length === 0 ? `${trend.test_name}: ${trend.points.length ? `${trend.points.length} recorded, none can be put on one chart. ${excludedText(trend.points[trend.points.length - 1].excluded_reason)}.` : "no values recorded."}`
    : `${trend.test_name}: ${pts.length} confirmed value${pts.length > 1 ? "s" : ""} in ${unit}, from ` +
      `${fmtDate(pts[0].p.sample_date)} to ${fmtDate(pts[pts.length - 1].p.sample_date)}.` +
      (trend.excluded_count ? ` ${trend.excluded_count} not plotted (see table).` : "")
  return (
    <AccessibleChartTable caption={`${trend.test_name} history`} summary={summary}
      note={sameRange ? "The shaded band is the range printed on these reports." : ranges.size > 1
        ? "Reports printed different ranges, so no band is drawn; each report's own range is in the table." : null}
      columns={["Sample date", "Value as reported", "Plotted", "Change from previous plotted value", "Range printed on that report", "Note"]}
      rows={trend.points.map((p) => [fmtDate(p.sample_date), fmtValue(p.value_as_reported, p.comparator, p.unit_as_reported),
        p.plotted ? `${p.plot_value} ${unit}` : "Not plotted",
        p.change_from_previous ? fmtDelta(p.change_from_previous.delta, p.change_from_previous.unit) + pct(p.change_from_previous.percent?.value) : "—",
        p.reported_range ?? "None printed", p.excluded_reason ? excludedText(p.excluded_reason) : ""])}>
      {pts.length > 0 ? (
        <div style={{ height }}>
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
              <XAxis dataKey="t" type="number" scale="time" domain={["dataMin - 1296000000", "dataMax + 1296000000"]}
                tickFormatter={(t) => new Date(t).toLocaleDateString(undefined, { month: "short", year: "2-digit", timeZone: "UTC" })}
                tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
              <YAxis dataKey="v" type="number" domain={["auto", "auto"]} width={52}
                tick={{ fontSize: 11, fill: "var(--muted-foreground)" }}
                label={{ value: unit, angle: -90, position: "insideLeft", fontSize: 11, fill: "var(--muted-foreground)" }} />
              {sameRange && <ReferenceArea y1={range!.low != null ? Number(range!.low) : undefined}
                y2={range!.high != null ? Number(range!.high) : undefined} fill="var(--status-within-fill)" fillOpacity={0.12}
                stroke="var(--status-within-fill)" strokeOpacity={0.4} ifOverflow="extendDomain" />}
              <Tooltip cursor={false} content={({ payload }) => {
                const d = payload?.[0]?.payload as (typeof pts)[number] | undefined
                if (!d) return null
                return (
                  <div className="rounded-lg border bg-popover px-3 py-2 text-xs text-popover-foreground shadow">
                    <p className="font-semibold">{fmtDate(d.p.sample_date)}</p>
                    <p>{d.p.plot_value} {unit}</p>
                    {d.p.change_from_previous && <p>Change: {fmtDelta(d.p.change_from_previous.delta, d.p.change_from_previous.unit)}{pct(d.p.change_from_previous.percent?.value)}</p>}
                    <p className="text-muted-foreground">Printed range: {d.p.reported_range ?? "none"}</p>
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
