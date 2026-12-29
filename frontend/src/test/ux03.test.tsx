// UX-03: unsure results first and no saving while one is open; set aside; progress; result cards by topic with the
// "outside the printed range" filter; a repeated upload is not shown as a second value. All data is invented.
import { afterEach, describe, expect, it, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { CheckReport } from "@/components/labs/CheckReport"
import { ResultsByTopic, byTopic } from "@/components/labs/ResultsByTopic"
import { LaboratoryHistoryMatrix } from "@/components/health/LaboratoryHistoryMatrix"
import type { ConfirmedObservation, LabReport, ReportSummary, ReviewObservation, SummaryObservation } from "@/lib/health"

function wrap(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>)
}
const answer = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
const report = { id: "r1", status: "review_required", created_at: "2026-03-12", confirmed_at: null, observation_count: 2,
  error_message: null, metadata: { effective: { sample_date: "2026-03-12" }, extracted: null, corrections: {} } } as LabReport
const read = (id: string, name: string, over: Partial<ReviewObservation> = {}): ReviewObservation => ({
  id, status: "pending", source_page: 1, confidence: 0.9,
  raw: { printed_name: name, value_text: "5", unit_text: "g/L", reference_range_text: "1 - 9", flag_text: null,
    source_text: `${name} 5 g/L 1 - 9` },
  corrections: {}, effective: { test_id: null, test_name: name, value: "5", unit: "g/L", comparator: null,
    printed_flag: null, reference_range: { text: "1 - 9" } },
  warnings: [], blocking_warnings: [], provenance: null, unsure_fields: [], ...over,
})

describe("CheckReport", () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })
  const serve = (observations: ReviewObservation[]) => vi.stubGlobal("fetch", vi.fn(async (url: string) =>
    answer(url.endsWith("/observations") ? { observations } : { tests: [] })))

  it("puts unsure results first with their line, and offers no saving while one is open", async () => {
    serve([read("a", "Alpha"), read("b", "Beta", { unsure_fields: ["value"] })])
    wrap(<CheckReport report={report} onChanged={() => {}} />)
    const list = await screen.findByRole("list", { name: "Results read from the report" })
    expect(within(list).getAllByRole("listitem").filter((li) => li.id).map((li) => li.getAttribute("aria-label")))
      .toEqual(["Beta", "Alpha"])
    expect(screen.getByText("Line on page 1: Beta 5 g/L 1 - 9")).toBeInTheDocument()
    expect(screen.getByTestId("verify-progress")).toHaveTextContent("0 of 1 unsure results checked")
    expect(screen.queryByRole("button", { name: /Confirm and save/ })).toBeNull()
    // setting the unsure result aside is one way to finish; it can be brought back
    fireEvent.click(screen.getByRole("button", { name: "Set aside: Beta" }))
    expect(screen.getByRole("button", { name: "Confirm and save 1 results" })).toBeEnabled()
    fireEvent.click(screen.getByRole("button", { name: "Bring back: Beta" }))
    expect(screen.queryByRole("button", { name: /Confirm and save/ })).toBeNull()
  })

  it("allows saving once every unsure result has been checked", async () => {
    serve([read("b", "Beta", { corrections: { verified_fields: ["value"] } })])
    wrap(<CheckReport report={report} onChanged={() => {}} />)
    await waitFor(() => expect(screen.getByTestId("verify-progress")).toHaveTextContent("1 of 1 unsure results checked"))
    expect(screen.getByRole("button", { name: "Confirm and save 1 results" })).toBeInTheDocument()
  })
})

const result = (id: string, name: string, test: string | null, comparison: SummaryObservation["comparison"]) => ({
  observation_id: id, name, name_on_report: name, test_id: test, value: "5", comparator: null, unit: "g/L",
  reported_range: comparison === "unavailable" ? null : "1 - 4", range_used: null, comparison, comparison_reason: null,
  printed_flag: null, printed_flag_text: null, lab_critical: false, sample_date: "2026-03-12", previous_compatible: null,
  limitations: [],
}) as SummaryObservation
const summary = { report: { lab_name: "Invented Lab" }, discussion_points: [], observations: [
  result("a", "Alpha", "alt", "above"), result("b", "Beta", null, "within"), result("c", "Gamma", null, "unavailable"),
] } as unknown as ReportSummary

describe("results by topic", () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })

  it("groups by the stored topics and puts the rest under other results", () => {
    expect(byTopic(summary.observations, [{ name: "Liver", lab_tests: ["alt"] }]).map(([n, l]) => [n, l.length]))
      .toEqual([["Liver", 1], ["Other results", 2]])
  })

  it("filters to outside the printed range and says what could not be compared", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => answer(url.endsWith("body-systems")
      ? { systems: [{ name: "Liver", lab_tests: ["alt"] }] } : { observations: [] })))
    wrap(<ResultsByTopic s={summary} report={report} />)
    expect(await screen.findByRole("heading", { name: "Liver" })).toBeInTheDocument()
    const filter = screen.getByRole("button", { name: "Outside the printed range (1)" })
    fireEvent.click(filter)
    expect(filter).toHaveAttribute("aria-pressed", "true")
    expect(screen.queryByRole("heading", { name: "Beta" })).toBeNull()
    expect(screen.getByRole("status")).toHaveTextContent("1 could not be compared with a printed range and are not in this filter")
  })
})

describe("LaboratoryHistoryMatrix", () => {
  afterEach(cleanup)
  it("does not show the same file's result twice", () => {
    const row = (id: string, counted: boolean) => ({ observation_id: id, report_id: id, test_id: "alt", test_name: "ALT",
      value: "31", comparator: null, unit: "U/L", sample_date: "2026-03-12", counted }) as ConfirmedObservation
    render(<LaboratoryHistoryMatrix observations={[row("a", true), row("b", false)]} />)
    expect(screen.getAllByText("31 U/L")).toHaveLength(1)
    expect(screen.getByText(/counted once and not shown again. Nothing was deleted/)).toBeInTheDocument()
  })
})
