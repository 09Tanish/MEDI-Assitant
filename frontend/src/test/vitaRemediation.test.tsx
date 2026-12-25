import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react"
import { AssistantMessage, plainText } from "@/components/vita/AssistantMessage"
import { ContextPanel } from "@/components/vita/ContextPanel"
import type { Citation, ContextPanel as Ctx, VitaResponse } from "@/lib/types"

afterEach(cleanup)

const cite = (n: number): Citation => ({ n, chunk_id: `c${n}`, doc_key: `d${n}`, version: 1, title: `Synthetic page ${n}`, organization: "Synthetic Org",
  source_url: null, review_status: "pending_review", excerpt: `Passage A${n}`, publication_date: null,
  passages: [{ excerpt: `Passage A${n}` }, { excerpt: `Passage B${n}` }] })
const base = { status: "answered", personal_context_used: false, generation: {}, disclaimer: "d" }
const ANSWER: VitaResponse = { ...base, mode: "general_education", citations: [cite(1), cite(2)], blocks: [{ type: "answer", question: "q", status: "answered",
  sentences: [{ text: "Example disease is an invented condition.", citations: [1] }], evidence_notes: [], topic_notices: [], notice: null, response: null,
  subject: "Example disease", read_as: [{ typed: "exmaple", read: "example" }],
  body: { id: "heart", name: "Heart and blood vessels", map_region: "heart", illustrations: [] },
  parts: [{ id: "symptoms", title: "Symptoms", sentences: [{ text: "They include:\n• sign one\n• sign two", citations: [2] }] },
    { id: "treatment", title: "Treatment", sentences: [{ text: "Only an invented one.", citations: [2] }] }] }] }

describe("visual answer", () => {
  it("shows the key point, the place in the body and closed topics that open one at a time", () => {
    render(<AssistantMessage r={ANSWER} idPrefix="m" />)
    const card = screen.getByTestId("health-answer")
    expect(within(card).getByRole("heading", { name: "Example disease" })).toBeInTheDocument()
    expect(card).toHaveTextContent("Showing example for “exmaple”")
    expect(within(card).getByRole("link", { name: /heart and blood vessels/i })).toHaveAttribute("href", "/body?part=heart")
    expect(screen.queryByText("sign one")).toBeNull()
    const symptoms = within(card).getByRole("button", { name: /symptoms\s*2 points/i })
    expect(symptoms).toHaveAttribute("aria-expanded", "false")
    fireEvent.click(symptoms)
    expect(symptoms).toHaveAttribute("aria-expanded", "true")
    expect(screen.getByText("sign one")).toBeInTheDocument()
    expect(within(card).getByRole("link", { name: "112" })).toHaveAttribute("href", "tel:112")
    fireEvent.click(within(card).getByRole("button", { name: /treatment\s*1 point/i }))
    expect(screen.queryByText("sign one")).toBeNull()
    expect(screen.getByText("Only an invented one.")).toBeInTheDocument()
  })
  it("lists each source once, closed, and a citation mark opens its passages", () => {
    render(<AssistantMessage r={ANSWER} idPrefix="m" />)
    const sources = screen.getByRole("region", { name: "Sources" })
    expect(within(sources).getAllByRole("listitem")).toHaveLength(2)
    expect(within(sources).getAllByText("Not yet clinically reviewed")).toHaveLength(2)
    expect(screen.queryByText("Passage B1")).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "Show source 1" }))
    expect(screen.getByText("Passage A1")).toBeInTheDocument()
    expect(screen.getByText("Passage B1")).toBeInTheDocument()
  })
  it("copies the closed topics too", () => { expect(plainText(ANSWER)).toContain("sign two") })
  it("answers a greeting with questions to choose from and no sources", () => {
    const onAsk = vi.fn()
    render(<AssistantMessage idPrefix="m" onAsk={onAsk} r={{ ...base, mode: "conversation", citations: [], blocks: [{ type: "conversation", kind: "greeting",
      text: "Hello!", emergency: null, suggestions: [{ text: "What is LDL?" }] }] }} />)
    expect(screen.queryByRole("region", { name: "Sources" })).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: "What is LDL?" }))
    expect(onAsk).toHaveBeenCalledWith("What is LDL?")
  })
})

const row = (id: string, state: string, value: string | null = null) => ({ id, label: id, state, state_text: state === "missing" ? "Not recorded" : "Reported by you",
  value, source: null, verification_status: null })
const CTX: Ctx = { status: "ok", consents: {}, vitals: [{ label: "Weight", value: "70", unit: "kg", date: "2026-01-02", source: "x", verification_status: "not_verified",
  limitations: [] }], lab_reports: [], history: [row("Diabetes", "missing"), row("Stroke", "reported_absent")], lifestyle: [row("Sleep", "available", "7")],
  missing: [{ label: "Height", state: "not_recorded" }], notes: ["Missing information is shown as missing and never treated as normal."] }

describe("health context", () => {
  it("shows how much is recorded and opens details on request, without judging", () => {
    const { container } = render(<ContextPanel data={CTX} loading={false} />)
    expect(screen.getByRole("button", { name: /vital signs\s*1 of 6 recorded/i })).toHaveAttribute("aria-expanded", "false")
    expect(screen.getByRole("button", { name: /history\s*1 of 2 recorded/i })).toBeInTheDocument()
    expect(screen.queryByText("Weight")).toBeNull()
    fireEvent.click(screen.getByRole("button", { name: /vital signs/i }))
    expect(screen.getByText("Weight")).toBeInTheDocument()
    expect(screen.getByText("1 not recorded")).toBeInTheDocument()
    expect(container.textContent).not.toMatch(/\b(good|poor|normal range|healthy|risk)\b/i)
  })
})
