// Phase 13 release policy for unreviewed medical illustrations: shown only when the server says
// research_labelled, and then always with the "not clinically reviewed" label.
import { afterEach, describe, expect, it } from "vitest"
import { render, screen } from "@testing-library/react"
import { MedicalIllustration, illustrationFor, unreviewedIllustrationsAllowed } from "@/components/health/MedicalIllustration"

function setPolicy(value: string | null) {
  document.getElementById("root")?.remove()
  const root = document.createElement("div")
  root.id = "root"
  if (value !== null) root.dataset.illustrations = value
  document.body.appendChild(root)
}

afterEach(() => document.getElementById("root")?.remove())

describe("unreviewed illustration policy", () => {
  it("hides unreviewed illustrations when the policy is off or missing", () => {
    for (const policy of ["off", null]) {
      setPolicy(policy)
      expect(unreviewedIllustrationsAllowed()).toBe(false)
      expect(illustrationFor("ldl_cholesterol")).toBeNull()
      const { container } = render(<MedicalIllustration id="artery-wall" />)
      expect(container.querySelector("img")).toBeNull()
    }
  })

  it("shows them, labelled, in research / demonstration builds", () => {
    setPolicy("research_labelled")
    expect(illustrationFor("ldl_cholesterol")).toBe("artery-wall")
    render(<MedicalIllustration id="artery-wall" />)
    expect(screen.getByText(/Illustration only: not clinically reviewed/)).toBeTruthy()
  })
})

describe("Phase 18 condition topics map to illustrations", () => {
  it("finds an illustration by knowledge condition id only when the policy allows unreviewed images", () => {
    setPolicy("off")
    expect(illustrationFor("cardiac_arrest")).toBeNull()
    setPolicy("research_labelled")
    for (const condition of ["cardiac_arrest", "heart_attack", "dyslipidemia", "peripheral_arterial_disease",
      "venous_thromboembolism", "parkinsons_disease"]) {
      expect(illustrationFor(condition)).not.toBeNull()
    }
    expect(illustrationFor("not_a_condition")).toBeNull()
  })
})
