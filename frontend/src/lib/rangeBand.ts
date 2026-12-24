// Where a laboratory's printed range lies on a chart (PO-01). Pure geometry: no clinical meaning, no status.
// A one-sided range is open: "below 200" covers everything from the lower edge of the chart up to 200, "above 40"
// everything from 40 up to the upper edge. The axis always contains every value and every printed limit.
import type { RangeUsed, TrendPoint } from "./health"

export interface Band { domain: [number, number]; ticks: number[]; y1: number; y2: number; low: number | null; high: number | null }

const num = (x: string | null | undefined) => (x != null && x !== "" && Number.isFinite(Number(x)) ? Number(x) : null)

function niceStep(raw: number): number {
  const p = 10 ** Math.floor(Math.log10(raw))
  const f = raw / p
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p
}

/** The axis and the band for these values, or an axis without a band when there is no usable range. */
export function rangeBand(values: number[], range: RangeUsed | null): Band | null {
  if (!values.length) return null
  const low = num(range?.low), high = num(range?.high)
  const anchors = [...values, ...[low, high].filter((x): x is number => x != null)]
  let min = Math.min(...anchors), max = Math.max(...anchors)
  const lowest = min
  const span = max - min || Math.abs(max) * 0.2 || 1
  // Room around the outermost numbers. On the open side of a range there is always some band to see.
  min -= span * (low == null && high != null ? 0.5 : 0.15)
  max += span * (high == null && low != null ? 0.5 : 0.15)
  if (lowest >= 0 && min < 0 && !(high === 0 && low == null)) min = 0 // measured amounts do not go below zero
  const step = niceStep((max - min) / 4)
  const clean = (x: number) => Number(x.toPrecision(12))
  const from = Math.floor(clean(min / step)), to = Math.ceil(clean(max / step))
  const ticks = Array.from({ length: to - from + 1 }, (_, i) => clean((from + i) * step))
  const domain: [number, number] = [ticks[0], ticks[ticks.length - 1]]
  return { domain, ticks, low, high, y1: low ?? domain[0], y2: high ?? domain[1] }
}

export type SharedRange = { range: RangeUsed; why: null } | { range: null; why: "none_printed" | "different" | "other_unit" | "not_usable" | null }

/** One band is drawn only if every plotted report printed the same limits, in the unit of the chart. */
export function sharedRange(points: TrendPoint[]): SharedRange {
  const p = points.filter((x) => x.plotted)
  if (!p.length || p.every((x) => x.range_comparison === undefined && !x.reported_range)) return { range: null, why: null }
  if (p.every((x) => !x.reported_range)) return { range: null, why: "none_printed" }
  if (p.some((x) => x.range_in_other_unit)) return { range: null, why: "other_unit" }
  const id = (r?: RangeUsed | null) => (r ? [num(r.low), num(r.high), r.low != null && r.low_inclusive, r.high != null && r.high_inclusive].join("|") : "-")
  const ids = new Set(p.map((x) => id(x.range_used)))
  if (ids.size > 1) return { range: null, why: "different" }
  const r = p[0].range_used
  if (r && (num(r.low) != null || num(r.high) != null)) return { range: r, why: null }
  return { range: null, why: new Set(p.map((x) => x.reported_range)).size > 1 ? "different" : "not_usable" }
}
