// Phase 21 source verification: highlights are positioned from provenance boxes as percentages of the page, uncertain
// fields carry an icon AND text, nothing is preselected, "Matches report" sends exactly one field, and the progress
// count only counts fields that must be checked.
import { afterEach, describe, expect, it, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { DocumentFindings, SourcePage, VerifyFields, verificationProgress } from "@/components/labs/SourceVerification"
import type { DocumentAnalysis, Provenance, ReviewObservation } from "@/lib/health"

const prov = (over: Partial<Provenance> = {}): Provenance => ({
  page: 1, bbox: [59.5, 84.2, 297.5, 101.0], coordinate_space: "pdf_points", page_size: [595, 842],
  cells: { name: { text: "Haemoglobin", bbox: [59.5, 84.2, 150, 101] }, result: { text: "13.4", bbox: [200, 84.2, 230, 101] } },
  route: "ocr", engine: "tesseract", association: "header_columns", identity: { class: "exact" },
  range_structure: null, method: null, specimen: null, confidence: { components: {}, calibrated: false },
  uncertain_fields: ["unit", "value"], open_uncertain_fields: ["unit", "value"], verified_fields: [],
  required_fields: ["value"], open_required_fields: ["value"], quarantined: false, ...over,
})
const ob = (over: Partial<ReviewObservation> = {}): ReviewObservation => ({
  id: "o1", status: "pending", source_page: 1, confidence: 0.7,
  raw: { printed_name: "Haemoglobin", value_text: "13.4", unit_text: "g/dL", reference_range_text: "13 - 17",
    flag_text: null, source_text: "Haemoglobin 13.4 g/dL 13 - 17" },
  corrections: {}, effective: { test_id: "hemoglobin", test_name: "Haemoglobin", value: "13.4", unit: "g/dL",
    comparator: null, printed_flag: null, reference_range: { text: "13 - 17" } },
  warnings: [], blocking_warnings: ["needs_verification"], provenance: prov(), ...over,
})

function wrap(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>)
}

describe("SourceVerification", () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })

  it("draws the row and uncertain cells as page percentages from an authorised URL", () => {
    wrap(<SourcePage reportId="r1" o={ob()} />)
    const img = screen.getByRole("img", { name: "Page 1 of your report" })
    expect(img.getAttribute("src")).toBe("/api/v1/labs/reports/r1/pages/1/image")
    const row = screen.getByTestId("hl-row")
    expect(row.style.left).toBe(`${(59.5 / 595) * 100}%`)
    expect(row.style.width).toBe(`${((297.5 - 59.5) / 595) * 100}%`)
    // value is open -> the result cell is outlined; the unit cell has no box, so nothing is drawn for it
    expect(screen.getAllByTestId("hl-field")).toHaveLength(1)
  })

  it("says when no position was recorded instead of guessing one", () => {
    wrap(<SourcePage reportId="r1" o={ob({ provenance: prov({ bbox: null, page_size: null }) })} />)
    expect(screen.getByText(/No position was recorded/)).toBeInTheDocument()
    expect(screen.queryByTestId("hl-row")).toBeNull()
  })

  it("marks fields with icon and text, preselects nothing, and verifies one field per click", async () => {
    const calls: { url: string; init?: RequestInit }[] = []
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, init })
      return new Response(JSON.stringify(url.includes("/auth/csrf") ? { csrf_token: "t" } : { ok: true }), { status: 200 })
    }))
    wrap(<VerifyFields reportId="r1" o={ob()} editable onCorrect={() => {}} />)
    // UX-03: every highlighted field has to be checked, mandatory in the extraction or not
    expect(screen.getAllByText("Must check")).toHaveLength(2)
    expect(screen.getAllByText(": must be checked before confirming")).toHaveLength(2)
    expect(screen.queryByText("Matches report", { selector: "span" })).toBeNull()   // nothing pre-verified
    expect(calls).toHaveLength(0)
    fireEvent.click(screen.getByRole("button", { name: "Matches report: Value" }))
    await waitFor(() => expect(calls.some((c) => c.init?.method === "PATCH")).toBe(true))
    const patch = calls.find((c) => c.init?.method === "PATCH")!
    expect(patch.url).toBe("/api/v1/labs/reports/r1/observations/o1")
    expect(JSON.parse(String(patch.init!.body))).toEqual({ verified_fields: ["value"] })
  })

  it("shows the value as read next to the user's correction", () => {
    wrap(<VerifyFields reportId="r1" editable onCorrect={() => {}} o={ob({ corrections: { value: "13.9" },
      provenance: prov({ open_uncertain_fields: ["unit"], open_required_fields: [] }) })} />)
    expect(screen.getByText("Read as: 13.4")).toBeInTheDocument()
    expect(screen.getByText("Your correction: 13.9")).toBeInTheDocument()
    expect(screen.getByText("Corrected")).toBeInTheDocument()
  })

  it("counts the included unsure results and which of them are still open", () => {
    const done = ob({ id: "o2", blocking_warnings: [], unsure_fields: [] })
    const sure = ob({ id: "o4", blocking_warnings: [], provenance: prov({ uncertain_fields: [], open_uncertain_fields: [] }) })
    const setAside = ob({ id: "o3" })
    expect(verificationProgress([ob(), done, sure, setAside], new Set(["o3"]))).toEqual({ total: 2, open: 1, done: 1 })
  })

  it("explains photo quality and quarantined pages in words", () => {
    const doc: DocumentAnalysis = { class: "mobile_photograph", coordinate_space: "image_pixels_after_exif_orientation",
      pages: [{ page: 1, route: "ocr", size: [1000, 1400], quality_issues: ["glare"], retake_recommended: true,
        quality_messages: ["Part of the photo is washed out by glare."], preprocessing: [] }],
      page_findings: [], quarantined_pages: [2], fasting: null, collection_time: null }
    wrap(<DocumentFindings doc={doc} />)
    expect(screen.getByText("Phone photo")).toBeInTheDocument()
    expect(screen.getByText("Part of the photo is washed out by glare.")).toBeInTheDocument()
    expect(screen.getByText(/take the photo again/)).toBeInTheDocument()
    expect(screen.getByText(/may belong to a different/)).toBeInTheDocument()
  })
})

describe("DocumentIntelligenceResearch", () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })
  const cellOf = (n: number | null) => ({ count: n, suppressed: n === null })
  const op = { note: "Aggregate counts from this deployment.", small_count_threshold: 5,
    reports_by_status: { review_required: cellOf(12) }, reports_by_document_class: { mobile_photograph: cellOf(null) },
    failures_by_code: {}, observations: cellOf(40), observations_with_provenance: cellOf(40),
    observations_by_route: { native_text: cellOf(40) }, observations_with_mandatory_checks: cellOf(null),
    observations_with_user_verified_fields: cellOf(0) }

  it("keeps synthetic and operational figures apart and never prints suppressed counts", async () => {
    const { DocumentIntelligenceResearch } = await import("@/components/labs/DocumentIntelligenceResearch")
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ synthetic: { status: "not_measured" }, operational: op }))))
    wrap(<DocumentIntelligenceResearch />)
    expect(await screen.findByText("Synthetic benchmark (generated reports)")).toBeInTheDocument()
    expect(screen.getByText("Not measured.")).toBeInTheDocument()
    expect(screen.getByText("This deployment (operational counts)")).toBeInTheDocument()
    expect(screen.getAllByText("fewer than 5").length).toBe(2)
  })

  it("formats measured metrics with their confidence interval", async () => {
    const { fmtMetric } = await import("@/components/labs/DocumentIntelligenceResearch")
    expect(fmtMetric({ value: 0.9, ci_low: 0.85, ci_high: 0.94, n: 300 })).toBe("0.900 (95% CI 0.850–0.940), n=300")
    expect(fmtMetric(null)).toBe("not measured")
  })
})
