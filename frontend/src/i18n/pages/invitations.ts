// Pilot invitations (staff).
import { area } from "@/i18n/page"

export const invitations = area("invitations", {
  page: "Invitations", title: "Pilot invitations", eyebrow: "Clinical assurance", copied: "I have copied it",
  makeCode: "Make a code", made: "Made {made}, valid until {until}", revokeForGood: "Revoke for good: {number}",
  keep: "Keep", revoke: "Revoke{which}", open: "Open", used: "Used", revoked: "Revoked", codes: "Codes",
  what: "The invitations", whatCodes: "The codes", pagerCodes: "codes", forStaff: "For clinicians and administrators",
}, {
  copyNow: "Copy the code now. It is not shown again.",
  studyNumber: "Study number {number}, valid until {until}.",
  testAddress: "Test address of the invented person",
  screened: "Trained study staff asked the clinical screening questions in person, and the person can take part.",
  noCode: "No code has been made.",
  participants: "Participants: {enrolled} enrolled, {withdrawn} withdrawn, {excluded} excluded.",
  noPilot: "No pilot is running",
  noPilotText: "Codes can be made only while a pilot with invented people runs.",
  onlyClinician: "Only a clinician can make a code.",
  codesText: "By study number. No name or address is shown.",
  pageText: "Codes for a pilot with invented people. No pilot with real people can be run.",
  noAccess: "Your account does not have access to this page.",
})
