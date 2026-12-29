// My Body and the medical drawings.
import { area } from "@/i18n/page"

export const body = area("body", {
  title: "My Body", eyebrow: "Learn", askVita: "Ask VITA", chooseTitle: "Choose a body part", parts: "Body parts",
  aboutPart: "About this body part", explorerError: "The body explorer", partError: "This body part", function: "What it does",
  conditions: "Conditions you can read about", tests: "Tests and measurements",
}, {
  page: "Choose a part of the body to see what it does, which conditions and tests relate to it, and where the information comes from.",
  drawingTitle: "This is a drawing for learning",
  notYourBody: "It is not a picture of your body.",
  noRecordsUsed: "It does not use your records or results.",
  noSource: "No reviewed source is available for this yet, so nothing is shown.",
  unreviewed: "Not yet reviewed by a clinician for PreventVital.",
  oneSource: "{count} source",
  sources: "{count} sources",
  noSourceShown: "No source shown yet",
  includesPrevention: "{sources}, includes prevention",
  forLearning: "Listed for learning. It does not mean you have any of them.",
  noneListed: "None in PreventVital's list.",
  whatItMeasures: "{name}: what it measures",
  reading: "{label} (a reading, not a blood test)",
  oneResult: "One result alone does not show whether an organ is healthy.",
})

export const illustration = area("illustration", {
  source: "Source",
}, {
  notReviewed: "Illustration only: not clinically reviewed",
  adapted: "Adapted for this app",
})
