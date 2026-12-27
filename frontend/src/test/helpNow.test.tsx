import { cleanup, render, screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it } from "vitest"
import { ErrorBoundary } from "@/components/ErrorBoundary"
import { HelpNow, helpStays } from "@/components/HelpNow"
import { AssistantMessage } from "@/components/vita/AssistantMessage"
import type { VitaResponse } from "@/lib/types"

const refused = (reason: string) => ({ mode: "refused", status: "refused", blocks: [], citations: [], personal_context_used: false,
  generation: {}, disclaimer: "", refusal: { reason } }) as VitaResponse
const numbers = (el: HTMLElement) => within(el).getAllByRole("link").map((a) => a.getAttribute("href"))

afterEach(cleanup)

describe("help that needs no recognition (AI-04)", () => {
  it("offers both numbers and no way to close it", () => {
    for (const lasting of [false, true]) {
      const { unmount } = render(<HelpNow lasting={lasting} />)
      const box = screen.getByRole("region", { name: "Help now" })
      expect(numbers(box)).toEqual(["tel:112", "tel:14416"])
      expect(within(box).queryByRole("button")).toBeNull()
      unmount()
    }
  })
  it("stays prominent after the first emergency reply, whatever follows", () => {
    const plain = { response: { mode: "general_education" } }
    expect(helpStays([{}, plain])).toBe(false)
    expect(helpStays([plain, { response: { mode: "emergency" } }, plain, {}])).toBe(true)
    expect(helpStays([])).toBe(false)
  })
  it("is prominent after a message that got no answer, because nothing has checked it", () => {
    expect(helpStays([{ error: "VITA could not answer just now." }, { response: { mode: "general_education" } }])).toBe(true)
  })
  it("shows both numbers when a page fails", () => {
    const Broken = () => { throw new Error("x") }
    const quiet = console.error; console.error = () => {}
    render(<ErrorBoundary><Broken /></ErrorBoundary>)
    console.error = quiet
    expect(numbers(screen.getByRole("alert"))).toEqual(expect.arrayContaining(["tel:112", "tel:14416"]))
  })
})

describe("questions about changing a medicine", () => {
  it.each(["dosage", "stop_medication", "prescribe"])("%s: says who can answer", (reason) => {
    render(<AssistantMessage r={refused(reason)} idPrefix="t" />)
    const box = screen.getByRole("region", { name: "Who can answer this" })
    expect(box).toHaveTextContent("pharmacist")
    expect(numbers(box)).toEqual(["tel:112", "/care-plan?add=question"])   // the question itself is never put in an address
  })
  it("is not shown for other refusals", () => {
    render(<AssistantMessage r={refused("prompt_injection")} idPrefix="t" />)
    expect(screen.queryByRole("region", { name: "Who can answer this" })).toBeNull()
  })
})
