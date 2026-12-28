// Phase 19: partial, corrected and withheld answers say so; sources for other languages are neither answer nor translation.
import { afterEach, describe, expect, it } from "vitest"
import { cleanup, render, screen, fireEvent } from "@testing-library/react"
import { AnswerNotes, RelatedSources } from "@/components/AnswerNotes"

const src = (over = {}) => ({ title: "High Blood Pressure", organization: "NHLBI", source_url: "https://example.test/a",
  review_status: "pending_review", language: "en", ...over })

describe("AnswerNotes", () => {
  afterEach(cleanup)

  it("renders nothing for a complete answer", () => {
    const { container } = render(<AnswerNotes premise={null} limitations={[]} abstention={null} />)
    expect(container).toBeEmptyDOMElement()
  })

  it("shows the premise notice, the limitation and the reason for abstaining with next steps", () => {
    render(<AnswerNotes premise="This answer does not confirm it." limitations={["This is a partial answer."]}
      abstention={{ reason: "no_evidence", explanation: "No source passed.", next_steps: ["Name the condition."] }} />)
    expect(screen.getByText(/does not confirm it/)).toBeInTheDocument()
    expect(screen.getByText(/partial answer/)).toBeInTheDocument()
    expect(screen.getByText("No source passed.")).toBeInTheDocument()
    expect(screen.getByText("Name the condition.")).toBeInTheDocument()
  })
})

describe("RelatedSources", () => {
  afterEach(cleanup)

  it("links web sources only and keeps the note", () => {
    render(<RelatedSources items={[src(), src({ title: "Bad link", source_url: "javascript:alert(1)" })]}
      note="Not a translation or an answer." />)
    expect(screen.queryByRole("link")).toBeNull()        // UX-06: the notice before leaving comes first
    fireEvent.click(screen.getByRole("button", { name: /open original source/i }))     // the bad address offers nothing
    expect(screen.getAllByRole("link")).toHaveLength(1)
    expect(screen.getByText("Bad link", { exact: false })).toBeInTheDocument()
    expect(screen.getByText("Not a translation or an answer.")).toBeInTheDocument()
  })

  it("renders nothing without sources", () => {
    const { container } = render(<RelatedSources items={[]} note="x" />)
    expect(container).toBeEmptyDOMElement()
  })
})
