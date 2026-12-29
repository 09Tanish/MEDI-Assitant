// Results of one confirmed report by topic (components/labs/ResultsByTopic.tsx).
import { area } from "@/i18n/page"

export const labResults = area("labResults", {
  heading: "Results",
  hidePage: "Hide the original page",
  showPage: "Show the original page",
  other: "Other results",
}, {
  noLab: "Laboratory not recorded",
  page: ", page {page}",
  typed: "Typed by you from the report",
  corrected: "Corrected by you; read as {value} {unit}",
  nothing: "nothing",
  labFlag: "Lab flag: {flag}",
  outside: "Outside the printed range ({count})",
  showing: "Showing {shown} of {total} results.",
  total: "{total} results.",
  notCompared: "{count} could not be compared with a printed range.",
  notComparedFiltered: "{count} could not be compared with a printed range and are not in this filter.",
  topics: "Topics only help you find a result.",
})
