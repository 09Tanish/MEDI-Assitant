// Heading structure (U-11, UX-11): every page has exactly one first-level heading and never skips a level, so that a
// screen reader user can jump through it. Every page is opened through App with SYNTHETIC answers; a request that has no
// answer here gets 404, so that part of a page is checked in its error state. Dialogs that are closed are not on the page.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, cleanup, render, screen, waitFor } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { App } from "@/App"
import { TooltipProvider } from "@/components/ui/tooltip"
import { I18nProvider } from "@/lib/i18n"
import { ThemeProvider } from "@/lib/theme"

const source = { title: "SYNTHETIC source", organization: "Synthetic", url: null, review_status: "pending_review", publication_date: null, license: null }
const purpose = { purpose: "health_data_storage", title: "Store", notice: "SYNTHETIC notice.", notice_version: "1", requires: [], available: true }
const metric = { value: 1, k: 1, n: 1, ci95: null }
const dashboard = { status_levels: [], emergency: { run: { paths: { rules: { sensitivity: metric, specificity: metric, false_negatives: 0 } } } },
  claim_verification: {}, lab_extraction: {}, claims: { total: 0, eligible: 0 }, hazards: { total: 0, open: 0 }, incidents: { total: 0 },
  review: { decisions_recorded: 0, reviewer_pairs_measured: 0 }, disclaimer: "SYNTHETIC." }
const summary = { report: { id: "r1", lab_name: "Synthetic Lab", sample_date: "2026-01-01" }, lab_flagged: [], lab_critical: [], missing_information: [],
  observations: [] }
const ok = (body: unknown) => ({ status: 200, body })
const ANSWERS: Record<string, unknown> = {
  "/me/home": { reports: ok({ reports: [{ id: "r1", status: "confirmed" }] }), latest_report: { report_id: "r1", ...ok(summary) },
    vitals: ok({ observations: [] }), care: ok({ items: [] }), data_quality: ok({ laboratory: {}, vitals: {} }),
    score_readiness: ok({ status: "unavailable" }), risk_readiness: ok({ status: "unavailable" }), program_readiness: ok({ status: "unavailable" }) },
  "/consents/purposes": { purposes: [purpose] },
  "/me/consents": { history: [], status: Object.fromEntries(["health_data_storage", "lab_report_processing", "health_tracking", "care_planning",
    "medical_history_storage", "personalized_ai", "conversation_memory"].map((p) => [p, { granted: true, current_notice_version: "1" }])) },
  "/me/deletion-requests": { deletion_requests: [] },
  "/me/profile": { profile: { health: null } },
  "/health/catalogue": { kinds: [], lifestyle: {}, history: {}, family: {} },
  "/health/completeness": { note: "SYNTHETIC.", consents: {}, recorded_count: 0, item_count: 0, items: [] },
  "/labs/reports": { reports: [] },
  "/labs/observations": { observations: [] },
  "/labs/trends": { tests: [], notice: "SYNTHETIC." },
  "/experience/care": { items: [], note: "SYNTHETIC." },
  "/programs": { status: "available", programs: [] },
  "/programs/recommendations": { status: "available", programs: [] },
  "/programs/enrollments": { enrollments: [], note: "SYNTHETIC." },
  "/experience/le8-readiness": { name: "LE8", notice: "SYNTHETIC.", recorded: 0, metric_count: 8, indian_applicability: "SYNTHETIC.", blocked_by: [], metrics: [] },
  "/experience/body-systems": { notice: "SYNTHETIC.", review_note: "Pending.", systems: [{ id: "heart", name: "Heart", system: "Cardiovascular system", map_region: "heart" }] },
  "/experience/body-systems/heart": { id: "heart", name: "Heart", system: "", function_status: "available", function: [{ quote: "SYNTHETIC quote.", source }],
    conditions: [], lab_tests: [], measurements: [], illustrations: [], vita_questions: [] },
  "/experience/workspace": {},
  "/admin/experience/workspace": { note: "SYNTHETIC.", operational: { note: "SYNTHETIC." }, evaluation: { note: "SYNTHETIC." },
    cardio_methods: { registered: 0, approved: 0, methods: [] }, illustrations: { total: 0, by_review_status: {}, by_licence: {}, policy: "SYNTHETIC." },
    weaknesses: null, safety: { hazards: 0, open: 0, capabilities: null } },
  "/data-quality/summary": { notice: "SYNTHETIC.", laboratory: { status: "ok", total_observations: 0, unconfirmed: 0, needing_correction: 0 },
    vitals: { status: "ok", total: 0, confirmed: 0, unconfirmed_device_readings: 0 } },
  "/data-quality/review": { groups: [] },
  "/risks/readiness": { status: "unavailable" },
  "/vital-score/readiness": { status: "unavailable" },
  "/programs/readiness": { status: "unavailable" },
  "/admin/assurance/review-items": { items: [{ id: "i", title: "SYNTHETIC", heading: "SYNTHETIC item", kind: "source_document", item_type: "document",
    version: 1, status: "open", urgent: false, topics: [], mine: { decided: false, assigned: false },
    consensus: { state: "awaiting_reviews", independent_decisions: 0, required_reviewers: 2, conflicted_decisions: 0 } }] },
  "/admin/service/suspension": { suspended: false, applications: { preventvital: false }, names: { preventvital: "PreventVital" }, by_server_setting: false, history: [] },
  "/assurance/release-status": { environment: "testing", capabilities: [] },
  "/assurance/dashboard": dashboard,
  "/admin/pilot": { mode: "off", invitations: { open: 0, used: 0, revoked: 0 }, participants: { enrolled: 0, withdrawn: 0, excluded: 0 } },
  "/admin/pilot/invitations": { invitations: [], total: 0 },
  "/admin/knowledge/corpus": { health: {}, sources_total: 0, corpus_files: 0, documents_by_review_status: {}, sources_by_acquisition_status: {},
    open_ingestion_errors: 0 },
  "/admin/knowledge/coverage": { conditions: { conditions: 0, cells: 0, totals: { complete: 0, partial: 0, missing: 0 }, per_dimension: {} },
    biomarkers: {}, profile_counts: {} },
  "/admin/assurance/research-overview": { evidence: { note: "SYNTHETIC.", files: [] }, security: { status: "not_recorded" } },
  "/knowledge/topics": { categories: [{ category: "cardiovascular", conditions: [{ condition_id: "x", name: "SYNTHETIC condition", sources: 1 }] }] },
  "/knowledge/health": { ready: true },
}

function serve(me: unknown) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const path = url.replace("/api/v1", "").split("?")[0]
    const body = path === "/auth/me" ? me : ANSWERS[path]
    return new Response(JSON.stringify(body ?? { error: "not_found", code: "not_found" }), { status: body === undefined ? 404 : 200 })
  }))
}
const signedIn = { signed_in: true, user: { id: "u", email: "a@example.test", roles: ["patient", "clinician", "admin"] } }
const signedOut = { signed_in: false, user: null, second_factor: null }

/** Each level may be at most one below the heading before it; a page starts as if a first-level heading stood above it. */
function skips(levels: number[]): string[] {
  return levels.flatMap((l, i) => l > (i ? levels[i - 1] : 1) + 1 ? [`h${i ? levels[i - 1] : 1} then h${l}`] : [])
}

async function open(page: string, me: unknown) {
  serve(me)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><I18nProvider><ThemeProvider><TooltipProvider><App page={page} /></TooltipProvider></ThemeProvider></I18nProvider></QueryClientProvider>)
  await screen.findAllByRole("heading", { level: 1 }, { timeout: 5000 })
  await waitFor(() => expect(client.isFetching()).toBe(0), { timeout: 5000 })
  await act(() => new Promise((r) => setTimeout(r, 30)))
  return [...document.body.querySelectorAll("h1, h2, h3, h4, h5, h6, [role=heading]")].map((h) =>
    ({ level: Number(h.getAttribute("aria-level") ?? h.tagName.slice(1)), text: h.textContent }))
}

beforeEach(() => { window.matchMedia ??= ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} })) as never })
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const PAGES: [string, unknown][] = [...["overview", "settings", "my-data", "vita", "labs", "trends", "health-profile", "vital-score", "risks",
  "programs", "review", "research", "knowledge-admin", "heart", "care-plan", "workspace", "data-quality", "suspension", "invitations",
  "knowledge", "body", "validation", "catalogue"].map((p): [string, unknown] => [p, signedIn]),
  ...["forgot-password", "reset-password", "create-account", "confirm-account"].map((p): [string, unknown] => [p, signedOut]),
  ["overview", signedOut], ["overview", { ...signedOut, second_factor: "verify" }], ["overview", { ...signedOut, second_factor: "setup" }]]

describe("headings of every page", () => {
  it.each(PAGES)("%s: one h1, no skipped level (%#)", async (page, me) => {
    const found = await open(page, me)
    if (process.env.HEADINGS) console.log(page, found.map((h) => `h${h.level} ${h.text}`).join(" | "))
    expect(screen.queryByText(/something went wrong on this page/i)).toBeNull()
    expect(found.filter((h) => h.level === 1)).toHaveLength(1)
    expect(skips(found.map((h) => h.level))).toEqual([])
  })
})

describe("headings of Settings", () => {
  it("has a second-level heading for each area, with the parts of security below it", async () => {
    const found = await open("settings", signedIn)
    expect(found.filter((h) => h.level <= 2).map((h) => `${h.level} ${h.text}`)).toEqual(["1 Settings and privacy", "2 Display", "2 Language",
      "2 Consents", "2 Account security", "2 More privacy controls"])
    for (const name of ["Change password", "Other devices"]) expect(screen.getByRole("heading", { level: 3, name })).toBeInTheDocument()
    expect(screen.getByRole("link", { name: "My Data: download or delete" })).toHaveAttribute("href", "/my-data")
  })
  it("offers the allowed languages under Language, with the limit of the translation in view", async () => {
    const root = Object.assign(document.createElement("div"), { id: "root" })
    root.dataset.uiLanguages = "en,hi"
    document.body.append(root)
    await open("settings", signedIn)
    expect(screen.getByRole("button", { name: /Hindi, draft/ })).toHaveAttribute("aria-pressed", "false")
    expect(screen.getByText(/This translation is a draft and has not been reviewed/)).toBeVisible()
    root.remove()
  })
  it("includes the second sign-in step for staff", async () => {
    ANSWERS["/auth/second-factor"] = { confirmed_recently: false, recovery_codes_left: 2 }
    await open("settings", signedIn)
    expect(await screen.findByRole("heading", { level: 3, name: "Second sign-in step" })).toBeInTheDocument()
    expect(screen.getByText("Make new recovery codes soon.")).toBeVisible()
    delete ANSWERS["/auth/second-factor"]
  })
})
