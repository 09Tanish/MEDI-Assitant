// Phase 18B evidence-intelligence dashboard: renders server figures with denominators, sends filters to the server,
// shows limitations and source files, and never shows question text.
import { afterEach, describe, expect, it, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { EvidenceIntelligence } from "@/components/EvidenceIntelligence"
import fixture from "./fixtures/evidence_intel.json"

function wrap() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={qc}><EvidenceIntelligence /></QueryClientProvider>)
}

describe("EvidenceIntelligence", () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals() })

  it("shows denominators, governance state, limitations and source files", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(fixture), { status: 200 })))
    wrap()
    await screen.findByRole("region", { name: "Source summary" })
    const s = fixture.sources
    expect(screen.getByText(new RegExp(`${s.matching_filters} of ${s.denominator} \\(`))).toBeInTheDocument()
    expect(screen.getByText(/active \(approved\): 0/)).toBeInTheDocument()
    expect(screen.getByText(/not configured \(operator-run only\)/)).toBeInTheDocument()
    expect(screen.getByRole("region", { name: "Conflicts" })).toBeInTheDocument()
    expect(screen.getByRole("region", { name: "Live review queue" })).toBeInTheDocument()
    expect(screen.getByText(/2 candidate/)).toBeInTheDocument()
    expect(screen.getByText(fixture.limitations[0])).toBeInTheDocument()
    expect(screen.getByText(fixture.provenance.classification.file)).toBeInTheDocument()
    expect(screen.getByRole("region", { name: "Frozen Phase 18 set, 18A vs 18B" })).toBeInTheDocument()
    expect(screen.getByRole("columnheader", { name: "Run 1 (before corrections)" })).toBeInTheDocument()
  })

  it("says so when no live question has been classified", async () => {
    const empty = { ...fixture, unanswered: { ...fixture.unanswered, live: { ...fixture.unanswered.live, real: {} } } }
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(empty), { status: 200 })))
    wrap()
    expect(await screen.findByText(/^None since/)).toBeInTheDocument()
  })

  it("sends the chosen filters to the server", async () => {
    const fetchMock = vi.fn(async (_url: string) => new Response(JSON.stringify(fixture), { status: 200 }))
    vi.stubGlobal("fetch", fetchMock)
    wrap()
    const select = await screen.findByLabelText("Geography")
    fireEvent.change(select, { target: { value: "india" } })
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).includes("geography=india"))).toBe(true))
  })

  it("shows the error state for a refused request", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ error: "forbidden" }), { status: 403 })))
    wrap()
    expect(await screen.findByRole("alert")).toBeInTheDocument()
  })
})
