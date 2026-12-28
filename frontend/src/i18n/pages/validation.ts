// Validation status (public) and the safety-concern form.
import { area } from "@/i18n/page"

export const validation = area("validation", {
  title: "Validation status", eyebrow: "Assurance", chooseOne: "Choose one", send: "Send report",
  whatDashboard: "The validation dashboard", item: "Item", count: "Count", registers: "Registers and reviews",
  registerCaption: "Register counts", signIn: "Sign in",
}, {
  kind: "What kind of problem?",
  cat_missed_emergency: "Missed emergency", cat_false_emergency: "False emergency",
  cat_incorrect_information: "Incorrect information", cat_lab_extraction_error: "Lab extraction error",
  cat_privacy_concern: "Privacy concern", cat_security_concern: "Security concern", cat_usability: "Usability",
  cat_other: "Other",
  harm: "Did anyone come to harm?",
  sev_unsure: "Unsure", sev_no_harm: "No harm", sev_potential_harm: "Potential harm", sev_harm_occurred: "Harm occurred",
  whatHappened: "What happened? Please do not include names or contact details.",
  emergency: "Emergency",
  callNow: "Call {number} now.",
  pageText: "What has been measured, on which test sets, and what has not. Engineering measurements are not clinical validation.",
  notProven: "No figure on this page is clinical validation. The test sets were written and labelled by the developers, not by clinicians, and no study with patients or users has been done.",
  capability: "Capability status", capabilityText: "A capability is authorised only when all its release gates pass.",
  detection: "Emergency detection",
  detectionText: "Developer-authored and developer-labelled messages; not clinician-labelled. Post-fix runs are not independent.",
  claims: "Claim verification", lab: "Lab extraction (synthetic challenge set)",
  claimsTotal: "Claims in the register", claimsEligible: "Claims eligible for release", hazards: "Hazards in the register",
  openHazards: "Open hazards", incidents: "Incident reports", decisions: "Review decisions recorded",
  pairs: "Reviewer pairs with agreement measured",
  concern: "Report a safety concern",
  concernText: "Reports are reviewed by the safety team. They are not monitored in real time: if anyone is in danger now, call 112.",
  signInToReport: "Sign in to report a concern.",
})
