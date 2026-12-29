// UX-07 and UX-08: Heart Health, Care Plan, the locked Preventive Programs and a participant's own study participation.
// All records here are SYNTHETIC.
import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { App } from "@/App"
import { TooltipProvider } from "@/components/ui/tooltip"
import { resetCsrf } from "@/lib/api"
import { latestResult } from "@/pages/HeartPage"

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
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const granted = (...p: string[]) => ok({ status: Object.fromEntries(p.map((k) => [k, { granted: true, current_notice_version: "1" }])) })
const purposes = ok({ purposes: [] })
const series = (value: string) => ({ label: "x", unit: "mmHg", summary: { count: 1, first: null, latest: { at: "2026-03-05T08:00:00Z", value }, min: value, max: value, mean: value } })
const vital = (kind: string, points: number, s: object) => ok({ kind, label: kind, window_days: 365, missing: null, note: "", sources: {}, series: s,
  points: Array.from({ length: points }, (_, i) => ({ id: `${i}`, measured_at: "2026-03-05T08:00:00Z", method: null, source_kind: "manual", values: { systolic: "128", diastolic: "83" } })) })
const point = (date: string | null, value: string) => ({ sample_date: date, value_as_reported: value, comparator: null, unit_as_reported: "mg/dL", plotted: false,
  excluded_reason: null, reported_range: null })
const lab = (points: object[]) => ok({ test_id: "t", test_name: "T", points, excluded_count: points.length, plot_unit: null })
const heart = (over: Routes = {}): Routes => ({
  "GET /me/consents": granted("health_data_storage", "health_tracking", "lab_report_processing"), "GET /consents/purposes": purposes,
  "GET /health/trends?kind=blood_pressure&days=365": vital("blood_pressure", 1, { systolic: series("128"), diastolic: series("83") }),
  "GET /health/trends?kind=heart_rate&days=365": vital("heart_rate", 0, { value: { label: "x", unit: "/min", summary: null } }),
  "GET /labs/trends/ldl_cholesterol": lab([point("2026-01-02", "118"), point("2025-09-01", "128")]),
  "GET /labs/trends/cholesterol_total": lab([]), ...over })

describe("Heart Health", () => {
  it("says what was recorded with dates, what was not, and keeps 112 in the open", async () => {
    serve(heart())
    open("heart")
    const list = (await screen.findByText("128/83 mmHg")).closest("dl")!
    expect(list).toHaveTextContent("LDL cholesterol118 mg/dL")
    expect(list).toHaveTextContent("2026")
    await waitFor(() => expect(list).toHaveTextContent("Resting heart rateNo reading in the last 12 months"))
    expect(list).toHaveTextContent("Total cholesterolNo confirmed result")
    await waitFor(() => expect(list).toHaveTextContent("HbA1cCould not be loaded"))     // an error is not "not recorded"
    const call = within(document.querySelector("main")!).getAllByRole("link", { name: "112" })[0]
    expect(call).toHaveAttribute("href", "tel:112")
    expect(call.closest("[data-state=closed],[hidden]")).toBeNull()
    expect(screen.getByTestId("no-score")).toHaveTextContent(/No heart-risk score or estimate is shown/)
    for (const name of ["Blood fats", "Blood sugar", "Published methods and what they need"])
      expect(screen.getByRole("button", { name })).toHaveAttribute("aria-expanded", "false")
    expect(sent.some((s) => s.path.startsWith("/cardio") || s.path.includes("le8"))).toBe(false)       // only when opened
    press("Blood fats")
    expect(await screen.findByRole("heading", { name: "LDL cholesterol" })).toBeInTheDocument()
  })
  it("does not call a value missing when the permission to read it was not given", async () => {
    serve(heart({ "GET /me/consents": granted("health_data_storage") }))
    open("heart")
    expect((await screen.findAllByText("Not shown: permission not given")).length).toBe(8)
    expect(screen.queryByText("No confirmed result")).toBeNull()
    expect(sent.some((s) => s.path.startsWith("/labs/") || s.path.startsWith("/health/trends"))).toBe(false)
  })
  it("names every value of the newest day", () => {
    const r = latestResult([point("2026-01-02", "118"), point("2026-01-02", "121"), point("2025-01-01", "99")] as never)
    expect(r).toEqual({ values: ["118 mg/dL", "121 mg/dL"], date: "2026-01-02" })
    expect(latestResult([point(null, "5")] as never)!.date).toBeNull()
  })
})

const item = (id: string, kind: string, due: string | null, extra = {}) => ({ id, kind, status: "planned", due_at: due, title: `${kind} ${id}`,
  place: null, notes: null, past_due: false, ...extra })
const care = (items: object[], over: Routes = {}): Routes => ({ "GET /me/consents": granted("health_data_storage", "care_planning"),
  "GET /consents/purposes": purposes, "GET /experience/care": ok({ items, note: "Your own notes." }), ...over })

describe("Care Plan", () => {
  const items = [item("old", "appointment", "2025-01-01T10:00:00Z", { past_due: true }), item("new", "appointment", "2027-01-01T10:00:00Z"),
    item("q", "question", null)]
  it("puts the next appointment and the questions first, and says a passed date neutrally", async () => {
    serve(care(items))
    open("care-plan")
    await screen.findByRole("heading", { name: "appointment new" })
    const h = [...document.querySelectorAll("main h2, main h3")].map((e) => e.textContent)
    expect(h.slice(0, 4)).toEqual(["Next appointment", "appointment new", "Questions for your doctor", "question q"])
    expect(screen.getByText(/date has passed/)).toBeInTheDocument()
    expect(document.querySelector("main")!.textContent).not.toMatch(/overdue|missed/i)
    expect(screen.queryByLabelText("Title")).toBeNull()                              // the form opens on request
    press("Add an entry")
    expect(screen.getByLabelText("Title")).toBeInTheDocument()
  })
  it("asks before cancelling, and offers to undo", async () => {
    serve(care(items, { "PATCH /experience/care/new": ok({}) }))
    open("care-plan")
    fireEvent.click(await screen.findByRole("button", { name: "Cancel it: appointment new" }))
    expect(screen.getByRole("button", { name: "Yes, cancel it" })).toHaveFocus()
    press("Keep it")
    expect(screen.getByRole("button", { name: "Cancel it: appointment new" })).toHaveFocus()
    expect(sent.filter((s) => s.method === "PATCH")).toEqual([])
    press("Cancel it: appointment new")
    press("Yes, cancel it")
    expect(await screen.findByText("Cancelled: appointment new")).toBeInTheDocument()
    press("Undo")
    await waitFor(() => expect(sent.filter((s) => s.method === "PATCH").map((s) => s.body)).toEqual([{ status: "cancelled" }, { status: "planned" }]))
  })
  it("changes an entry without resending a date that was not touched", async () => {
    serve(care(items, { "PATCH /experience/care/new": ok({}) }))
    open("care-plan")
    fireEvent.click(await screen.findByRole("button", { name: "Edit: appointment new" }))
    const form = screen.getByRole("form", { name: "Edit: appointment new" })
    fireEvent.change(within(form).getByLabelText("Title"), { target: { value: "Eye check" } })
    fireEvent.click(within(form).getByRole("button", { name: "Save changes" }))
    await waitFor(() => expect(sent.find((s) => s.method === "PATCH")?.body).toEqual({ title: "Eye check", place: null, notes: null }))
    expect(await screen.findByText("Saved.")).toBeInTheDocument()
  })
})

const off = { "GET /programs": ok({ status: "clinical_configuration_unavailable", programs: [], message: "m" }),
  "GET /programs/recommendations": no("consent_required"), "GET /programs/enrollments": no("consent_required") }
const taking = (over = {}) => ok({ mode: "synthetic", participation: "enrolled", study_number: "PV-SYNTHETIC1", eligibility: null, contact: null,
  record: { enrolled_at: "2026-05-01T10:00:00Z", ended_at: null, ended_by: null, consent_version: "c-1", criteria_version: "e-1" }, ...over })

describe("Preventive Programs and study participation", () => {
  it("is locked with one reason, and shows no study part to someone who is not in a study", async () => {
    serve({ ...off, "GET /pilot/status": ok({ mode: "off", participation: null, study_number: null, eligibility: null }) })
    open("programs")
    expect(await screen.findByRole("heading", { name: "Preventive Programs is switched off" })).toBeInTheDocument()
    expect(screen.getByText(/there is nothing to join/)).toBeInTheDocument()
    expect(screen.queryByText("Your study participation")).toBeNull()
  })
  it("shows the person's own record and ends participation in exactly two steps, without a reason", async () => {
    let ended = false
    serve({ ...off, "GET /pilot/status": () => ended ? taking({ participation: "withdrawn",
      record: { enrolled_at: "2026-05-01T10:00:00Z", ended_at: "2026-05-02T10:00:00Z", ended_by: "participant", consent_version: "c-1", criteria_version: "e-1" } }) : taking(),
    "POST /pilot/withdrawal": () => { ended = true; return ok({ participation: "withdrawn", message: "You left the pilot. (server words)" }) } })
    open("programs")
    expect(await screen.findByText(/You are taking part, since/)).toBeInTheDocument()
    expect(screen.getByText("Study number: PV-SYNTHETIC1")).toBeInTheDocument()
    expect(screen.getByText("No contact is set on this server.")).toBeInTheDocument()
    press("End participation")
    expect(sent.some((s) => s.method === "POST")).toBe(false)
    expect(screen.queryByRole("textbox")).toBeNull()                                   // no reason is asked
    press("Yes, end participation")
    expect(await screen.findByText("You left the pilot. (server words)")).toBeInTheDocument()
    expect(await screen.findByText(/You ended it\./)).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /End participation/ })).toBeNull()
    expect(sent.filter((s) => s.method === "POST").map((s) => [s.path, s.body])).toEqual([["/pilot/withdrawal", {}]])
  })
  it("shows the contact the server was given", async () => {
    serve({ ...off, "GET /pilot/status": taking({ contact: "Study desk (invented)" }) })
    open("programs")
    expect(await screen.findByText("Study desk (invented)")).toBeInTheDocument()
  })
})
