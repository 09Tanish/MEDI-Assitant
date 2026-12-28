// Shared display of measured engineering evidence (components/evidence.tsx).
import { area } from "@/i18n/page"

export const evidence = area("evidence", {
  yes: "Yes", no: "No", previous: "Previous{what}", next: "Next{what}", rows: "rows", range: "{from} to {to} of {total}",
  action: "Action", statusCaption: "Capability status levels", capability: "Capability", use: "Use", gates: "Gates",
  gatesOf: "{passed} of {required}", run: "Run", path: "Path", metric: "Metric", result: "Result",
}, {
  notMeasured: "not measured",
  withCi: "{value}% ({k}/{n}, 95% CI {low}–{high}%)",
  withoutCi: "{value}% ({k}/{n})",
  notProven: "What is not proven",
  implemented: "Implemented", technical: "Technical verification", clinicalReview: "Clinical review",
  clinicalValidation: "Clinical validation", authorised: "Authorised",
  emergencyCaption: "Emergency detection runs", sensitivity: "Sensitivity", specificity: "Specificity",
  missed: "Missed emergencies",
  claimCaption: "Claim verification", claimSet: "Set and run", rejected: "Adversarial claims rejected",
  wronglyRejected: "Faithful claims wrongly rejected",
  labNotMeasured: "Not measured.", labCaption: "Lab extraction challenge",
})
