import { area } from "@/i18n/page"

export const resultGuide = area("resultGuide", {
  testName: "Test name", value: "Value", unit: "Unit", range: "Range", flag: "Flag",
}, {
  heading: "How to read one result line",
  testNameText: "What was measured, as printed by the laboratory.",
  yourValue: "Your value",
  yourValueText: "The number or word the laboratory reported. You confirm it after upload.",
  unitText: "What the number is measured in. Different units are never mixed.",
  printedRange: "Printed range",
  printedRangeText: "The laboratory's own reference range for comparison. It can differ between laboratories.",
  flagText: "A mark such as H or L printed by the laboratory, shown exactly as printed.",
  caption: "Inside the printed range is not proof of good health, and outside it is not a diagnosis. Your doctor interprets results with your history.",
})
