// Settings and privacy.
import { area } from "@/i18n/page"

export const settings = area("settings", {
  page: "Settings", title: "Settings and privacy", display: "Display", theme: "Theme", light: "light", dark: "dark",
  system: "system", resultsShown: "How results are shown", simpleView: "simple view", detailedView: "detailed view",
  largerText: "Larger text", language: "Language", consents: "Consents", keep: "Keep", privacyControls: "More privacy controls",
  myData: "My Data: download or delete", conversations: "VITA conversations", profile: "Health profile",
}, {
  displayText: "Theme, view and text size. Saved on this device only.",
  viewsText: "Both views show the same information. Detailed view opens method notes and the table behind every chart by default.",
  largerTextText: "Increases the text size on every page.",
  englishOnly: "Only English is offered here.",
  consentsText: "Nothing is switched on for you. Withdrawing a consent deletes the information it covers, and anything that depends on it. Notice wording is a draft pending legal review.",
  requires: "Requires: {names}",
  consentGiven: "Consent given: {title}.",
  recordFailed: "Could not record consent.",
  consentWithdrawn: "Consent withdrawn: {title}. The information it covered has been deleted.",
  withdrawFailed: "Could not withdraw consent.",
  privacyText: "Delete individual VITA conversations from the conversation list on the VITA page. To download a copy of your data, or to delete your account, open My Data.",
  withdrawTitle: "Withdraw “{title}”?",
  withdrawText: "The information this consent covers will be deleted, together with anything that depends on it. This cannot be undone.",
  withdrawButton: "Withdraw and delete",
})
