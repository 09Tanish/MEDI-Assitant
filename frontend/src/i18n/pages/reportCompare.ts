import { area } from "@/i18n/page"

export const reportCompare = area("reportCompare", {
  test: "Test",
  first: "First report",
  second: "Second report",
  report: "report",
  reportsWhat: "Your reports",
  comparisonWhat: "The comparison",
}, {
  "why.only_in_one_report": "Only in one of the two reports",
  "why.repeated_in_report": "Listed more than once in a report",
  "why.test_not_in_catalogue": "This test is not in our list, so results are not matched",
  notInReport: "Not in this report",
  range: "Printed range: {range}",
  noRange: "none",
  labFlag: "· lab flag {flag}",
  criticalTitle: "The laboratory marked a result as critical",
  criticalBody: "{results}. Contact your doctor or the laboratory promptly. If you feel unwell, call 112.",
  compared: "{compared} of {total} tests can be compared.",
  label: "Report comparison",
  caption: "Two reports side by side, earlier report first",
  noLab: "Laboratory not recorded",
  change: "Numerical change",
  rangesDiffer: "The two reports printed different ranges.",
  needTwo: "Two confirmed reports are needed",
  needTwoBody: "Confirm at least two reports to see them side by side.",
  chooseDifferent: "Choose two different reports.",
})
