// Recorded blood pressure readings (Phase 12). Values only: no targets, categories or ranges are drawn, because no
// approved methodology for them exists in this deployment. Systolic and diastolic use different shapes and words.
import { CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts"
import type { VitalTrend } from "@/lib/health"
import { AccessibleChartTable } from "./AccessibleChartTable"
import { fmtDate } from "./status"

export function BloodPressureChart({ trend, height = 240 }: { trend: VitalTrend; height?: number }) {
  const sys = trend.points.map((p) => ({ t: Date.parse(p.measured_at), v: Number(p.values.systolic), p }))
  const dia = trend.points.map((p) => ({ t: Date.parse(p.measured_at), v: Number(p.values.diastolic), p }))
  const s = trend.series.systolic?.summary, d = trend.series.diastolic?.summary
  const summary = trend.points.length === 0 ? (trend.missing ?? "No confirmed readings.")
    : `${trend.points.length} confirmed readings${trend.window_days ? ` in the last ${trend.window_days} days` : ""}. Latest ${s?.latest?.value}/${d?.latest?.value} mmHg; ` +
      `systolic ranged ${s?.min} to ${s?.max}, diastolic ${d?.min} to ${d?.max} mmHg.`
  return (
    <AccessibleChartTable caption="Blood pressure readings" summary={summary} note={trend.note}
      columns={["Date and time", "Systolic (mmHg)", "Diastolic (mmHg)", "Method", "Source"]}
      rows={trend.points.map((p) => [fmtDate(p.measured_at, true), p.values.systolic, p.values.diastolic,
        (p.method ?? "not recorded").replace(/_/g, " "), p.source_kind.replace(/_/g, " ")])}>
      {trend.points.length > 0 && (
        <div style={{ height }}>
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
              <XAxis dataKey="t" type="number" scale="time" domain={["dataMin - 432000000", "dataMax + 432000000"]}
                tickFormatter={(t) => new Date(t).toLocaleDateString(undefined, { day: "numeric", month: "short" })}
                tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
              <YAxis dataKey="v" type="number" domain={["auto", "auto"]} width={44}
                tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
              <Tooltip cursor={false} content={({ payload }) => {
                const x = payload?.[0]?.payload as (typeof sys)[number] | undefined
                if (!x) return null
                return <div className="rounded-lg border bg-popover px-3 py-2 text-xs text-popover-foreground shadow">
                  <p className="font-semibold">{fmtDate(x.p.measured_at, true)}</p>
                  <p>{x.p.values.systolic}/{x.p.values.diastolic} mmHg</p></div>
              }} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Scatter name="Systolic (circles)" data={sys} fill="var(--chart-1)" shape="circle" isAnimationActive={false} />
              <Scatter name="Diastolic (triangles)" data={dia} fill="var(--chart-2)" shape="triangle" isAnimationActive={false} />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      )}
    </AccessibleChartTable>
  )
}
