// PO-01: where a printed range lies on a chart. All numbers are SYNTHETIC. The drawn pixels are checked in a browser by
// tools/browser/corrections_check.js.
import { afterEach, describe, expect, it } from "vitest"
import { cleanup, render, screen } from "@testing-library/react"
import { HistoricalTrendChart } from "@/components/health/HistoricalTrendChart"
import type { RangeUsed, Trend, TrendPoint } from "@/lib/health"
import { rangeBand, sharedRange } from "@/lib/rangeBand"

afterEach(cleanup)
const r = (low: string | null, high: string | null, li = true, hi = true): RangeUsed => ({ low, high, low_inclusive: li, high_inclusive: hi })

describe("band geometry", () => {
  it.each([[true], [false]])("less than (or equal, %s): from the bottom of the chart up to the limit", (inc) => {
    const b = rangeBand([98, 130, 210], r(null, "130", true, inc))!
    expect([b.y1, b.y2]).toEqual([b.domain[0], 130])
    expect(b.domain[0]).toBeLessThan(98); expect(b.domain[1]).toBeGreaterThan(210)
  })
  it.each([[true], [false]])("greater than (or equal, %s): from the limit up to the top of the chart", (inc) => {
    const b = rangeBand([35, 40, 62], r("40", null, inc))!
    expect([b.y1, b.y2]).toEqual([40, b.domain[1]])
    expect(b.domain[1]).toBeGreaterThan(62)
  })
  it("two sides: exactly between the limits", () => {
    const b = rangeBand([3.9, 9.8], r("4.0", "5.6"))!
    expect([b.y1, b.y2]).toEqual([4, 5.6])
  })
  it("keeps the range on the chart when every value is far outside, and the values too", () => {
    for (const [v, x] of [[[900, 1200], r(null, "40")], [[2, 3], r("100", "200")], [[1], r("40", null)], [[500], r(null, "5")]] as const) {
      const b = rangeBand([...v], x)!
      for (const n of [...v, b.low, b.high]) if (n != null) { expect(n).toBeGreaterThanOrEqual(b.domain[0]); expect(n).toBeLessThanOrEqual(b.domain[1]) }
      expect(b.y2).toBeGreaterThan(b.y1)
    }
  })
  it("has a visible band when the only value equals the limit", () => {
    for (const x of [r(null, "130"), r("130", null), r("130", "131")]) { const b = rangeBand([130], x)!; expect(b.y2 - b.y1).toBeGreaterThan(0) }
  })
  it("never draws measured amounts below zero, but keeps negative values", () => {
    expect(rangeBand([0.1, 8], r(null, "3"))!.domain[0]).toBe(0)
    expect(rangeBand([-3, 1], r("-2", "2"))!.domain[0]).toBeLessThanOrEqual(-3)
  })
  it("has ticks without rounding noise and no band without a range", () => {
    const b = rangeBand([0.8, 0.9], null)!
    expect(b.ticks.every((t) => String(t).length < 6)).toBe(true)
    expect([b.low, b.high]).toEqual([null, null])
    expect(rangeBand([], r("1", "2"))).toBeNull()
  })
})

const point = (v: string, printed: string | null, used: RangeUsed | null, state: string, over: Partial<TrendPoint> = {}): TrendPoint => ({
  observation_id: v + printed + state + JSON.stringify(over), report_id: "r" + v, sample_date: "2026-01-0" + (v.length % 9 + 1), value_as_reported: v, comparator: null,
  unit_as_reported: "mg/dL", reported_range: printed, plotted: true, plot_value: v, change_from_previous: null, excluded_reason: null,
  range_comparison: state, range_used: used, range_in_other_unit: false, ...over })

describe("one range for the whole chart", () => {
  const w = "within_reference_range"
  it("needs the same limits on every plotted report", () => {
    expect(sharedRange([point("1", "< 5", r(null, "5", true, false), w), point("2", "<5.0", r(null, "5.0", true, false), w)]).range?.high).toBe("5")
    expect(sharedRange([point("1", "< 5", r(null, "5", true, false), w), point("2", "<= 5", r(null, "5"), w)]).why).toBe("different")
    expect(sharedRange([point("1", "1 - 5", r("1", "5"), w), point("2", "1 - 6", r("1", "6"), w)]).why).toBe("different")
    expect(sharedRange([point("1", "1 - 5", r("1", "5"), w), point("2", null, null, "insufficient_information")]).why).toBe("different")
  })
  it("ignores reports that are not plotted", () => {
    expect(sharedRange([point("1", "1 - 5", r("1", "5"), w), point("2", "9 - 10", r("9", "10"), w, { plotted: false })]).range?.low).toBe("1")
  })
  it("is refused for another unit, for no range and for a range that cannot be read", () => {
    expect(sharedRange([point("1", "1 - 5", r("1", "5"), w), point("2", "10 - 50", null, w, { range_in_other_unit: true })]).why).toBe("other_unit")
    expect(sharedRange([point("1", null, null, "insufficient_information")]).why).toBe("none_printed")
    expect(sharedRange([point("1", "Male: 1 - 5", null, "unknown")]).why).toBe("not_usable")
    expect(sharedRange([])).toEqual({ range: null, why: null })
  })
})

describe("words around the chart", () => {
  const trend = (points: TrendPoint[]): Trend => ({ test_id: "t", test_name: "Synthetic test", plot_unit: "mg/dL", order: "oldest_first", points, notice: "",
    plotted_count: points.length, excluded_count: 0, trend_assessment: null, trend_assessment_status: "" })
  it("description, caption and table name the same range and the same places", () => {
    const x = r(null, "130", true, false)
    render(<HistoricalTrendChart trend={trend([point("98", "< 130", x, "within_reference_range"), point("130", "< 130", x, "above_reference_range")])} />)
    const label = screen.getByRole("img").getAttribute("aria-label")!
    expect(label).toContain("1 within, 1 above"); expect(label).toContain("below 130 mg/dL"); expect(label).toContain("130 mg/dL itself is not inside it")
    expect(document.querySelector("figcaption")!.textContent).toContain(label)
    expect([...document.querySelectorAll("tbody tr")].map((t) => t.children[3].textContent)).toEqual(["Within", "Above"])
  })
  it("never says that being inside a printed range shows good health", () => {
    render(<HistoricalTrendChart trend={trend([point("98", "< 130", r(null, "130"), "within_reference_range")])} />)
    const text = document.querySelector("figure")!.textContent!
    expect(text).toContain("does not by itself mean good health")
    expect(text).not.toMatch(/\b(normal|healthy|good result)\b/i)
  })
  it("readings without printed ranges have no range column", () => {
    const { range_comparison: _a, range_used: _b, range_in_other_unit: _c, ...p } = point("70", null, null, "")
    render(<HistoricalTrendChart trend={trend([p])} />)
    expect(document.querySelector("figure")!.textContent).not.toContain("Compared with that range")
    expect(document.querySelector("figcaption")!.textContent).not.toContain("good health")
  })
})
