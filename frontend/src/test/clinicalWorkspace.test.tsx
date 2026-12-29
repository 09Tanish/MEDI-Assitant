import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"
import { DataTable } from "@/components/evidence"
import { TooltipProvider } from "@/components/ui/tooltip"
import { InvitationsPage } from "@/pages/InvitationsPage"
import { arrange, ReviewPage, type ItemSummary } from "@/pages/ReviewPage"
import { SuspensionPage } from "@/pages/SuspensionPage"

type Route = unknown | ((body: Record<string, unknown>) => unknown)
function serve(routes: Record<string, Route>) {
  const posts: { path: string; body: Record<string, unknown> }[] = []
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace("/api/v1", "").split("?")[0]
    if (path === "/auth/csrf") return new Response(JSON.stringify({ csrf_token: "t" }))
    const method = init?.method ?? "GET"
    if (method !== "GET") posts.push({ path, body: JSON.parse(String(init!.body)) })
    const r = routes[`${method} ${path}`]
    if (r === undefined) return new Response("{}", { status: 404 })
    return new Response(JSON.stringify(typeof r === "function" ? r(posts.at(-1)!.body) : r))
  }))
  return posts
}
const wrap = (node: React.ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
  <TooltipProvider>{node}</TooltipProvider></QueryClientProvider>)
const user = (...roles: string[]) => ({ id: "u", email: "staff@example.test", roles }) as never
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const item = (id: string, o: Partial<ItemSummary> = {}): ItemSummary => ({ id, title: id, heading: `Heading ${id}`, kind: "source_document",
  item_type: "document", version: 1, status: "open", urgent: false, topics: [], mine: { decided: false, assigned: false },
  consensus: { state: "awaiting_reviews", independent_decisions: 0, required_reviewers: 2, conflicted_decisions: 0 }, ...o })
const items = [item("plain"), item("urgent", { urgent: true, topics: ["stroke"] }), item("mine", { mine: { decided: true, assigned: false } })]
const detail = (o: object = {}) => ({ item: { ...items[0], content_checksum: "abc", content: { statement: "SYNTHETIC text" }, source: null,
  decisions_hidden: true, decisions: [], ...o } })

describe("clinical review", () => {
  it("puts urgent items first and filters", () => {
    const none = { kind: "", topic: "", state: "", mine: false }
    expect(arrange(items, none)[0].id).toBe("urgent")
    expect(arrange(items, { ...none, mine: true }).map((i) => i.id)).toEqual(["mine"])
    expect(arrange(items, { ...none, topic: "stroke" }).map((i) => i.id)).toEqual(["urgent"])
    expect(arrange(items, { ...none, state: "finished" })).toEqual([])
  })

  it("preselects nothing and needs a decision, a reason and the conflict answer", async () => {
    const posts = serve({ "GET /admin/assurance/review-items": { items }, "GET /admin/assurance/review-items/plain": detail(),
      "POST /admin/assurance/review-items/plain/decisions": {} })
    wrap(<ReviewPage user={user("clinician")} />)
    fireEvent.click(await screen.findByRole("button", { name: /Heading plain/ }))
    await screen.findByRole("heading", { name: "Record your decision" })
    expect(screen.getByText(/stays hidden until both reviews/)).toBeInTheDocument()
    for (const r of screen.getAllByRole("radio")) expect(r).not.toBeChecked()
    const send = () => fireEvent.click(screen.getByRole("button", { name: "Record decision" }))
    send(); expect(screen.getByText("Choose a decision.")).toBeInTheDocument()
    fireEvent.click(screen.getByRole("radio", { name: "Approve" })); send(); expect(screen.getByText("Write your reason.")).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "SYNTHETIC reason" } }); send()
    expect(posts).toHaveLength(0)
    fireEvent.click(screen.getByRole("radio", { name: "No" })); send()
    await waitFor(() => expect(posts[0]?.body).toEqual({ decision: "approve", comments: "SYNTHETIC reason", coi_declared: false,
      coi_details: null, content_checksum: "abc" }))
  })

  it("offers no second decision to the same person, and no form to an administrator", async () => {
    serve({ "GET /admin/assurance/review-items": { items }, "GET /admin/assurance/review-items/plain": detail({ mine: { decided: true, assigned: false } }),
      "GET /admin/assurance/review-items/urgent": detail({ heading: "Heading urgent" }) })
    wrap(<ReviewPage user={user("admin")} />)
    fireEvent.click(await screen.findByRole("button", { name: /Heading plain/ }))
    expect(await screen.findByText(/one person can never approve alone/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: /Heading urgent/ }))
    expect(await screen.findByText(/Only a clinician with a verified qualification/)).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Record decision" })).toBeNull()
  })
})

const state = (off: boolean) => ({ suspended: off, applications: { preventvital: off, other: false }, names: { preventvital: "PreventVital", other: "Other app" },
  by_server_setting: false, history: off ? [{ action: "suspended", application: "preventvital", reason: "SYNTHETIC drill",
    actor_email: "first@example.test", at: "2026-12-28T10:00:00+00:00" }] : [] })

describe("emergency stop", () => {
  it("switches off only after a reason and a confirmation", async () => {
    const posts = serve({ "GET /admin/service/suspension": state(false), "POST /admin/service/suspension": state(true),
      "GET /assurance/release-status": { environment: "testing", capabilities: [] } })
    wrap(<SuspensionPage user={user("admin")} />)
    expect(await screen.findByRole("heading", { name: "Switch off" })).toBeInTheDocument()
    expect(screen.getByText(/Emergency help stays on/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "Continue" }))
    expect(screen.getByText("Give a reason.")).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "SYNTHETIC drill" } })
    fireEvent.click(screen.getByRole("button", { name: "Continue" }))
    expect(posts).toHaveLength(0)
    fireEvent.click(screen.getByRole("button", { name: "Switch off now" }))
    await waitFor(() => expect(posts[0]?.body).toEqual({ action: "suspend", reason: "SYNTHETIC drill", application: "both" }))
    expect(await screen.findByRole("heading", { name: "Start again" })).toBeInTheDocument()
    expect(screen.getAllByText(/first@example.test/).length).toBeGreaterThan(0)
  })
})

describe("invitations", () => {
  it("shows a new code once and no address", async () => {
    serve({ "GET /admin/pilot": { mode: "synthetic", invitations: { open: 1, used: 0, revoked: 0 }, participants: { enrolled: 0, withdrawn: 0, excluded: 0 } },
      "GET /admin/pilot/invitations": { invitations: [], total: 0 },
      "POST /admin/pilot/invitations": { invitation: { id: "i", code: "SYNTHETIC-CODE", study_number: "PV-1", expires_at: "2027-01-01T00:00:00Z" } } })
    wrap(<InvitationsPage user={user("clinician")} />)
    fireEvent.change(await screen.findByLabelText("Test address of the invented person"), { target: { value: "a@pilot.test" } })
    fireEvent.click(screen.getByRole("checkbox"))
    fireEvent.click(screen.getByRole("button", { name: "Make a code" }))
    expect(await screen.findByText("SYNTHETIC-CODE")).toBeInTheDocument()
    fireEvent.click(screen.getByRole("button", { name: "I have copied it" }))
    await waitFor(() => expect(screen.queryByText("SYNTHETIC-CODE")).toBeNull())
  })
})

describe("long tables", () => {
  it("show 25 rows at a time", () => {
    render(<DataTable caption="Long" head={["N"]} rows={Array.from({ length: 30 }, (_, i) => [`row ${i + 1}`])} />)
    expect(screen.getAllByRole("row")).toHaveLength(26)
    fireEvent.click(screen.getByRole("button", { name: /^Next/ }))
    expect(screen.getByText("26 to 30 of 30")).toBeInTheDocument()
    expect(screen.getAllByRole("row")).toHaveLength(6)
  })
})
