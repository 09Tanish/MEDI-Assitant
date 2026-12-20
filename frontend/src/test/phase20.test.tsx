// Phase 20 data-quality dashboard: renders the server's counts with denominators, says it is not a health score,
// submits review decisions and amendments with the required fields, and never puts a value in a URL.
import { afterEach, describe, expect, it, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { DataQualityDashboard, type Group, type Summary } from "@/components/DataQuality"

const summary: Summary = {
  notice: "Data quality describes how complete, consistent and confirmed your records are. It is not a health score.",
  unit_registry_version: "1.0.0", readiness_version: "dq-readiness-1.0.0",
  vitals: { status: "ok", total: 4, confirmed: 3, unconfirmed: 1, unconfirmed_device_readings: 1, by_provenance: {} },
  laboratory: {
    status: "ok", total_observations: 12, reports: 2, confirmed: 12, unconfirmed: 0, excluded_at_review: 0,
    needing_correction: 1, validation: { valid: 11, ambiguous: 1 }, validation_reasons: {},
    by_provenance: { patient_confirmed: 11, patient_corrected: 1 }, corrected_records: 1, amended_after_confirmation: 0,
    duplicate_groups: 5, duplicate_groups_needing_review: 5, conflict_groups: 1, conflict_groups_needing_review: 1,
    incompatible_histories: [{ test_id: "glucose_fasting", plot_unit: "mg/dL", plotted: 1,
      excluded: { unit_conversion_not_verified: 1 } }],
    readiness: { vital_score: { considered: 12, eligible: 9, excluded_by_reason: { duplicate_record: 1, conflicting_records: 2 } } },
    categories: {},
  },
} as unknown as Summary
const group: Group = { group_id: "a".repeat(64), kind: "conflict", test_id: "glucose_fasting", sample_date: "2026-03-12",
  reasons: ["value_differs"], review_status: "needs_review",
  allowed_decisions: ["distinct_measurements", "conflict_kept_with_exclusion"], observations: [
    { observation_id: "o1", report_id: "r1", value: "104", comparator: null, unit: "mg/dL", confirmed_at: null,
      used_in_calculations: false, exclusion_reason: "conflicting_records" },
    { observation_id: "o2", report_id: "r2", value: "140", comparator: null, unit: "mg/dL", confirmed_at: null,
      used_in_calculations: false, exclusion_reason: "conflicting_records" }] }
const obs = { observations: [{ observation_id: "o1", report_id: "r1", test_id: "glucose_fasting", test_name: "Fasting glucose",
  value: "104", comparator: null, unit: "mg/dL", sample_date: "2026-03-12", confirmation: "confirmed", version: 2,
  validation: { status: "valid", reasons: [] }, provenance: { primary: "patient_confirmed", verification: "x" } }] }

function server() {
  const calls: { url: string; init?: RequestInit }[] = []
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init })
    const body = url.endsWith("/summary") ? summary : url.endsWith("/review") ? { groups: [group] }
      : url.endsWith("/observations") ? obs : url.includes("/auth/csrf") ? { csrf_token: "t" } : { ok: true }
    return new Response(JSON.stringify(body), { status: init?.method === "POST" ? 201 : 200 })
  })
  vi.stubGlobal("fetch", fetchMock)
  return calls
}

function wrap() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={qc}><DataQualityDashboard /></QueryClientProvider>)
}

describe("DataQualityDashboard", () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })

  it("shows counts with denominators and says it is not a health score", async () => {
    server()
    wrap()
    expect(await screen.findByText("This is not a health score")).toBeInTheDocument()
    const counts = screen.getByRole("region", { name: "Laboratory record counts" })
    expect(within(counts).getAllByText(/of 12/, { selector: "span" })).toHaveLength(2)
    const ready = screen.getByRole("region", { name: "Readiness by feature" })
    expect(within(ready).getByText("9 (75%)")).toBeInTheDocument()
    expect(within(ready).getByText(/1 counted once \(duplicate\); 2 conflict not reviewed yet/)).toBeInTheDocument()
    expect(screen.getByText(/1 not plotted \(unit conversion not verified\)/)).toBeInTheDocument()
    expect(screen.getByText(/1 device\s+readings wait for your confirmation/)).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/healthy|unhealthy|good result|bad result/i)
  })

  it("submits a review decision with the kept value, by id only", async () => {
    const calls = server()
    wrap()
    const keepOne = await screen.findByLabelText("Keep one value, set the others aside")
    // no answer is preselected and nothing can be saved until the patient chooses
    expect(screen.getAllByRole("radio").every((r) => !(r as HTMLInputElement).checked)).toBe(true)
    expect(screen.getByRole("button", { name: "Save review" })).toBeDisabled()
    fireEvent.click(keepOne)
    fireEvent.change(screen.getByLabelText("Value to keep"), { target: { value: "o2" } })
    fireEvent.click(screen.getByRole("button", { name: "Save review" }))
    await waitFor(() => expect(calls.some((c) => c.init?.method === "POST")).toBe(true))
    const post = calls.find((c) => c.init?.method === "POST")!
    expect(post.url).toContain(`/data-quality/review/${"a".repeat(64)}/decision`)
    expect(JSON.parse(String(post.init!.body))).toMatchObject({ decision: "conflict_kept_with_exclusion", kept_observation_id: "o2" })
    expect(calls.every((c) => !c.url.includes("104") && !c.url.includes("140"))).toBe(true)
  })

  it("requires a reason and sends the expected version when correcting a result", async () => {
    const calls = server()
    wrap()
    await screen.findByText("This is not a health score")
    fireEvent.click(await screen.findByRole("button", { name: /Correct Fasting glucose/ }))
    const save = screen.getByRole("button", { name: "Save correction" })
    expect(save).toBeDisabled()
    fireEvent.change(screen.getByLabelText("Value"), { target: { value: "105" } })
    fireEvent.change(screen.getByLabelText(/Why are you correcting it/), { target: { value: "Typo" } })
    fireEvent.click(save)
    await waitFor(() => expect(calls.some((c) => c.url.includes("/amendments"))).toBe(true))
    const post = calls.find((c) => c.url.includes("/amendments"))!
    expect(JSON.parse(String(post.init!.body))).toEqual({ value: "105", reason: "Typo", expected_version: 2 })
  })

  it("returns keyboard focus to the Correct button when the form is cancelled (Phase 20B, WCAG 2.4.3)", async () => {
    server()
    wrap()
    const open = await screen.findByRole("button", { name: /Correct Fasting glucose/ })
    fireEvent.click(open)
    expect(open).toHaveAttribute("aria-expanded", "true")
    expect(open).toHaveAttribute("aria-controls", "dq-form-o1")
    expect(screen.getByRole("form", { name: "Correct Fasting glucose" })).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }))
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("button", { name: /Correct Fasting glucose/ })))
    expect(screen.queryByRole("form", { name: "Correct Fasting glucose" })).toBeNull()
  })

  it("explains when laboratory consent is missing instead of showing empty counts", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ ...summary, laboratory: { status: "not_authorized",
      missing: "Not available: the required consent or permission is missing." } }), { status: 200 })))
    wrap()
    expect(await screen.findByText("Laboratory records are not available")).toBeInTheDocument()
  })
})
