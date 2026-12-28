// UX-04: the test My Trends opens with, the device preference (test ids only), the named left-out values and the
// timeline with its gaps. All data is invented.
import { afterEach, describe, expect, it, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, render, screen } from "@testing-library/react"
import { LeftOut } from "@/components/health/LeftOut"
import { Timeline, entries, gapText, type Appointment, type Reading } from "@/components/health/Timeline"
import { lastTest, openingTest, pinnedTests, rememberTest, savePinned } from "@/lib/trendPrefs"
import type { LabReport, Trend } from "@/lib/health"

const tests = [{ test_id: "alt", comparable: 1 }, { test_id: "hba1c", comparable: 4 }, { test_id: "tsh", comparable: 4 }]
const report = { id: "r1", status: "confirmed", sample_date: "2026-01-10", lab_name: "Invented Lab",
  created_at: "2026-01-12T10:00:00+00:00", observation_count: 2 } as LabReport
const reading: Reading = { id: "v1", label: "Blood pressure", measured_at: "2026-06-10T12:00:00+00:00",
  entered: { systolic: { value: "130", unit: "mmHg" }, diastolic: { value: "84", unit: "mmHg" } },
  provenance: { confirmation: "user_confirmed" } }
const visit: Appointment = { id: "c1", kind: "appointment", status: "planned", due_at: "2026-06-20T12:00:00+00:00",
  title: "Invented visit", place: null }

afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear() })

describe("opening test", () => {
  it("is the one last chosen, otherwise the one with the most comparable values", () => {
    expect(openingTest(tests, null)).toBe("hba1c")
    expect(openingTest(tests, "alt")).toBe("alt")
    expect(openingTest(tests, "gone")).toBe("hba1c")
    expect(openingTest([], null)).toBeNull()
  })

  it("keeps test ids only on the device", () => {
    rememberTest("alt"); savePinned(["hba1c", "tsh"])
    expect([lastTest(), pinnedTests()]).toEqual(["alt", ["hba1c", "tsh"]])
    localStorage.setItem("pv-trend-test", "a value 5.4")
    expect(lastTest()).toBeNull()
  })
})

describe("LeftOut", () => {
  it("names every left-out value with the reason", () => {
    const trend = { test_name: "ALT", points: [
      { observation_id: "a", plotted: true },
      { observation_id: "b", plotted: false, value_as_reported: "0.5", comparator: "<", unit_as_reported: "U/L",
        sample_date: "2026-03-12", excluded_reason: "censored_value" }] } as unknown as Trend
    render(<LeftOut trend={trend} uncatalogued={[]} />)
    expect(screen.getAllByRole("listitem")).toHaveLength(1)
    expect(screen.getByText(/ALT: <0.5 U\/L/)).toBeInTheDocument()
    expect(screen.getByText(/Reported as a limit/)).toBeInTheDocument()
  })
})

describe("Timeline", () => {
  it("orders reports, readings and appointments by time and words the gaps", () => {
    expect(entries([report], [reading, { ...reading, id: "v2" }], [visit, { ...visit, id: "c2", kind: "reminder" }])
      .map((e) => [e.kind, e.day, e.title])).toEqual([
      ["appointment", "2026-06-20", "Invented visit"], ["readings", "2026-06-10", "2 readings"],
      ["report", "2026-01-10", "Invented Lab"]])
    expect(gapText("2026-06-10", "2026-01-10")).toBe("No entry for 4 months")
    expect(gapText("2026-06-20", "2026-06-10")).toBeNull()
  })

  it("reads only the lists that are permitted and names the others", async () => {
    const calls: string[] = []
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      calls.push(url)
      const body = url.endsWith("/me/consents")
        ? { status: { health_data_storage: { granted: true }, lab_report_processing: { granted: true } } }
        : { reports: [report] }
      return new Response(JSON.stringify(body), { status: 200 })
    }))
    render(<QueryClientProvider client={new QueryClient()}><Timeline /></QueryClientProvider>)
    expect(await screen.findByText("Not shown: readings, appointments")).toBeInTheDocument()
    expect(await screen.findByText("Invented Lab")).toBeInTheDocument()
    expect(calls.some((u) => u.includes("/health/vitals") || u.includes("/experience/care"))).toBe(false)
  })
})
