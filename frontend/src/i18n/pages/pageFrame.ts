// The shared page parts (components/page.tsx) and what is shown when a page cannot be drawn (ErrorBoundary).
import { area } from "@/i18n/page"

export const pageFrame = area("pageFrame", {
  reload: "Load the page again",
  home: "Go to Home",
  saving: "Saving…",
}, {
  requestFailed: "Request failed",
  notLoaded: "{what} could not be loaded.",
  tryLater: "{error}. Try again later. In an emergency call {phone}.",
  consentWhat: "Your consent choices",
  consentNeeded: "Your permission is needed for {what}",
  consentNothing: "Nothing is selected for you. You can withdraw each permission at any time in Settings; withdrawing deletes the related data.",
  noticeVersion: "Notice version {version}",
  givePermission: "Give permission",
  crashTitle: "This page could not be shown",
  crashBody: "Something went wrong while drawing the page. Your records were not changed.",
  crashHelp: "In an emergency call {emergency}. Mental-health support: Tele-MANAS {telemanas}.",
})
