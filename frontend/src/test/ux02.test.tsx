// UX-02: Home, My Data, Health Profile, Data Quality and the switched-off tools. All records here are SYNTHETIC.
import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { App } from "@/App"
import { TooltipProvider } from "@/components/ui/tooltip"
import { resetCsrf } from "@/lib/api"
import { ageText } from "@/pages/HealthProfilePage"

type Reply = { status?: number; body: unknown }
let sent: { method: string; path: string; body?: Record<string, unknown> }[] = []
const user = { id: "1", email: "a@example.test", roles: ["patient"] }
const ok = (body: unknown): Reply => ({ status: 200, body })
const no = (code: string, status = 403): Reply => ({ status, body: { code, error: code } })

type Routes = Record<string, Reply | ((body: Record<string, unknown>) => Reply)>
function serve(routes: Routes) {
  sent = []
  resetCsrf()
  const all: Routes = { "GET /auth/me": ok({ signed_in: true, user }), "GET /auth/csrf": ok({ csrf_token: "t" }), ...routes }
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? "GET", path = url.replace("/api/v1", "")
    const body = init.body ? JSON.parse(String(init.body)) : undefined
    sent.push({ method, path, body })
    const r = all[`${method} ${path}`]
    const a = typeof r === "function" ? r(body) : r ?? no("not_found", 404)
    return new Response(JSON.stringify(a.body), { status: a.status ?? 200, headers: { "Content-Type": "application/json" } })
  }))
}
const open = (page: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
  <TooltipProvider><App page={page} /></TooltipProvider></QueryClientProvider>)
const press = (name: string | RegExp) => fireEvent.click(screen.getByRole("button", { name }))
const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const states = () => [...document.querySelectorAll("main div[data-state]")].map((e) => e.getAttribute("data-state"))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const summary = { report: { id: "r1", lab_name: "Synthetic Lab", sample_date: "2026-01-01" }, lab_flagged: [], lab_critical: ["o2"], missing_information: [],
  observations: [["o1", "Haemoglobin", "within"], ["o2", "Potassium", "above"], ["o3", "TSH", "unavailable"]].map(([observation_id, name, comparison]) => ({
    observation_id, name, comparison, lab_critical: observation_id === "o2", value: "5", comparator: null, unit: "mmol/L", reported_range: null,
    range_used: null, sample_date: "2026-01-01" })) }
const home = (over = {}) => ({
  reports: ok({ reports: [{ id: "r1", status: "confirmed" }, { id: "r2", status: "review_required" }] }),
  latest_report: { report_id: "r1", ...ok(summary) },
  vitals: ok({ observations: [{ id: "v", kind: "heart_rate", label: "Heart rate", measured_at: "2026-02-01T00:00:00", values: { value: { value: "70", unit: "/min" } } }] }),
  care: ok({ items: [] }), data_quality: ok({ laboratory: { duplicate_groups_needing_review: 1, conflict_groups_needing_review: 1 }, vitals: {} }),
  score_readiness: ok({ status: "unavailable" }), risk_readiness: no("capability_not_released"), program_readiness: ok({ status: "available" }), ...over })

describe("Home", () => {
  it("makes at most 6 requests in all, the shell included", async () => {
    serve({ "GET /me/home": ok(home()) })
    open("overview")
    await screen.findByRole("heading", { name: "Waiting for you" })
    await screen.findByRole("button", { name: /Haemoglobin/ })
    await new Promise((r) => setTimeout(r, 50))
    expect(sent.map((s) => `${s.method} ${s.path}`).sort()).toEqual(["GET /auth/me", "GET /me/home"])
    expect(sent.length).toBeLessThanOrEqual(6)
  })

  it("shows what waits, the results by name without judgement, readings, then what is switched off", async () => {
    serve({ "GET /me/home": ok(home()) })
    open("overview")
    await screen.findByRole("heading", { name: "Waiting for you" })
    expect([...document.querySelectorAll("main h2")].map((h) => h.textContent)).toEqual(
      ["Waiting for you", "Results of your last report", "Your own readings", "Switched off"])
    expect(screen.getByRole("link", { name: "1 report to check and confirm" })).toHaveAttribute("href", "/labs")
    expect(screen.getByRole("link", { name: "2 questions about your records" })).toHaveAttribute("href", "/data-quality")
    const names = within(screen.getByRole("list", { name: "Results of this report" })).getAllByRole("button")
    expect(names.map((n) => n.textContent)).toEqual(["•Haemoglobin, within the printed range", "↑Potassium, above the printed rangeLab marked critical",
      "?TSH, not compared"])
    expect(new Set(names.map((n) => n.className)).size).toBe(1)             // one look for every result
    expect(screen.getByRole("alert")).toHaveTextContent("marked 1 result as critical")
    fireEvent.click(names[0])
    expect(screen.getByRole("heading", { name: "Haemoglobin" })).toBeInTheDocument()
    expect(screen.getByRole("link", { name: /Vital Score is switched off\. No method approved/ })).toBeInTheDocument()
    expect(screen.getByRole("link", { name: /Risk Insights is switched off\. It has not been approved/ })).toBeInTheDocument()
    expect(screen.queryByText(/Preventive Programs/, { selector: "strong" })).toBeNull()
    expect(screen.getByText("This says nothing about your health.")).toBeInTheDocument()
    expect(document.querySelector("main")!.innerHTML).not.toMatch(/status-within(?!-fill)|green/)
    expect(document.body.textContent).toContain("112")
  })

  it("shows switched off, not measured and not known differently", async () => {
    serve({ "GET /me/home": ok(home({ reports: no("consent_required"), latest_report: null, vitals: ok({ observations: [] }),
      care: no("internal_error", 500) })) })
    open("overview")
    await screen.findByText("Lab reports is switched off")
    expect(states()).toEqual(["not_known", "locked", "not_measured"])
    expect(screen.queryByText("Nothing is waiting for you.")).toBeNull()
    expect(screen.getByRole("link", { name: "See what you allow" })).toHaveAttribute("href", "/my-data")
  })

  it("says so when it cannot be loaded, with 112", async () => {
    serve({ "GET /me/home": no("internal_error", 500) })
    open("overview")
    expect(await screen.findByRole("alert")).toHaveTextContent("112")
  })
})

const purpose = (key: string, title: string, requires: string[] = []) => ({ purpose: key, title, notice: `Full notice for ${title}.`, notice_version: "1", requires, available: true })
const purposes = ok({ purposes: [purpose("health_data_storage", "Store"), purpose("lab_report_processing", "Lab reports", ["health_data_storage"])] })
const records = (granted: string[]) => ok({ history: [], status: Object.fromEntries(["health_data_storage", "lab_report_processing"].map((p) =>
  [p, { granted: granted.includes(p), current_notice_version: "1" }])) })
const myData = (over = {}) => ({ "GET /consents/purposes": purposes, "GET /me/consents": records([]), "GET /me/deletion-requests": ok({ deletion_requests: [] }), ...over })

describe("My Data", () => {
  it("shows the full notice before allowing and preselects nothing", async () => {
    serve(myData({ "POST /me/consents": ok({ consent: {} }) }))
    open("my-data")
    fireEvent.click(await screen.findByRole("button", { name: "Read and allow Store" }))
    expect(screen.getByText("Full notice for Store.")).toBeVisible()
    const box = screen.getByRole("checkbox", { name: "I have read this and I allow it" })
    expect(box).not.toBeChecked()
    expect(screen.getByRole("button", { name: "Allow" })).toBeDisabled()
    fireEvent.click(box); press("Allow")
    await waitFor(() => expect(sent.find((s) => s.method === "POST")?.body).toEqual({ purpose: "health_data_storage", notice_version: "1", granted: true }))
    press("Read and allow Lab reports")
    expect(screen.getByText("First allow: Store.")).toBeInTheDocument()
  })

  it("withdraws only after a second step, and names what goes with it", async () => {
    serve(myData({ "GET /me/consents": records(["health_data_storage", "lab_report_processing"]), "POST /me/consents/health_data_storage/withdraw": ok({}) }))
    open("my-data")
    fireEvent.click(await screen.findByRole("button", { name: "Withdraw Store" }))
    expect(screen.getByRole("dialog")).toHaveTextContent("This also withdraws: Lab reports.")
    expect(sent.some((s) => s.method === "POST")).toBe(false)
    press("Withdraw and delete")
    expect(await screen.findByText(/Withdrawn: Store/)).toBeInTheDocument()
  })

  it("downloads everything with the password and lists the uploaded files", async () => {
    URL.createObjectURL = vi.fn(() => "blob:x"); URL.revokeObjectURL = vi.fn()
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {})
    serve(myData({ "POST /me/export": (b: Record<string, unknown>) => b.password === "pw" ? ok({ original_files: [{ report_id: "r", file_name: "report.pdf", address: "/api/v1/labs/reports/r/file" }] })
      : { status: 403, body: { error: "Your password is not correct." } } }))
    open("my-data")
    await screen.findByRole("button", { name: "Download my data" })
    type("Your password", "wrong"); press("Download my data")
    expect(await screen.findByRole("alert")).toHaveTextContent("Your password is not correct.")
    type("Your password", "pw"); press("Download my data")
    expect(await screen.findByRole("link", { name: "report.pdf" })).toHaveAttribute("href", "/api/v1/labs/reports/r/file")
    expect(clicked).toHaveBeenCalledTimes(1)
    clicked.mockRestore()
  })

  it("deletes the account in two steps", async () => {
    serve(myData({ "POST /me/deletion-requests": { status: 202, body: { deletion_request: { id: "d", status: "completed", scheduled_for: "2026-01-01" } } } }))
    open("my-data")
    fireEvent.click(await screen.findByRole("button", { name: "Delete my account…" }))
    const final = screen.getByRole("button", { name: "Delete my account" })
    expect(final).toBeDisabled()
    const form = final.closest("form")!
    fireEvent.change(within(form).getByLabelText("Your password"), { target: { value: "pw" } })
    type("Type DELETE MY ACCOUNT", "delete"); expect(final).toBeDisabled()
    type("Type DELETE MY ACCOUNT", "DELETE MY ACCOUNT")
    fireEvent.click(final)
    expect(await screen.findByText("Your account has been deleted. You are signed out.")).toBeInTheDocument()
    expect(sent.find((s) => s.path === "/me/deletion-requests" && s.method === "POST")?.body).toEqual({ password: "pw", confirm: "DELETE MY ACCOUNT" })
  })

  it("shows a waiting deletion after a reload and cancels it", async () => {
    let waiting = true
    serve(myData({ "GET /me/deletion-requests": () => ok({ deletion_requests: [{ id: "d", status: waiting ? "scheduled" : "cancelled", scheduled_for: "2027-01-08T00:00:00" }] }),
      "POST /me/deletion-requests/d/cancel": () => { waiting = false; return ok({}) } }))
    open("my-data")
    expect(await screen.findByText(/will be deleted after/)).toBeInTheDocument()
    press("Keep my account")
    expect(await screen.findByText("The deletion was cancelled. Your account stays.")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Delete my account…" })).toBeInTheDocument()
  })
})

describe("Health Profile", () => {
  it("says what is recorded and how old it is, and opens one part at a time", async () => {
    const item = (section: string, key: string, state: string, last: string | null) => ({ section, item: key, label: key, state, last_recorded: last })
    serve({ "GET /health/catalogue": ok({ kinds: [], lifestyle: {}, history: {}, family: {} }),
      "GET /me/profile": ok({ profile: { health: null } }),
      "GET /health/completeness": ok({ note: "About the record.", consents: { health_tracking: true, medical_history_storage: false }, recorded_count: 1, item_count: 3,
        items: [item("vital_signs", "weight", "recorded", "2020-01-01"), item("vital_signs", "height", "not_recorded", null), item("goals", "goals", "not_recorded", null)] }) })
    open("health-profile")
    expect(await screen.findByText(/1 of 2 items recorded, newest .*years ago/)).toBeInTheDocument()
    expect(screen.getAllByText("Switched off: you have not given the permission it needs.")).toHaveLength(2)
    expect(screen.queryByRole("button", { name: "Save answers" })).toBeNull()
    expect(screen.getByRole("button", { name: "Edit family history" })).toBeInTheDocument()
  })
  it("words the age of a record", () => {
    const now = new Date("2026-06-01T12:00:00Z")
    expect([ageText("2026-06-01T01:00:00Z", now), ageText("2026-05-31T01:00:00Z", now), ageText("2026-01-01", now), ageText("2023-01-01", now)])
      .toEqual(["today", "1 day ago", "4 months ago", "3 years ago"])
  })
})

const group = (id: string, review_status: string) => ({ group_id: id, kind: "duplicate_candidate", test_id: "hba1c", sample_date: "2026-01-01", reasons: [],
  review_status, allowed_decisions: ["confirmed_duplicate"], observations: [] })
const dq = ok({ notice: "Not a health score.", laboratory: { status: "ok", total_observations: 0, unconfirmed: 2, needing_correction: 0 },
  vitals: { status: "ok", total: 0, confirmed: 0, unconfirmed_device_readings: 0 } })

describe("Data Quality", () => {
  it("shows the number of open questions, the first one, and the tables on request", async () => {
    serve({ "GET /data-quality/summary": dq, "GET /data-quality/review": ok({ groups: [group("g1", "resolved"), group("g2", "open"), group("g3", "open")] }) })
    open("data-quality")
    expect(await screen.findByRole("heading", { name: "2 open questions" })).toBeInTheDocument()
    expect(screen.getAllByRole("button", { name: "Save review" })).toHaveLength(1)
    expect(screen.getByText(/2 results wait for your confirmation/)).toBeInTheDocument()
    expect(screen.queryByText("No laboratory results yet")).toBeNull()
    press("Show all records and tables")
    expect(await screen.findByText("No laboratory results yet")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Save review" })).toBeNull()
  })
})

describe("switched-off tools", () => {
  const consents = ok({ status: {} })
  const lab = ok({ laboratory: { status: "not_authorized" } })
  it.each([["vital-score", "Vital Score", ok({ status: "unavailable" }), /clinician has approved, so it is not available/],
    ["vital-score", "Vital Score", no("capability_not_released"), /not been approved for use yet/],
    ["risks", "Risk Insights", ok({ status: "unavailable" }), /clinician has approved, so it is not available/]])("%s: locked, why, and what would be needed (%#)",
    async (page, name, readiness, why) => {
      serve({ [`GET /${page}/readiness`]: readiness, "GET /me/consents": consents, "GET /data-quality/summary": lab, "GET /risks": no("consent_required") })
      open(page)
      expect(await screen.findByRole("heading", { name: `${name} is switched off` })).toBeInTheDocument()
      expect(screen.getByText(why)).toBeInTheDocument()
      expect(screen.getByText("This says nothing about your health.")).toBeInTheDocument()
      expect(screen.getByRole("heading", { name: "What would be needed" })).toBeInTheDocument()
      expect(screen.queryByRole("button", { name: "Give permission" })).toBeNull()
      expect(screen.queryByRole("alert")).toBeNull()
    })
  it("risks: a result the laboratory marked critical is still shown", async () => {
    serve({ "GET /risks/readiness": ok({ status: "unavailable" }), "GET /me/consents": consents, "GET /data-quality/summary": lab,
      "GET /risks": ok({ status: "clinical_configuration_unavailable", categories: [], critical_notice_text: "Synthetic critical notice.",
        critical_notices: [{ test_id: "k", value: "7", sample_date: "2026-01-01", message: "Synthetic message" }] }) })
    open("risks")
    expect(await screen.findByText("Synthetic critical notice.")).toBeInTheDocument()
    expect(screen.queryByText("Risk insights unavailable")).toBeNull()
  })
})

it("signing out forgets which test was looked at", async () => {
  const { forgetTests, lastTest, pinnedTests, rememberTest, savePinned } = await import("@/lib/trendPrefs")
  rememberTest("hba1c"); savePinned(["hba1c", "tsh"])
  forgetTests()
  expect(lastTest()).toBeNull()
  expect(pinnedTests()).toEqual([])
})
