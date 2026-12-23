// Shared shaping of server trend data for charts (Phase 22). Filtering only hides points; nothing is recalculated.
import type { Trend, VitalTrend } from "./health"

export const PERIODS = [["7", "Last 7 days"], ["30", "Last 30 days"], ["90", "Last 90 days"], ["365", "Last 12 months"], ["all", "All dates"]] as const

/** A single-component reading (heart rate, weight, …) in the shape the laboratory chart draws. */
export function vitalAsTrend(d: VitalTrend): Trend {
  const key = Object.keys(d.series)[0]
  const unit = d.series[key].unit
  return { test_id: d.kind, test_name: d.label, plot_unit: unit, order: "oldest_first", notice: d.note, trend_assessment: null,
    trend_assessment_status: "", plotted_count: d.points.length, excluded_count: 0,
    points: d.points.map((p) => ({ observation_id: p.id, report_id: "", sample_date: p.measured_at.slice(0, 10),
      value_as_reported: p.values[key], comparator: null, unit_as_reported: unit, reported_range: null, plotted: true,
      plot_value: p.values[key], change_from_previous: null, excluded_reason: null })) }
}

/** Points inside the period and from the chosen reports. A result without a date is kept only for "All dates". */
export function filterTrend(t: Trend, period: string, reports: Set<string> | null, today = new Date()): Trend {
  const since = period === "all" ? null : new Date(today.getTime() - Number(period) * 86_400_000).toISOString().slice(0, 10)
  const points = t.points.filter((p) => (!since || (!!p.sample_date && p.sample_date >= since)) && (!reports || reports.has(p.report_id)))
  return { ...t, points, plotted_count: points.filter((p) => p.plotted).length, excluded_count: points.filter((p) => !p.plotted).length }
}
