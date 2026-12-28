import { describe, expect, it, vi, beforeEach } from "vitest"
import { fireEvent, render, screen } from "@testing-library/react"
import { EmergencyPanel } from "@/components/vita/EmergencyPanel"
import { CitationCard } from "@/components/vita/Citations"
import { Composer, MAX_CHARS } from "@/components/vita/Composer"
import { ALL_ITEMS, groupsFor, MOBILE_ITEMS, navFor, NAV } from "@/components/shell/nav"
import { applyTheme, storedTheme } from "@/lib/theme"
import type { Citation, EmergencyInfo } from "@/lib/types"
import { Logo, logoSupplied } from "@/brand/Logo"

const EMERGENCY: EmergencyInfo = {
  call: "112", call_label: "India emergency number", outside_india: "Outside India, call your local number.",
  mental_health: { name: "Tele-MANAS", number: "14416", alt_number: "1-800-891-4416", label: "mental-health line" },
  pathway: "emergency",
}

describe("EmergencyPanel", () => {
  it("is an expanded alert with dialable 112 and Tele-MANAS links", () => {
    render(<EmergencyPanel info={EMERGENCY} response={{ title: "Seek emergency care now", blocks: [] } as never} />)
    const panel = screen.getByRole("alert")
    expect(panel).toHaveTextContent("Seek emergency care now")
    const links = screen.getAllByRole("link")
    expect(links.map((a) => a.getAttribute("href"))).toEqual(["tel:112", "tel:14416"])
    expect(panel.querySelector("details, [data-state=closed]")).toBeNull()
  })
})

const CITATION: Citation = {
  n: 1, chunk_id: "c1", doc_key: "d", version: 1, title: "Synthetic source", organization: "Synthetic Org",
  source_url: "https://example.org/x", review_status: "approved", excerpt: "Synthetic passage text.",
  publication_date: "2024-01-01", population: "adults", applicability: "Adults only",
}

describe("CitationCard", () => {
  it("shows provenance and never a similarity or confidence figure", () => {
    const withScore = { ...CITATION, score: 0.93, similarity: 0.93 } as unknown as Citation
    const { container } = render(<ul><CitationCard c={withScore} idPrefix="t" open /></ul>)
    const text = container.textContent ?? ""
    expect(text).toContain("Synthetic source")
    expect(text).toContain("Synthetic Org")
    expect(text).toContain("Published 2024-01-01")
    expect(text).toContain("Population: adults")
    expect(text).toContain("Adults only")
    expect(text).not.toMatch(/0\.93|93 ?%|confidence|similarity/i)
    fireEvent.click(screen.getByRole("button", { name: /open original source/i }))     // UX-06: a notice comes first
    expect(screen.getByRole("link", { name: /continue to the source/i })).toHaveAttribute("rel", "noopener noreferrer")
  })
})

describe("Composer", () => {
  it("sends trimmed text on Enter and blocks over-long input", () => {
    const onSend = vi.fn()
    render(<Composer onSend={onSend} busy={false} personal={false} setPersonal={() => {}} personalAvailable />)
    const box = screen.getByLabelText("Message VITA")
    fireEvent.change(box, { target: { value: "  What is LDL?  " } })
    fireEvent.keyDown(box, { key: "Enter" })
    expect(onSend).toHaveBeenCalledWith("What is LDL?")
    fireEvent.change(box, { target: { value: "x".repeat(MAX_CHARS + 1) } })
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled()
    expect(screen.getByText(/too long/)).toBeInTheDocument()
  })

  it("labels the personal-records switch as off when consent is missing", () => {
    render(<Composer onSend={() => {}} busy={false} personal={false} setPersonal={() => {}} personalAvailable={false} />)
    expect(screen.getByText(/Use my records \(off: consent needed\)/)).toBeInTheDocument()
  })

  it("does not ask for consent when a release gate, not the person, keeps personal answers off", () => {
    const { container } = render(<Composer onSend={() => {}} busy={false} personal setPersonal={() => {}}
      personalAvailable={false} offReason="release_gate:not_approved" />)
    expect(container).toHaveTextContent("Use my records (not available yet)")
    expect(container).not.toHaveTextContent("consent needed")
  })
})

describe("navigation", () => {
  it("lists the Phase 12 destinations and only shows staff pages to staff roles", () => {
    expect(NAV.map((n) => n.label)).toEqual(["Home", "My Reports", "My Trends", "VITA AI", "Heart Health", "Care Plan",
      "Health Profile", "Data Quality", "Vital Score", "Risk Insights", "Preventive Programs", "My Body", "Medical Knowledge", "Settings"])
    // Not built, so not shown.
    for (const reserved of ["My Journey", "My Doctor"]) expect(ALL_ITEMS.map((i) => i.label)).not.toContain(reserved)
    expect(navFor([])).toEqual([])
    expect(navFor(["user"])).toEqual([])
    expect(navFor(["clinician"]).map((n) => n.key)).toEqual(["workspace", "review", "suspension", "invitations", "validation", "knowledge-admin"])
    expect(navFor(["admin"]).map((n) => n.key)).toEqual(["workspace", "review", "suspension", "invitations", "validation", "research", "knowledge-admin"])
    expect(groupsFor(["user"]).map((g) => g.key)).not.toContain("staff")
    expect(MOBILE_ITEMS.length).toBeLessThanOrEqual(5)
  })
})

describe("theme", () => {
  beforeEach(() => localStorage.clear())
  it("defaults to system and toggles the dark class", () => {
    expect(storedTheme()).toBe("system")
    localStorage.setItem("pv-theme", "bogus")
    expect(storedTheme()).toBe("system")
    applyTheme("dark")
    expect(document.documentElement.classList.contains("dark")).toBe(true)
    applyTheme("light")
    expect(document.documentElement.classList.contains("dark")).toBe(false)
  })
})

describe("Logo", () => {
  it("renders only the supplied artwork, with one accessible name", () => {
    expect(logoSupplied).toBe(true)
    for (const variant of ["full", "symbol", "inline"] as const) {
      const { unmount, container } = render(<Logo variant={variant} size={30} />)
      expect(screen.getByRole("img", { name: "PreventVital" })).toBeInTheDocument()
      const srcs = [...container.querySelectorAll("img")].map((i) => i.getAttribute("src"))
      expect(srcs.length).toBeGreaterThan(0)
      for (const s of srcs) expect(s).toMatch(/^\/static\/app\/brand\/preventvital-(logo|symbol|wordmark)\.png$/)
      expect(container.querySelector("svg")).toBeNull()
      unmount()
    }
  })
})

describe("RecordsUsed (Phase 11)", () => {
  it("lists record groups and tool statuses without values or reasoning", async () => {
    const { RecordsUsed } = await import("@/components/vita/RecordsUsed")
    const { container } = render(<RecordsUsed
      records={[{ group: "vital_signs", label: "Vital signs", count: 2, latest_date: "2026-12-05T02:30:00+00:00",
        link: "/health-profile" }]}
      tools={[{ call_id: "T1", tool: "get_vital_signs", title: "Vital signs", status: "ok", reason: null,
        personal: true, items: 2, evidence: 0, missing: 0, duration_ms: 3 },
      { call_id: "T2", tool: "get_lab_reports", title: "Laboratory reports", status: "refused",
        reason: "consent_missing:lab_report_processing", personal: true, items: 0, evidence: 0, missing: 0,
        duration_ms: 1 }]} />)
    const text = container.textContent ?? ""
    expect(text).toContain("Which of my records were used (1)")
    expect(text).toContain("latest 2026-12-05")
    expect(text).toContain("needs the lab report processing consent")
    expect(screen.getByRole("link", { name: "Vital signs" })).toHaveAttribute("href", "/health-profile")
    expect(text).not.toMatch(/126|reasoning|thought/i)
  })

  it("renders nothing when no record or tool was used", async () => {
    const { RecordsUsed } = await import("@/components/vita/RecordsUsed")
    const { container } = render(<RecordsUsed records={[]} tools={[]} />)
    expect(container.innerHTML).toBe("")
  })
})

describe("Research preview block (Phase 11)", () => {
  it("is labelled as a research preview and shows which facts each sentence used", async () => {
    const { AssistantMessage } = await import("@/components/vita/AssistantMessage")
    render(<AssistantMessage idPrefix="g" r={{
      mode: "health_history", status: "answered", citations: [], personal_context_used: true, generation: {},
      disclaimer: "", records_used: [], tools_used: [],
      blocks: [{ type: "generated_answer", label: "Research preview: not clinically approved.", evidence: [],
        sentences: [{ text: "Your latest blood pressure was 126/80 mmHg.", evidence: [],
          facts: [{ fact_id: "T1.1", label: "Blood pressure", value: "126/80", unit: "mmHg",
            date: "2026-12-05", source: "self_reported" }] }] }],
    }} />)
    const block = screen.getByRole("region", { name: "Research preview" })
    expect(block).toHaveTextContent("Research preview")
    expect(block).toHaveTextContent("not clinically approved")
    expect(block).toHaveTextContent("Blood pressure")
  })
})
