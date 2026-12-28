// The Staff Workspace.
import { area } from "@/i18n/page"

export const workspace = area("workspace", {
  title: "Staff Workspace", eyebrow: "Clinical assurance", yes: "Yes", no: "No", none: "None", entries: "{n} entries",
  cardDocuments: "Library documents", cardQuality: "Data quality questions", cardReading: "Report reading",
  openReviews: "Open reviews", openQueue: "Open the review queue", incidents: "Incidents", locks: "Locks",
  whichFunctions: "Which functions", openStop: "Open the emergency stop", work: "Work waiting", allCounts: "All counts",
  openEvidence: "Open evidence review", openValidation: "Open validation status", registers: "Registers",
  drawings: "Drawings", id: "Id", severity: "Severity", status: "Status", forStaff: "For clinicians and administrators",
  whatWorkspace: "The workspace",
}, {
  notMeasured: "Not measured",
  hidden: "Fewer than 5 (hidden)",
  itemsWait: "{n} items wait for review.", noItemWaits: "No item waits for review.",
  onlyAdmins: "Only administrators see incident reports.",
  newIncidents: "{n} new incident reports wait to be sorted.", noIncident: "No new incident report.",
  concern: "Report a safety concern",
  stopUnknown: "The state of the emergency stop is not known.",
  stopped: "The service or a part of it is switched off.",
  notStopped: "Nothing is switched off by the emergency stop.",
  releaseUnknown: "The release state is not known.",
  locked: "{n} of {total} functions have not passed their release gates and are closed in production.",
  results: "Test results and their limits",
  notLabelled: "The sets were not labelled by clinicians, and no study with patients or users has been done.",
  detection: "Emergency detection", reading: "Reading of laboratory reports",
  registersText: "{open} of {hazards} hazards are open. {approved} of {registered} heart-risk methods are approved.",
  methods: "Heart-risk methods", approved: "Approved", notApproved: "Not approved",
  weaknesses: "Known weaknesses", noWeaknesses: "The weakness register is not available.",
  weaknessCaption: "Weakness register", weakness: "Weakness",
  pageText: "What waits for a person, what is locked, and what has been tested.",
  noAccess: "Your account does not have access to this page.",
})
