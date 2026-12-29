import { area } from "@/i18n/page"

export const readiness = area("readiness", {}, {
  errorWhat: "Your data readiness",
  heading: "Your information for {tool}",
  unavailable: "Laboratory results are not available to check.",
  ofCount: "{eligible} of {considered}",
  complete: "{count} confirmed results are complete enough to be read by an approved method.",
  unconfirmed: "{count} more still need your confirmation.",
  describes: "This describes your records, not your health. Having enough information does not make {tool} available: a clinician must approve the method first. {link}",
  link: "Check or correct your records",
})
