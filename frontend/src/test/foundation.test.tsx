/// <reference types="node" />
// UX-01: shared health parts, per-language texts, menu order and the word and colour rule. All records are INVENTED.
import { readFileSync } from "node:fs" // the test settings empty imported style sheets
import { afterEach, describe, expect, it } from "vitest"
import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { Locked, RangeLine, ReviewState, StatePanel, ValueCard, type PanelState } from "@/components/health"
import { groupsFor, NAV } from "@/components/shell/nav"
import { core, medical, ui } from "@/i18n/en"
import { EN, MedicalText, resolve, TRANSLATIONS } from "@/lib/i18n"
import type { RangeUsed } from "@/lib/health"

afterEach(cleanup)
const r = (low: string | null, high: string | null, inclusive = true): RangeUsed => ({ low, high, low_inclusive: inclusive, high_inclusive: inclusive })
const part = (c: HTMLElement, name: string) => c.querySelector(`[data-part="${name}"]`)

describe("RangeLine", () => {
  it("draws no line without a range and says so", () => {
    const { container } = render(<RangeLine label="A" value="5" range={null} />)
    expect(container.querySelector("svg")).toBeNull()
    expect(screen.getByText(/No range was printed on this report/)).toBeInTheDocument()
  })
  it("draws the band of this report, one-sided ones up to the edge, with the server's words", () => {
    const { container } = render(<RangeLine label="Invented" value="212" unit="mg/dL" range={r(null, "200", false)} reportedRange="<200" comparison="above" />)
    const band = part(container, "band")!
    expect(band.getAttribute("x")).toBe("8")
    expect(screen.getByText("Above the printed range")).toBeInTheDocument()
    expect(screen.getByText("Printed on this report: <200")).toBeInTheDocument()
    expect(screen.getByRole("img").getAttribute("aria-label")).toBe("Invented: 212 mg/dL. Printed on this report: <200. Above the printed range")
  })
  it("never works out a comparison itself and uses one marker wherever the value falls", () => {
    const a = render(<RangeLine label="A" value="5" range={r("4", "6")} />)
    const inside = part(a.container, "marker")!.getAttribute("fill")
    expect(a.container.textContent).not.toMatch(/Above|Below|Within/)
    cleanup()
    const b = render(<RangeLine label="A" value="60" range={r("4", "6")} />)
    expect(part(b.container, "marker")!.getAttribute("fill")).toBe(inside)
  })
  it("says in words when the result is not a number", () => {
    const { container } = render(<RangeLine label="A" value="Positive" range={r("0", "1")} reportedRange="0 - 1" />)
    expect(container.querySelector("svg")).toBeNull()
    expect(container.textContent).toContain("the result is not a number")
  })
})

describe("states and cards", () => {
  it("gives every state its own words, icon and border", () => {
    const states: PanelState[] = ["loading", "empty", "not_known", "not_measured", "not_comparable", "locked", "not_reviewed", "error", "offline"]
    const { container } = render(<>{states.map((s) => <StatePanel key={s} state={s} />)}</>)
    const panels = [...container.querySelectorAll("[data-state]")]
    for (const of of [(p: Element) => p.querySelector("h3")!.textContent, (p: Element) => p.querySelector("svg")!.getAttribute("class")!.replace(/ (mt-0\.5|size-5|shrink-0|animate-spin|motion-reduce:animate-none)/g, ""),
      (p: Element) => p.textContent, (p: Element) => p.className])
      expect(new Set(panels.map(of)).size).toBe(states.length)
    expect(screen.getByRole("alert").textContent).toContain("112")
  })
  it("says of a switched-off function that it says nothing about health", () => {
    render(<Locked name="Vital Score" reason="No approved configuration." />)
    expect(screen.getByRole("heading", { name: "Vital Score is switched off" })).toBeInTheDocument()
    expect(screen.getByText("This says nothing about your health.")).toBeInTheDocument()
  })
  it("shows source, date and confirmation at once and the rest on click", () => {
    render(<ValueCard name="Invented test" value="7.4" unit="g/dL" range={r("4", "6")} reportedRange="4 - 6" comparison="above"
      date="2026-01-15" source="Invented Laboratory, page 1" confirmed={false}>More words</ValueCard>)
    expect(screen.getByText("Invented Laboratory, page 1")).toBeInTheDocument()
    expect(screen.getByText("Not confirmed yet")).toBeInTheDocument()
    expect(screen.getAllByText("Above the printed range")).toHaveLength(1)
    expect(screen.queryByText("More words")).toBeNull()
    const b = screen.getByRole("button", { name: "Details of Invented test" })
    expect(b).toHaveAttribute("aria-expanded", "false")
    fireEvent.click(b)
    expect(b).toHaveAttribute("aria-expanded", "true")
    expect(screen.getByText("More words")).toBeInTheDocument()
  })
  it("names the three review states", () => {
    render(<><ReviewState state="reviewed" /><ReviewState state="draft" /><ReviewState state="not_reviewed" /></>)
    for (const w of ["Reviewed", "Draft, not reviewed", "Not reviewed"]) expect(screen.getByText(w)).toBeInTheDocument()
  })
})

// Every source file of the interface, as text.
const SOURCES = import.meta.glob<string>(["../**/*.{ts,tsx}", "!../test/**", "!../lib/api.generated.ts"], { query: "?raw", import: "default", eager: true })

describe("texts per language", () => {
  it("has an English text for every key the pages ask for", () => {
    const missing: string[] = []
    for (const [file, src] of Object.entries(SOURCES))
      for (const m of src.matchAll(/(?:\bt\(|\bk=|\b(?:title|body): )["']([a-z]+(?:\.[A-Za-z_-]+)+)["']/g))
        if (!(m[1] in EN)) missing.push(`${file}: ${m[1]}`)
    expect(missing).toEqual([])
  })
  it("has no unknown or empty key in a language file, and no key in two groups", () => {
    for (const t of Object.values(TRANSLATIONS)) for (const [k, v] of Object.entries(t)) {
      expect(EN).toHaveProperty([k])
      expect(v!.text.trim()).not.toBe("")
    }
    expect(Object.keys(EN)).toHaveLength(Object.keys(core).length + Object.keys(ui).length + Object.keys(medical).length)
  })
  it("shows a draft of an interface word but medical text only when approved", () => {
    const table = (state: "draft" | "translated" | "approved") => ({ hi: { "theme.light": { text: "U", state: "draft" as const },
      "health.locked.nothing": { text: "M", state } } })
    expect(resolve("hi", "theme.light", undefined, table("draft"))).toEqual({ text: "U", lang: "hi", fallback: false })
    for (const s of ["draft", "translated"] as const)
      expect(resolve("hi", "health.locked.nothing", undefined, table(s))).toEqual({ text: medical["health.locked.nothing"], lang: "en", fallback: true })
    expect(resolve("hi", "health.locked.nothing", undefined, table("approved")).text).toBe("M")
    expect(resolve("te", "theme.dark").fallback).toBe(true)
    expect(resolve("en", "theme.button", { theme: "dark" }).text).toBe("Theme: dark. Change theme")
  })
  it("says so when medical text is English in another language", () => {
    localStorage.setItem("pv-ui-language", "en")
    const { container } = render(<MedicalText k="health.locked.nothing" />)
    expect(container.textContent).toBe(medical["health.locked.nothing"])
  })
})

describe("menu order", () => {
  it("puts staff pages first for staff and leaves it as it was for patients", () => {
    expect(groupsFor(["patient"]).map((g) => g.key)).toEqual(["me", "prevention", "learn", "account"])
    for (const role of ["clinician", "admin"]) expect(groupsFor([role]).map((g) => g.key)).toEqual(["staff", "me", "prevention", "learn", "account"])
    expect(groupsFor(undefined)[0].items.map((i) => i.key)).toEqual(NAV.slice(0, 8).map((i) => i.key))
    expect(groupsFor(["admin"]).flatMap((g) => g.items).map((i) => i.href)).not.toContain("/dev/catalogue")
  })
})

// The 2.0 rule: no word that judges a person's results and no green for "within range". Sentences that deny such a
// judgement are listed here word for word; anything new needs the same care before it is added.
const ALLOWED = [
  "Missing information is never treated as normal or as a sign of\n          poor health", "does not prove good health", "not proof of good health",
  "is not treated as a good or a bad result", "does not by itself mean good health", "does not show whether an organ is healthy",
  "decide whether a result is normal", "does not mean anything was normal",
  "Delete for good",
]
const HEALTH = Object.entries(SOURCES).filter(([f]) => /components\/(health\/|assessment)|i18n\/en|pages\/(Overview|Labs|Trends|Heart|Body|VitalScore|Risks|HealthProfile|CarePlan|DataQuality|Programs|Vita|Catalogue)/.test(f))
const code = (src: string) => src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1")

describe("words and colours of health status", () => {
  it("looks at the health parts and pages", () => expect(HEALTH.length).toBeGreaterThan(30))
  it("uses no judging word", () => {
    const found: string[] = []
    for (const [file, src] of HEALTH) {
      let text = code(src)
      for (const a of ALLOWED) text = text.split(a).join("").split(a.replace(/\s+/g, " ")).join("")
      for (const m of text.matchAll(/(?<![-\w.])(healthy|unhealthy|healthier|normal|abnormal|good|bad|optimal|excellent|poor|great|ideal)(?![-\w])/gi))
        found.push(`${file}: …${text.slice(Math.max(0, m.index - 50), m.index + 30).replace(/\s+/g, " ")}…`)
    }
    expect(found).toEqual([])
  })
  it("uses no green token in a health status", () => {
    for (const [file, src] of HEALTH) expect(code(src), file).not.toMatch(/(?:-|\b)(success|green|emerald|lime|teal)(?:-\d+)?\b(?![\w])/i)
    const css = readFileSync("src/styles/tokens.css", "utf8")
    const within = [...css.matchAll(/--status-within[a-z-]*:\s*#([0-9A-Fa-f]{6})/g)].map((m) => [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16)))
    expect(within).toHaveLength(6)
    for (const [red, green, blue] of within) expect(blue, `${red},${green},${blue}`).toBeGreaterThan(green) // blue-grey, not green
  })
})
