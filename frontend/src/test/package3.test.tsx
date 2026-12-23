// Audit package 3: unread lines are listed with nothing proposed, every decision is an explicit action, a missing result
// can always be added, and an outdated age is asked for again without being filled in.
import { afterEach, describe, expect, it, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { AboutYou, profileUpdate, type AccountProfile } from "@/components/health/AboutYou"
import { UnreadLines } from "@/components/labs/UnreadLines"
import type { LabReport, UnreadLine } from "@/lib/health"

const line = (over: Partial<UnreadLine> = {}): UnreadLine => ({ id: "u1", page: 1, text: "Sodium 139 mmol/L", reason: "not_read",
  bbox: [59.5, 84.2, 297.5, 101], decision: null, ...over })
const report = (over: Partial<NonNullable<LabReport["unread_lines"]>> = {}, lines = [line()]): LabReport => ({
  id: "r1", status: "review_required", created_at: "2026-12-23T00:00:00Z", confirmed_at: null, observation_count: 2,
  error_message: null, page_count: 2, document: { class: "native_text_pdf", coordinate_space: "pdf_points",
    pages: [{ page: 1, route: "text", size: [595, 842], quality_issues: [], quality_messages: [], retake_recommended: false,
      preprocessing: [] }], quarantined_pages: [] } as unknown as LabReport["document"],
  unread_lines: { checked: true, lines, total: lines.length, not_shown: 0, open: lines.filter((l) => !l.decision).length,
    pictures: [], ...over },
})
function wrap(ui: React.ReactElement) {
  return render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{ui}</QueryClientProvider>)
}
function stubApi(answer: (url: string, body: unknown) => unknown = () => ({})) {
  const calls: { url: string; method: string; body: Record<string, unknown> }[] = []
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : undefined
    if (init?.method && init.method !== "GET") calls.push({ url, method: init.method, body })
    return new Response(JSON.stringify(url.includes("/auth/csrf") ? { csrf_token: "t" } : answer(url, body)), { status: 200 })
  }))
  return calls
}
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks() })

describe("UnreadLines", () => {
  it("shows each line with its page, a text label and its place on the page", () => {
    wrap(<UnreadLines report={report()} editable />)
    expect(screen.getByText("Sodium 139 mmol/L")).toBeInTheDocument()
    expect(screen.getByText("Must check")).toBeInTheDocument()
    expect(screen.getByRole("status")).toHaveTextContent("1 line was not read")
    fireEvent.click(screen.getByRole("button", { name: /Show on page 1/ }))
    expect(screen.getByRole("img").getAttribute("src")).toBe("/api/v1/labs/reports/r1/pages/1/image")
    expect(screen.getByTestId("hl-field").style.left).toBe(`${(59.5 / 595) * 100}%`)
  })

  it("starts the form empty and sends exactly what was typed", async () => {
    const calls = stubApi()
    wrap(<UnreadLines report={report()} editable />)
    fireEvent.click(screen.getByRole("button", { name: /Add the result in/ }))
    const dlg = within(screen.getByRole("dialog"))
    for (const f of ["Test name on the report", "Value", "Unit", "Printed range"]) expect(dlg.getByLabelText(f)).toHaveValue("")
    fireEvent.change(dlg.getByLabelText("Test name on the report"), { target: { value: "Sodium" } })
    fireEvent.change(dlg.getByLabelText("Value"), { target: { value: "139" } })
    fireEvent.submit(dlg.getByLabelText("Value").closest("form")!)
    await waitFor(() => expect(calls).toHaveLength(1))
    expect(calls[0].url).toBe("/api/v1/labs/reports/r1/observations")
    expect(calls[0].body).toEqual({ printed_name: "Sodium", value: "139", unit: null, reference_range: null, line_id: "u1" })
  })

  it("settles one line per click, and all only after a question", async () => {
    const calls = stubApi()
    wrap(<UnreadLines report={report({}, [line(), line({ id: "u2", text: "Potassium 4.1" })])} editable />)
    fireEvent.click(screen.getByRole("button", { name: "Not a result: Potassium 4.1" }))
    await waitFor(() => expect(calls).toHaveLength(1))
    expect(calls[0].body).toEqual({ line_ids: ["u2"] })
    const ask = vi.spyOn(window, "confirm").mockReturnValue(false)
    fireEvent.click(screen.getByRole("button", { name: /None of the 2 lines/ }))
    expect(ask).toHaveBeenCalledOnce()
    expect(calls).toHaveLength(1)
  })

  it("lets a result be added when nothing is listed, and does not claim that nothing is missing", async () => {
    const calls = stubApi()
    wrap(<UnreadLines report={report({}, [])} editable />)
    expect(screen.getByRole("status")).toHaveTextContent(/compare the number of results with your report/)
    fireEvent.click(screen.getByRole("button", { name: "Add a missing result" }))
    const dlg = within(screen.getByRole("dialog"))
    fireEvent.change(dlg.getByLabelText("Test name on the report"), { target: { value: "Urea" } })
    fireEvent.change(dlg.getByLabelText("Value"), { target: { value: "24" } })
    fireEvent.change(dlg.getByLabelText("Page"), { target: { value: "2" } })
    fireEvent.submit(dlg.getByLabelText("Value").closest("form")!)
    await waitFor(() => expect(calls[0]?.body).toMatchObject({ printed_name: "Urea", value: "24", page: 2 }))
  })

  it("offers no action once the report is confirmed, and says when the check never ran", () => {
    wrap(<UnreadLines report={report({}, [line({ decision: "not_a_result" })])} editable={false} />)
    expect(screen.getByText("Not a result")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /Add|Not a result/ })).toBeNull()
    cleanup()
    wrap(<UnreadLines report={report({ checked: false }, [])} editable />)
    expect(screen.getByRole("status")).toHaveTextContent(/before missed lines were checked/)
  })
})

describe("AboutYou", () => {
  const old: AccountProfile = { display_name: "Synthetic", language: "en-IN", age_status: "age_given_more_than_12_months_ago",
    age_status_text: "You gave this age more than 12 months ago, so it is not used. Please enter your age again.",
    health: { age: 54, age_recorded_on: "2025-01-01", sex: "male", allergies: ["synthetic-a"] } }

  it("does not fill in an outdated age", async () => {
    stubApi(() => ({ profile: old }))
    wrap(<AboutYou />)
    expect(await screen.findByText("Please enter your age again")).toBeInTheDocument()
    expect(screen.getByLabelText("Age in years")).toHaveValue(null)
    expect(screen.getByLabelText("Sex")).toHaveValue("male")
  })

  it("keeps every other profile field when the age is saved", async () => {
    const calls = stubApi(() => ({ profile: old }))
    wrap(<AboutYou />)
    fireEvent.change(await screen.findByLabelText("Age in years"), { target: { value: "55" } })
    fireEvent.click(screen.getByRole("button", { name: "Save" }))
    await waitFor(() => expect(calls).toHaveLength(1))
    expect(calls[0]).toMatchObject({ method: "PUT", body: { age: 55, age_confirmed: true, sex: "male", display_name: "Synthetic",
      language: "en-IN", allergies: ["synthetic-a"], conditions: [], medications: [] } })
  })

  it("an empty answer is never a confirmation: an outdated age stays as it was, a current one is removed", () => {
    expect(profileUpdate(old, "", "male")).not.toHaveProperty("age_confirmed")
    expect(profileUpdate(old, "", "male").age).toBe(54)
    expect(profileUpdate({ ...old, age_status: "current" }, "", "male").age).toBeNull()
  })
})
