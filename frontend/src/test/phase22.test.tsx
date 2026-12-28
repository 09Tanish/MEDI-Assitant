// Phase 22: patient experience. All records here are SYNTHETIC.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { ErrorBoundary } from "@/components/ErrorBoundary"
import { ComparisonTable, type Comparison } from "@/components/health/ReportCompare"
import { InputReadiness } from "@/components/health/InputReadiness"
import { DICTIONARIES, I18nProvider, allowedLanguages, useI18n } from "@/lib/i18n"
import { excludedText } from "@/components/health/status"
import { filterTrend } from "@/lib/trends"
import type { ReportSummary, SummaryObservation, Trend } from "@/lib/health"
import { BodyPage } from "@/pages/BodyPage"
import { CareList, type CareItem } from "@/pages/CarePlanPage"
import { Le8Readiness, type Le8 } from "@/pages/HeartPage"
import { LatestReportView } from "@/pages/OverviewPage"
import { WorkspacePage } from "@/pages/WorkspacePage"
import { TooltipProvider } from "@/components/ui/tooltip"

const wrap = (el: React.ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
  <TooltipProvider>{el}</TooltipProvider></QueryClientProvider>)
const root = (attrs: Record<string, string>) => {
  document.getElementById("root")?.remove()
  const r = document.createElement("div"); r.id = "root"; Object.assign(r.dataset, attrs); document.body.appendChild(r)
}
beforeEach(() => localStorage.clear())
afterEach(() => { cleanup(); vi.unstubAllGlobals(); document.getElementById("root")?.remove() })

const obs = (id: string, name: string, comparison: SummaryObservation["comparison"], over = {}): SummaryObservation => ({
  observation_id: id, name, name_on_report: name, test_id: null, value: "1", comparator: null, unit: "g/dL", reported_range: "2 - 3",
  range_used: null, comparison, comparison_reason: null, printed_flag: null, printed_flag_text: null, lab_critical: false,
  sample_date: "2026-01-01", previous_compatible: null, limitations: [], ...over })

describe("Home latest report", () => {
  it("names each result and marks a low one as below, never as above", () => {
    const d = { summary_version: "t", report: { id: "r", status: "confirmed", lab_name: "Lab", sample_date: "2026-01-01", confirmed_at: null, created_at: "", source: "" },
      totals: { within: 0, below: 1, above: 0, outside_expected: 0, unavailable: 0, observations: 1, compared: 1 }, distribution: [],
      lab_flagged: ["id-1"], lab_critical: [], outside_range: ["id-1"], comparison_unavailable: [], missing_information: [], repeated_tests: [],
      discussion_points: [], observations: [obs("id-1", "Haemoglobin", "below", { printed_flag: "L" })], notice: "", method: "" } as unknown as ReportSummary
    const { container } = render(<LatestReportView d={d} />)
    const name = screen.getByRole("button", { name: /Haemoglobin/ })
    expect(name).toHaveTextContent("↓")
    expect(name).toHaveTextContent("below the printed range")
    expect(name).not.toHaveTextContent("above")
    expect(screen.getByText(/Flags printed by the laboratory: Haemoglobin \(L\)/)).toBeInTheDocument()
    fireEvent.click(name)
    expect(screen.getByText("Below the printed range")).toBeInTheDocument()
    expect(container.textContent).not.toContain("id-1")
  })
})

const pt = (d: string | null, report: string, plotted = true) => ({ observation_id: `${d}${report}`, report_id: report, sample_date: d, value_as_reported: "1",
  comparator: null, unit_as_reported: "mg/dL", reported_range: null, plotted, plot_value: plotted ? "1" : null, change_from_previous: null, excluded_reason: null })
const trend: Trend = { test_id: "t", test_name: "T", plot_unit: "mg/dL", order: "oldest_first", notice: "", trend_assessment: null, trend_assessment_status: "",
  plotted_count: 2, excluded_count: 1, points: [pt("2024-01-01", "a"), pt("2026-01-01", "b"), pt(null, "b", false)] }

describe("exclusion reasons", () => {
  it("never shows a code", () => {
    expect(excludedText("method_not_recorded:assay")).toMatch(/does not say which test method/)
    for (const c of ["method_differs:specimen", "method_differs_no_majority:assay", "something_new", null]) expect(excludedText(c)).not.toMatch(/_/)
  })
})

describe("trend filters", () => {
  const now = new Date("2026-01-10T00:00:00Z")
  it("filters by period and report and recounts", () => {
    expect(filterTrend(trend, "30", null, now).points.map((p) => p.sample_date)).toEqual(["2026-01-01"])
    expect(filterTrend(trend, "all", new Set(["b"]), now)).toMatchObject({ plotted_count: 1, excluded_count: 1 })
    expect(filterTrend(trend, "7", null, now).points).toEqual([])
  })
})

describe("report comparison", () => {
  const side = { observation_id: "o", value: "100", comparator: null, unit: "mg/dL", reported_range: "< 100", printed_flag_text: null, lab_critical: false, comparison: "within" as const }
  const c = (over = {}): Comparison => ({ first: { id: "a", lab_name: "A", sample_date: "2025-01-01" }, second: { id: "b", lab_name: "B", sample_date: "2026-01-01" },
    compared: 1, total: 2, notice: "Arithmetic only.", lab_critical: [], rows: [
      { key: "x", name: "LDL", first: side, second: { ...side, value: "110" }, not_compared_reason: null, ranges_differ: true,
        change: { delta: "10", unit: "mg/dL", percent: { value: "10.0", reason: null } } },
      { key: "y", name: "TSH", first: null, second: side, not_compared_reason: "only_in_one_report", ranges_differ: false, change: null }], ...over })
  it("shows change without judgement and says why a pair is not compared", () => {
    const { container } = render(<ComparisonTable d={c()} />)
    expect(screen.getByText("+10 mg/dL")).toBeInTheDocument()
    expect(screen.getByText("+10.0%")).toBeInTheDocument()
    expect(screen.getByText("Only in one of the two reports")).toBeInTheDocument()
    expect(screen.getByText(/printed different ranges/)).toBeInTheDocument()
    expect(container.textContent).not.toMatch(/improv|worse|deteriorat/i)
  })
  it("keeps a laboratory critical notice first", () => {
    render(<ComparisonTable d={c({ lab_critical: [{ report_id: "b", name: "Potassium", value: "7", unit: "mmol/L", sample_date: null }] })} />)
    expect(screen.getByRole("alert")).toHaveTextContent(/Potassium 7 mmol\/L.*112/)
  })
})

describe("body explorer", () => {
  const systems = { notice: "It is not a picture of your body.", review_note: "Pending.", systems: [
    { id: "heart", name: "Heart and blood vessels", system: "Cardiovascular system", map_region: "heart" }, { id: "liver", name: "Liver", system: "Digestive system", map_region: "liver" }] }
  const detail = (id: string) => ({ id, name: id === "heart" ? "Heart and blood vessels" : "Liver", system: "", function_status: id === "heart" ? "available" : "no_eligible_source",
    function: id === "heart" ? [{ quote: "Your heart pumps blood.", source: { title: "Heart", organization: "NHLBI", url: "https://example.org", review_status: "pending_review", publication_date: null, license: null } }] : [],
    conditions: [{ condition_id: "x", name: "coronary heart disease", sources: 2, prevention_sections: 1 }], lab_tests: [], measurements: [], illustrations: ["heart"], anatomy: null, vita_questions: ["What does the heart do?"] })
  it("is usable from a list, quotes with its source, and says when nothing is available", async () => {
    root({ illustrations: "off" })
    const f = vi.fn(async (u: string) => new Response(JSON.stringify(u.endsWith("body-systems") ? systems : detail(u.split("/").pop()!))))
    vi.stubGlobal("fetch", f)
    const { container } = wrap(<BodyPage user={null} />)
    expect(await screen.findByText("Your heart pumps blood.")).toBeInTheDocument()
    expect(screen.getByText(/Not yet reviewed by a clinician/)).toBeInTheDocument()
    expect(container.querySelector("img[src*='heart']")).toBeNull() // unreviewed illustration stays hidden
    const btn = screen.getByRole("button", { name: "Liver" })
    expect(btn).toHaveAttribute("aria-pressed", "false")
    fireEvent.click(btn)
    expect(await screen.findByText(/No reviewed source is available/)).toBeInTheDocument()
    expect(btn).toHaveAttribute("aria-pressed", "true")
    expect(f.mock.calls.every(([u]) => String(u).startsWith("/api/v1/experience/body-systems"))).toBe(true) // reads no record
  })
})

describe("Life's Essential 8 inputs", () => {
  it("shows no score and says the questionnaire is not collected", () => {
    const d: Le8 = { name: "LE8", notice: "No points are calculated.", recorded: 1, metric_count: 8, indian_applicability: "Not validated.", blocked_by: ["No approval."],
      metrics: [{ metric: "diet", label: "Diet", status: "not_collected", inputs: [{ key: "q", label: "Diet questionnaire", status: "not_collected", date: null, reasons: [], explanation: "Not adapted for Indian diets" }] }] }
    const { container } = render(<Le8Readiness d={d} />)
    expect(screen.getByText("No score is available")).toBeInTheDocument()
    expect(screen.getByText("Not collected by PreventVital")).toBeInTheDocument()
    expect(container.textContent).not.toMatch(/\d+\s*(\/|out of)\s*(8|100)|\d%/)
    expect(screen.queryByRole("meter") ?? screen.queryByRole("progressbar")).toBeNull()
  })
})

describe("input readiness", () => {
  it("describes records, not health", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ laboratory: { status: "ok", unconfirmed: 2, readiness: {
      vital_score: { considered: 5, eligible: 4, excluded_by_reason: { unit_unknown: 1 } } } } }))))
    wrap(<InputReadiness op="vital_score" tool="the Vital Score" />)
    expect(await screen.findByText("4 of 5")).toBeInTheDocument()
    expect(screen.getByText(/describes your records, not your health/)).toBeInTheDocument()
  })
})

describe("care list", () => {
  const item: CareItem = { id: "1", kind: "appointment", status: "planned", due_at: "2026-02-01T10:00:00Z", title: "Eye check", place: null, notes: "<b>x</b>", past_due: true }
  it("uses words for a passed date, asks before deleting, and shows notes as text", () => {
    const del = vi.fn()
    const { container } = render(<CareList items={[item]} onStatus={() => {}} onDelete={del} busy={false} />)
    expect(screen.getByText(/date has passed/)).toBeInTheDocument()
    expect(container.querySelector("b")).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "Delete: Eye check" }))
    expect(del).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole("button", { name: "Delete for good: Eye check" }))
    expect(del).toHaveBeenCalledWith(item)
  })
})

describe("staff workspace", () => {
  it("does not request staff data for a patient", async () => {
    const f = vi.fn(async () => new Response("{}")); vi.stubGlobal("fetch", f)
    wrap(<WorkspacePage user={{ id: "u", email: "p@example.org", roles: ["user"] } as never} />)
    expect(screen.getByText(/does not have access/)).toBeInTheDocument()
    await waitFor(() => expect(f).not.toHaveBeenCalled())
  })
})

describe("interface language", () => {
  const Probe = () => { const { lang, setLang, t } = useI18n(); return <button onClick={() => setLang("hi")}>{lang}:{t("nav.labs")}</button> }
  it("offers English only unless the server allows drafts, even with a stored choice", () => {
    localStorage.setItem("pv-ui-language", "hi")
    root({})
    expect(allowedLanguages()).toEqual(["en"])
    render(<I18nProvider><Probe /></I18nProvider>)
    expect(screen.getByRole("button")).toHaveTextContent("en:My Reports")
  })
  it("switches when allowed, and every dictionary is complete", () => {
    root({ uiLanguages: "en,hi,te" })
    render(<I18nProvider><Probe /></I18nProvider>)
    fireEvent.click(screen.getByRole("button"))
    expect(screen.getByRole("button")).toHaveTextContent("hi:मेरी रिपोर्ट")
    const keys = Object.keys(DICTIONARIES.en).sort()
    for (const l of ["hi", "te"] as const) {
      expect(Object.keys(DICTIONARIES[l]).sort()).toEqual(keys)
      expect(Object.values(DICTIONARIES[l]).every((v) => v.trim())).toBe(true)
    }
  })
})

describe("error boundary", () => {
  it("keeps the emergency number and hides the error text", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {})
    const Boom = () => { throw new Error("secret value 42") }
    const { container } = render(<ErrorBoundary><Boom /></ErrorBoundary>)
    expect(screen.getByRole("link", { name: "112" })).toHaveAttribute("href", "tel:112")
    expect(container.textContent).not.toContain("secret")
    spy.mockRestore()
  })
})
