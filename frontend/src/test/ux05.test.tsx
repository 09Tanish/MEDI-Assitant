// UX-05: the flat body explorer. The drawing and the numbered list choose the same part, by pointer and by keyboard.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it } from "vitest"
import { AnatomyExplorer, type Anatomy } from "@/components/health/AnatomyExplorer"

const source = { title: "Blood Flow", organization: "NHLBI", url: "https://example.org", publication_date: null, review_status: "pending_review" }
const place = { review_state: "unreviewed", sentence: null, sentence_status: "not_stored" }
const anatomy: Anatomy = { drawing: "heart", places: [
  { ...place, id: "a", number: 1, name: "Aorta", x: 50, y: 30, sentence: { quote: "Stored sentence.", source }, sentence_status: "available" },
  { ...place, id: "b", number: 2, name: "Left Atrium", x: 68, y: 45 },
  { ...place, id: "c", number: 3, name: "Mitral Valve", x: 63, y: 53, sentence_status: "no_eligible_source" }] }

function show(policy = "research_labelled") {
  const root = document.createElement("div")
  root.id = "root"
  root.dataset.illustrations = policy
  document.body.appendChild(root)
  return render(<AnatomyExplorer anatomy={anatomy} />)
}
const list = () => within(screen.getByRole("list", { name: "Numbered parts" }))
const drawing = () => within(screen.getByRole("group", { name: "Numbered places on the drawing" }))
const pressed = (n: RegExp) => [list(), drawing()].map((w) => w.getByRole("button", { name: n }).getAttribute("aria-pressed"))

afterEach(() => { cleanup(); document.getElementById("root")?.remove() })

describe("anatomy explorer", () => {
  it("selects the same part from the drawing and from the list, with its stored sentence", () => {
    show()
    expect(screen.getByText(/not been checked by an anatomist/)).toBeInTheDocument()
    fireEvent.click(drawing().getByRole("button", { name: "1. Aorta" }))
    expect(pressed(/Aorta/)).toEqual(["true", "true"])
    expect(screen.getByText("Stored sentence.")).toBeInTheDocument()
    expect(screen.getByText(/Not yet reviewed by a clinician/)).toBeInTheDocument()
    fireEvent.click(list().getByRole("button", { name: /Left Atrium/ }))
    expect(pressed(/Left Atrium/)).toEqual(["true", "true"])
    expect(pressed(/Aorta/)).toEqual(["false", "false"])
    expect(screen.getByText("No explanation is stored for this part yet.")).toBeInTheDocument()
    fireEvent.click(list().getByRole("button", { name: /Mitral/ }))
    expect(screen.getByText(/No reviewed source is available/)).toBeInTheDocument()
  })
  it("moves with the arrow keys, closes with Escape and keeps the focus on the part", () => {
    show()
    const first = list().getByRole("button", { name: /Aorta/ })
    first.focus()
    fireEvent.keyDown(first, { key: "ArrowDown" })
    expect(document.activeElement).toBe(list().getByRole("button", { name: /Left Atrium/ }))
    expect(pressed(/Left Atrium/)).toEqual(["true", "true"])
    fireEvent.keyDown(document.activeElement!, { key: "End" })
    fireEvent.keyDown(document.activeElement!, { key: "ArrowRight" })
    expect(pressed(/Aorta/)).toEqual(["true", "true"])
    const x = screen.getByRole("button", { name: "Close" })
    x.focus()
    fireEvent.keyDown(x, { key: "Escape" })
    expect(screen.queryByRole("button", { name: "Close" })).toBeNull()
    expect(pressed(/Aorta/)).toEqual(["false", "false"])
    expect(document.activeElement).toBe(first)
  })
  it("keeps the numbered list usable without a drawing", () => {
    show()
    fireEvent.error(screen.getByRole("img"))
    expect(screen.queryByRole("group", { name: "Numbered places on the drawing" })).toBeNull()
    expect(screen.getByText(/numbered list still works/)).toBeInTheDocument()
    fireEvent.click(list().getByRole("button", { name: /Aorta/ }))
    expect(screen.getByText("Stored sentence.")).toBeInTheDocument()
  })
  it("shows no unreviewed drawing where the build does not allow it", () => {
    show("off")
    expect(screen.queryByRole("img")).toBeNull()
    expect(list().getAllByRole("button")).toHaveLength(3)
  })
})
