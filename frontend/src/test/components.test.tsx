import { describe, expect, it, vi, beforeEach } from "vitest"
import { fireEvent, render, screen } from "@testing-library/react"
import { EmergencyPanel } from "@/components/vita/EmergencyPanel"
import { CitationCard } from "@/components/vita/Citations"
import { Composer, MAX_CHARS } from "@/components/vita/Composer"
import { navFor, NAV } from "@/components/shell/nav"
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
    const { container } = render(<ul><CitationCard c={withScore} idPrefix="t" /></ul>)
    const text = container.textContent ?? ""
    expect(text).toContain("Synthetic source")
    expect(text).toContain("Synthetic Org")
    expect(text).toContain("Published 2024-01-01")
    expect(text).toContain("Population: adults")
    expect(text).toContain("Adults only")
    expect(text).not.toMatch(/0\.93|93 ?%|confidence|similarity/i)
    expect(screen.getByRole("link", { name: /open original source/i })).toHaveAttribute("rel", "noopener noreferrer")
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
})

describe("navigation", () => {
  it("lists the Phase 10 destinations and only shows staff pages to staff roles", () => {
    expect(NAV.map((n) => n.label)).toEqual(["Overview", "VITA AI", "Lab reports", "Vital Score", "Risk insights",
      "Health profile", "Preventive programs", "Medical knowledge", "Settings"])
    expect(navFor([])).toEqual([])
    expect(navFor(["user"])).toEqual([])
    expect(navFor(["clinician"]).map((n) => n.key)).toEqual(["validation", "review"])
    expect(navFor(["admin"]).map((n) => n.key)).toEqual(["validation", "review", "knowledge-admin"])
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
