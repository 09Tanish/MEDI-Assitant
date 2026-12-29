// Timeline (UX-04, part of My Trends): reports, readings and appointments in order of time, newest first, with the gaps
// shown. It reads the three existing lists, each only with its own permission; a list that is not read is named, so an
// empty stretch is never mistaken for "nothing happened". Nothing is compared, counted or judged here.
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { CalendarDays, FileText, HeartPulse } from "lucide-react"
import { ErrorState, useConsents } from "@/components/page"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { LabReport } from "@/lib/health"
import { Disclosure } from "./Disclosure"
import { StatePanel } from "./StatePanel"
import { fmtDate } from "./status"
import { useTexts } from "@/i18n/page"
import { inEnglish } from "@/i18n/pages/english"
import { timeline } from "@/i18n/pages/timeline"

export interface Reading { id: string; label: string; measured_at: string
  entered: Record<string, { value: string; unit: string } | undefined>; provenance: { confirmation: string } }
export interface Appointment { id: string; kind: string; status: string; due_at: string | null; title: string; place: string | null }
export interface Entry { key: string; day: string; kind: "report" | "readings" | "appointment"; title: string
  lines: string[]; href: string; open: string }

type Word = keyof typeof timeline.texts
const english = inEnglish(timeline)
const KIND = { report: { icon: FileText, word: "report" }, readings: { icon: HeartPulse, word: "reading" },
  appointment: { icon: CalendarDays, word: "appointment" } } as const
const REPORT_STATE: Record<string, Word> = { confirmed: "confirmed", review_required: "notChecked",
  failed: "failed", uploaded: "beingRead", processing: "beingRead" }
/** The calendar day in the person's own time zone. */
const localDay = (iso: string) => {
  const d = new Date(iso)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`
}
const readingText = (r: Reading, say: typeof english) => {
  const e = r.entered
  const v = e.systolic && e.diastolic ? `${e.systolic.value}/${e.diastolic.value} ${e.systolic.unit}`
    : e.value ? `${e.value.value} ${e.value.unit}` : say("noValue")
  return say(r.provenance.confirmation === "pending" ? "readingPending" : "readingLine", { label: r.label, value: v })
}

export function entries(reports: LabReport[], readings: Reading[], appointments: Appointment[], say = english): Entry[] {
  const out: Entry[] = reports.map((r) => ({
    key: r.id, kind: "report" as const, day: r.sample_date ?? localDay(r.created_at), title: r.lab_name || r.original_filename || say("report"),
    lines: [REPORT_STATE[r.status] ? say(REPORT_STATE[r.status]) : r.status, say(r.observation_count === 1 ? "oneResult" : "results", { count: r.observation_count }),
      ...(r.sample_date ? [] : [say("noSampleDate")]),
      ...(r.same_file && r.same_file.counted_report_id !== r.id ? [say("sameFile")] : [])],
    href: `/labs?report=${encodeURIComponent(r.id)}`, open: say("openReport") }))
  const days = new Map<string, Reading[]>()
  for (const r of readings) days.set(localDay(r.measured_at), [...(days.get(localDay(r.measured_at)) ?? []), r])
  for (const [day, list] of days) {
    out.push({ key: `readings-${day}`, kind: "readings", day, title: say(list.length === 1 ? "oneReading" : "readingCount", { count: list.length }),
      lines: list.map((r) => readingText(r, say)), href: "/trends?tab=vitals", open: say("openVitals") })
  }
  out.push(...appointments.filter((a) => a.kind === "appointment" && a.due_at).map((a) => ({
    key: a.id, kind: "appointment" as const, day: localDay(a.due_at!), title: a.title,
    lines: [say(a.status === "planned" ? "planned" : a.status === "done" ? "done" : "cancelled"), ...(a.place ? [a.place] : [])],
    href: "/care-plan", open: say("openCare") })))
  return out.sort((a, b) => b.day.localeCompare(a.day) || a.key.localeCompare(b.key))
}

/** Words for a stretch without an entry, or null when two entries are less than a month apart. */
export function gapText(newer: string, older: string, say = english): string | null {
  const days = Math.round((Date.parse(newer) - Date.parse(older)) / 86_400_000)
  if (days < 31) return null
  const months = Math.floor(days / 30.44)
  return months <= 1 ? say("gapOne") : say("gapMany", { count: months })
}

const STEP = 40

export function Timeline() {
  const { t } = useTexts(timeline)
  const consents = useConsents()
  const has = (k: string) => !!consents.data?.status[k]?.granted
  const sources = {
    reports: has("health_data_storage") && has("lab_report_processing"),
    readings: has("health_data_storage") && has("health_tracking"),
    appointments: has("health_data_storage") && has("care_planning"),
  }
  const reports = useQuery({ queryKey: ["lab-reports"], enabled: sources.reports,
    queryFn: () => api<{ reports: LabReport[] }>("GET", "/labs/reports") })
  const readings = useQuery({ queryKey: ["timeline-vitals"], enabled: sources.readings,
    queryFn: () => api<{ observations: Reading[] }>("GET", "/health/vitals") })
  const care = useQuery({ queryKey: ["care"], enabled: sources.appointments,
    queryFn: () => api<{ items: Appointment[] }>("GET", "/experience/care") })
  const [shown, setShown] = React.useState(STEP)
  if (consents.isLoading || [reports, readings, care].some((q) => q.isLoading)) return <Skeleton className="h-72" />
  const all = entries(reports.data?.reports ?? [], readings.data?.observations ?? [], care.data?.items ?? [], t)
  const today = localDay(new Date().toISOString())
  const rows: (Entry | "today")[] = [...all.filter((e) => e.day > today), "today", ...all.filter((e) => e.day <= today)]
  const dayOf = (r: Entry | "today") => (r === "today" ? today : r.day)
  const names = { reports: t("reports"), readings: t("readings"), appointments: t("appointments") }
  const missing = (Object.keys(sources) as (keyof typeof sources)[]).filter((k) => !sources[k])
  return (
    <div className="flex min-w-0 flex-col gap-3">
      {missing.length > 0 && <StatePanel state="not_known" as="h2" title={t("notShown", { list: missing.map((k) => names[k].toLowerCase()).join(", ") })}
        action={<a className="font-medium text-primary underline" href="/settings">{t("openSettings")}</a>}>
        {t("noPermission")}</StatePanel>}
      {[reports, readings, care].map((q, i) => q.isError && <ErrorState key={i} error={q.error} what={Object.values(names)[i]} />)}
      {(readings.data?.observations.length ?? 0) >= 500 && <p className="text-sm">{t("newestOnly")}</p>}
      {all.length === 0 ? <StatePanel state="empty" as="h2">{t("empty")}</StatePanel> : (
        <ol className="flex min-w-0 flex-col gap-2 border-l-2 pl-3" aria-label={t("label")}>
          {rows.slice(0, shown).map((r, i) => {
            const gap = i > 0 ? gapText(dayOf(rows[i - 1]), dayOf(r), t) : null
            const Icon = r === "today" ? null : KIND[r.kind].icon
            return (
              <React.Fragment key={r === "today" ? "today" : r.key}>
                {gap && <li data-gap className="rounded-lg border-2 border-dashed px-3 py-4 text-sm text-muted-foreground">{gap}</li>}
                {r === "today" ? <li className="text-sm font-semibold">{t("today", { date: fmtDate(today) })}</li> : (
                  <li className="min-w-0 rounded-xl border bg-card p-3 break-words">
                    <p className="flex items-center gap-2 text-sm text-muted-foreground">{Icon && <Icon className="size-4 shrink-0" aria-hidden="true" />}
                      {t(KIND[r.kind].word)} · {fmtDate(r.day)}</p>
                    <p className="font-medium">{r.title}</p>
                    <Disclosure name={t("details", { kind: t(KIND[r.kind].word).toLowerCase(), date: fmtDate(r.day), title: r.title })}>
                      <ul className="flex flex-col gap-0.5">{r.lines.map((l, j) => <li key={j}>{l}</li>)}</ul>
                      <a className="inline-flex min-h-11 items-center font-medium text-primary underline" href={r.href}>{r.open}</a>
                    </Disclosure>
                  </li>)}
              </React.Fragment>
            )
          })}
        </ol>
      )}
      {rows.length > shown && <Button variant="outline" className="min-h-11 self-start" onClick={() => setShown(shown + STEP)}>
        {t("older")}</Button>}
    </div>
  )
}
