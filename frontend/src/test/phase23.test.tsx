// Phase 23: the heart-health panel explains availability and missing inputs. It shows no number unless the server sends one.
import { afterEach, describe, expect, it } from "vitest"
import { cleanup, render, screen } from "@testing-library/react"
import { CardioMethodologyView, type CardioAssessment } from "@/components/health/CardioMethodology"

const model = (over = {}) => ({
  model_id: "globorisk_office_india", name: "Globorisk office", category: "risk_prediction", state: "unapproved_methodology",
  state_text: "Not approved by a clinician.", inputs_required: ["age", "cardiovascular_history"],
  inputs_missing: ["cardiovascular_history"], inputs_not_usable: {}, applicability_problems: [],
  indian_applicability: "One small rural study.", limitations: [], estimate: null, ...over })
const data = (over = {}): CardioAssessment => ({
  inputs: { age: { status: "available" }, cardiovascular_history: { status: "missing" } }, models: [model(over)],
  cardiac_arrest_note: "No model here predicts cardiac arrest. Call 112.", notes: [] })

describe("CardioMethodology", () => {
  afterEach(cleanup)

  it("shows no number, gauge or meter without an approved estimate", () => {
    const { container } = render(<CardioMethodologyView data={data()} />)
    expect(screen.getByText("No heart-risk estimate is shown")).toBeInTheDocument()
    expect(container.textContent).not.toMatch(/\d+(\.\d+)?\s*%/)
    expect(screen.queryByRole("meter")).toBeNull()
    expect(screen.queryByRole("progressbar")).toBeNull()
  })

  it("names missing information without judging it, and keeps the emergency number", () => {
    render(<CardioMethodologyView data={data()} />)
    expect(screen.getByText("Past heart disease or stroke")).toBeInTheDocument()
    expect(screen.getByText("Not recorded")).toBeInTheDocument()
    expect(screen.getByText(/never treated as normal/)).toBeInTheDocument()
    expect(screen.getByText(/Call 112/)).toBeInTheDocument()
  })

  it("shows a server estimate with its horizon and population limits", () => {
    render(<CardioMethodologyView data={data({ state: "estimate_available", estimate: { risk_percent_1dp: 11.5,
      horizon_years: 10, outcome: "Heart attack or stroke", model_version: "t", confidence_interval_note: "Point estimate only." } })} />)
    expect(screen.getByText(/11.5% over 10 years/)).toBeInTheDocument()
    expect(screen.getByText(/One small rural study/, { selector: "div" })).toBeInTheDocument()
  })
})
