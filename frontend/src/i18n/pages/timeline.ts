// Timeline (part of My Trends).
import { area } from "@/i18n/page"

export const timeline = area("timeline", {
  report: "Report", reading: "Readings", appointment: "Appointment", reports: "Reports", readings: "Readings",
  appointments: "Appointments", openReport: "Open the report", openVitals: "Open vital signs", openCare: "Open the care plan",
  openSettings: "Open Settings", label: "Timeline, newest first", today: "Today, {date}", older: "Show older entries",
  details: "Details of {kind} {date}: {title}",
}, {
  confirmed: "Confirmed by you",
  notChecked: "Not checked yet",
  failed: "Could not be read",
  beingRead: "Being read",
  noValue: "no value",
  readingLine: "{label}: {value}",
  readingPending: "{label}: {value} (not confirmed yet)",
  oneResult: "{count} result",
  results: "{count} results",
  noSampleDate: "Sample date not recorded: shown on the day of upload",
  sameFile: "Same file as another upload: counted once",
  oneReading: "{count} reading",
  readingCount: "{count} readings",
  planned: "Planned",
  done: "Done",
  cancelled: "Cancelled",
  gapOne: "No entry for 1 month",
  gapMany: "No entry for {count} months",
  notShown: "Not shown: {list}",
  noPermission: "You have not given the permission to show these. A gap below says nothing about them.",
  newestOnly: "Only the newest 500 readings are shown.",
  empty: "No report, reading or appointment is recorded in what is shown here.",
})
