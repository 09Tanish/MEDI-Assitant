import { afterEach, describe, expect, it, vi } from "vitest"
import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { BUCKET, StatusBadge, stateToBucket, rangeText, fmtDate, fmtValue } from "@/components/health/status"
import { AccessibleChartTable } from "@/components/health/AccessibleChartTable"
import { ConsentGate } from "@/components/page"
import { PrefsProvider } from "@/lib/prefs"

function wrap(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={qc}><PrefsProvider>{ui}</PrefsProvider></QueryClientProvider>)
}

describe("status vocabulary (§20)", () => {
  it("never relies on colour alone and has one style for every out-of-range direction", () => {
    for (const b of Object.keys(BUCKET) as (keyof typeof BUCKET)[]) {
      const { container, unmount } = render(<StatusBadge bucket={b} />)
      expect(container.textContent).toBe(BUCKET[b].label)
      expect(container.querySelector("svg")).not.toBeNull()
      unmount()
    }
    expect(BUCKET.above.tone).toBe(BUCKET.below.tone)
    expect(BUCKET.within.label).toMatch(/printed range/)
    expect(BUCKET.unavailable.tone).toBe("missing")
  })
  it("reserves critical styling for the laboratory's own flag", () => {
    render(<StatusBadge bucket="within" critical />)
    expect(screen.getByText("Lab marked critical")).toBeInTheDocument()
  })
  it("maps engine states and treats unknown states as not compared", () => {
    expect(stateToBucket("within_reference_range")).toBe("within")
    expect(stateToBucket("above_reference_range")).toBe("above")
    expect(stateToBucket("below_reference_range")).toBe("below")
    expect(stateToBucket("outside_reference_range")).toBe("outside_expected")
    expect(stateToBucket("something_new")).toBe("unavailable")
  })
  it("describes one-sided and inclusive/exclusive ranges in words", () => {
    expect(rangeText({ low: null, high: "200", low_inclusive: true, high_inclusive: false })).toBe("below 200")
    expect(rangeText({ low: null, high: "200", low_inclusive: true, high_inclusive: true })).toBe("at most 200")
    expect(rangeText({ low: "40", high: null, low_inclusive: false, high_inclusive: true })).toBe("above 40")
    expect(rangeText({ low: "40", high: null, low_inclusive: true, high_inclusive: true })).toBe("at least 40")
    expect(rangeText(null)).toBe("No usable range")
  })
  it("keeps censored results and missing values explicit", () => {
    expect(fmtValue("0.5", "<", "mg/L")).toBe("<0.5 mg/L")
    expect(fmtValue("10", ">=", null)).toBe("≥10")
    expect(fmtValue(null)).toBe("Not recorded")
    expect(fmtDate(null)).toBe("Date not recorded")
    expect(fmtDate("2026-01-31")).toMatch(/31/)
  })
})

describe("AccessibleChartTable (§21)", () => {
  afterEach(() => localStorage.clear())
  it("offers the same numbers as a table, hidden in Simple view until asked", () => {
    wrap(<AccessibleChartTable caption="Glucose results" summary="2 results" columns={["Date", "Value"]}
      rows={[["1 Jan 2026", "90 mg/dL"], ["1 Feb 2026", "95 mg/dL"]]}><div>chart</div></AccessibleChartTable>)
    const toggle = screen.getByRole("button", { name: "Show as a table" })
    expect(toggle).toHaveAttribute("aria-expanded", "false")
    expect(screen.getByRole("img", { name: "2 results" })).toBeInTheDocument()
    fireEvent.click(toggle)
    expect(screen.getByRole("table", { name: "Glucose results" })).toBeVisible()
    expect(screen.getAllByRole("rowheader").map((c) => c.textContent)).toEqual(["1 Jan 2026", "1 Feb 2026"])
  })
})

describe("ConsentGate", () => {
  afterEach(() => vi.unstubAllGlobals())
  it("asks with nothing preselected and keeps the content hidden", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      const body = url.endsWith("/me/consents")
        ? { status: { health_data_storage: { granted: false, current_notice_version: "1" } } }
        : { purposes: [{ purpose: "health_data_storage", title: "Store my health data", notice: "n", notice_version: "1" }] }
      return new Response(JSON.stringify(body), { status: 200 })
    }))
    wrap(<ConsentGate need={["health_data_storage"]} what="your reports"><p>secret content</p></ConsentGate>)
    await waitFor(() => expect(screen.getByText("Store my health data")).toBeInTheDocument())
    expect(screen.getByRole("checkbox")).not.toBeChecked()
    expect(screen.getByRole("button", { name: "Give permission" })).toBeDisabled()
    expect(screen.queryByText("secret content")).toBeNull()
  })
  it("shows the content when the permission is already granted", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => new Response(JSON.stringify(url.endsWith("/me/consents")
      ? { status: { health_data_storage: { granted: true, current_notice_version: "1" } } } : { purposes: [] }))))
    wrap(<ConsentGate need={["health_data_storage"]} what="x"><p>secret content</p></ConsentGate>)
    expect(await screen.findByText("secret content")).toBeInTheDocument()
  })
})
