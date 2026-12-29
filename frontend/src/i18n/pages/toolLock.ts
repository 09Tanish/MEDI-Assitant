// A prevention tool that is switched off.
import { area } from "@/i18n/page"

export const toolLock = area("toolLock", {}, {
  noMethod: "PreventVital has no method for this that a clinician has approved, so it is not available.",
  notReleased: "It has not been approved for use yet, so it is not available.",
  suspended: "The service is paused for safety reasons, so it is not available.",
  needed: "What would be needed",
  method: "A method approved by a clinician, released after all checks. You cannot switch this on yourself.",
  permission: "Your permission to store and process lab reports.",
  permissionGiven: "Your permission to store and process lab reports: you have given it.",
  permissionMissing: "Your permission to store and process lab reports: not given. {link}",
  seeAllowed: "See what you allow",
  results: "Confirmed results that are complete enough for the method.",
})
