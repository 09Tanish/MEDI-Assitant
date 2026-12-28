// Shared pieces of the assessment pages (components/assessment.tsx).
import { area } from "@/i18n/page"

export const assessment = area("assessment", {
  result: "Result",
  asReported: "As reported",
  sampleDate: "Sample date",
  used: "Used",
}, {
  prompt: "Needs prompt attention",
  sourceLab: "Source: the laboratory's printed flag.",
  sourceRule: "Source: an approved critical-value rule.",
  unwell: "If you feel unwell now, call {phone}.",
  noSources: "No sources recorded.",
  wasUsed: "Used",
  notUsable: "Not usable",
  missing: "Missing or unusable information",
  required: "required",
  optional: "optional",
  missingItem: "{label} ({need}): {explanation}",
  reviewDemo: "Review status: synthetic demonstration, not clinically reviewed.",
  reviewApproved: "Review status: approved by {by} on {date}. Approval of a configuration is not a diagnosis.",
  anApprover: "an approver",
})
