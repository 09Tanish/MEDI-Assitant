import { area } from "@/i18n/page"

export const risks = area("risks", {
  title: "Risk Insights",
  heading: "Risk insights",
  eyebrow: "Prevention",
  sources: "Sources",
}, {
  "state.rule_matched": "Flagged for follow-up",
  "state.rule_not_matched": "Conditions not met (not an all-clear)",
  "state.insufficient_data": "Not enough information",
  "state.not_applicable": "Does not apply to your profile",
  "state.clinical_configuration_unavailable": "No approved rule",
  readByRule: "Confirmed results read by this rule",
  conditionsMet: "Conditions met",
  followUp: "Follow-up guidance (from the approved rule)",
  limitations: "Limitations",
  errorWhat: "Risk insights",
  unavailable: "Risk insights unavailable",
  evaluated: "Evaluated {date} · engine {version}.",
  neverRead: "Not in the test catalogue, so never read: {names}.",
  notEvaluated: "Not evaluated",
  noRuleFor: "No approved rule exists for: {names}. These were not evaluated, which says nothing about your health.",
  withoutRule: "Categories without an approved rule",
  questions: "Questions about your results?",
  askAbout: "my laboratory results",
  intro: "Patterns in your confirmed laboratory results that a clinician-approved rule marks for follow-up. They are not diagnoses, and a rule that did not match does not mean you have no health risk.",
  need: "risk insights",
})
