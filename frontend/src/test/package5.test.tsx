// Audit package 5: a list quoted from a source is shown as a list, and every sentence keeps its source mark.
import { afterEach, describe, expect, it } from "vitest"
import { cleanup, render, screen, within } from "@testing-library/react"
import { AnswerText, splitQuote } from "@/components/AnswerText"

describe("AnswerText", () => {
  afterEach(cleanup)

  it("shows list items as list items after their introduction", () => {
    render(<AnswerText sentences={[{ text: "It may vary.", citations: [1] },
      { text: "Signs include:\n• Thirst\n• Tiredness", citations: [2] }, { text: "Ask your doctor.", citations: [2] }]}
      cite={(n) => <button type="button">{`Source ${n}`}</button>} />)
    const items = within(screen.getByRole("list")).getAllByRole("listitem").map((x) => x.textContent)
    expect(items).toEqual(["Thirst", "Tiredness"])
    expect(screen.getAllByRole("button")).toHaveLength(3)
    expect(screen.queryByText(/•/)).toBeNull()
  })

  it("leaves a plain sentence alone", () => {
    expect(splitQuote("Asthma is a lung disease.")).toEqual({ lead: "Asthma is a lung disease.", items: [] })
  })
})
