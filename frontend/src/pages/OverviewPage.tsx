// Home (UX-02). One answer from the server (GET /me/home) gives every part with its own {status, body}: a part that is
// refused, closed or failed looks different from a part that is empty. Order: what waits for you, the results of the
// last confirmed report as a row of names, your own readings, then what is switched off and why. Nothing is calculated,
// scored or graded here, and no chart library is loaded.
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { AlertOctagon, ArrowRight, Lock, Sparkles, Upload } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { Locked } from "@/components/health/Locked"
import { StatePanel } from "@/components/health/StatePanel"
import { ValueCard } from "@/components/health/ValueCard"
import { fmtDate } from "@/components/health/status"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { Bucket, LabReport, ReportSummary, SummaryObservation } from "@/lib/health"
import type { User } from "@/lib/types"

interface Refusal { code?: string; error?: string }
export interface Part<T> { status: number; body: T & Refusal }
interface Vital { id: string; kind: string; label: string; measured_at: string; values: Record<string, { value: string; unit: string }> }
interface Care { id: string; title: string; status: string; due_at: string | null; past_due: boolean }
interface Readiness { status: string }
export interface Home {
  reports: Part<{ reports: LabReport[] }>
  latest_report: (Part<ReportSummary> & { report_id: string }) | null
  vitals: Part<{ observations: Vital[] }>
  care: Part<{ items: Care[] }>
  data_quality: Part<{ laboratory: { duplicate_groups_needing_review?: number; conflict_groups_needing_review?: number }
    vitals: { unconfirmed_device_readings?: number } }>
  score_readiness: Part<Readiness>; risk_readiness: Part<Readiness>; program_readiness: Part<Readiness>
}

/** Why a part has no content. `consent`: the person has not allowed it. `locked`: the service keeps it closed. */
export type PartState = "ok" | "consent" | "locked" | "error"
const CLOSED = ["capability_not_released", "service_suspended", "release_status_unavailable", "pilot_participants_only", "recovery_in_progress"]
export const partState = (p: Part<unknown>): PartState => p.status === 200 ? "ok"
  : p.body?.code === "consent_required" ? "consent" : CLOSED.includes(p.body?.code ?? "") ? "locked" : "error"

const REASON: Record<string, string> = {
  service_suspended: "The service is paused for safety reasons.",
  pilot_participants_only: "It is open to invited participants only.",
  release_status_unavailable: "Its approval could not be checked, so it stays closed.",
}
const whyClosed = (p: Part<unknown>) => REASON[p.body?.code ?? ""] ?? "It has not been approved for use yet."
const PERMISSION = <a className="font-medium text-primary underline" href="/my-data">See what you allow</a>

/** A part that could not be shown: switched off (by the service or by your choice), or not known. */
function Refused({ part, name }: { part: Part<unknown>; name: string }) {
  const state = partState(part)
  if (state === "consent") return <Locked name={name} reason="You have not given the permission it needs." action={PERMISSION} />
  if (state === "locked") return <Locked name={name} reason={whyClosed(part)} />
  return <StatePanel state="not_known" title={`${name}: not known`}>This part could not be loaded. Try again later. In an emergency call 112.</StatePanel>
}

const vitalText = (v: Vital) => v.kind === "blood_pressure" && v.values.systolic && v.values.diastolic
  ? `${v.values.systolic.value}/${v.values.diastolic.value} ${v.values.systolic.unit}`
  : Object.values(v.values).map((x) => `${x.value} ${x.unit}`).join(", ")

// The same mark, colour and weight for every result: the position against the printed range is not a judgement.
const MARK: Record<Bucket, { mark: string; words: string }> = {
  above: { mark: "↑", words: "above the printed range" }, below: { mark: "↓", words: "below the printed range" },
  within: { mark: "•", words: "within the printed range" },
  outside_expected: { mark: "≠", words: "differs from the printed expected result" },
  unavailable: { mark: "?", words: "not compared" },
}

export function LatestReportView({ d }: { d: ReportSummary }) {
  const [open, setOpen] = React.useState<string | null>(null)
  const shown = d.observations.find((o) => o.observation_id === open)
  // The server lists these as observation ids, never names.
  const flagged = d.observations.filter((o) => d.lab_flagged.includes(o.observation_id))
  const used = (Object.keys(MARK) as Bucket[]).filter((b) => d.observations.some((o) => o.comparison === b))
  return (
    <Panel className="flex flex-col gap-3 text-sm">
      <p className="text-muted-foreground">{d.report.lab_name ?? "Laboratory not recorded"}, sample date {fmtDate(d.report.sample_date)}.
        Select a name to see its value.</p>
      <ul className="flex flex-wrap gap-2" aria-label="Results of this report">
        {d.observations.map((o) => (
          <li key={o.observation_id} className="min-w-0 max-w-full">
            <Button variant="outline" className="h-auto min-h-11 max-w-full justify-start gap-2 text-left whitespace-normal"
              aria-expanded={open === o.observation_id} aria-controls={open === o.observation_id ? "home-value" : undefined}
              onClick={() => setOpen(open === o.observation_id ? null : o.observation_id)}>
              <span aria-hidden="true" className="w-3 shrink-0 text-center font-bold">{MARK[o.comparison].mark}</span>
              <span className="min-w-0 break-words">{o.name}<span className="sr-only">, {MARK[o.comparison].words}</span>
                {o.lab_critical && <span className="block font-semibold">Lab marked critical</span>}</span>
            </Button>
          </li>))}
      </ul>
      {shown && <div id="home-value"><Value o={shown} lab={d.report.lab_name} /></div>}
      <p className="text-muted-foreground">{used.map((b) => `${MARK[b].mark} ${MARK[b].words}`).join(" · ")}</p>
      {flagged.length > 0 && <p>Flags printed by the laboratory: {flagged.map((o) => `${o.name} (${o.printed_flag_text ?? o.printed_flag})`).join(", ")}</p>}
      {d.missing_information.length > 0 && <p>Missing information: {d.missing_information.length} item{d.missing_information.length > 1 ? "s" : ""},
        see the report page.</p>}
      <p className="text-muted-foreground">Inside the printed range is not proof of good health; outside it is not a diagnosis.</p>
    </Panel>
  )
}

function Value({ o, lab }: { o: SummaryObservation; lab: string | null }) {
  return <ValueCard name={o.name} value={o.value} comparator={o.comparator} unit={o.unit} range={o.range_used}
    reportedRange={o.reported_range} comparison={o.comparison} labCritical={o.lab_critical} date={o.sample_date} confirmed
    source={`${lab ?? "Laboratory not recorded"}, your uploaded report`} />
}

function Waiting({ h }: { h: Home }) {
  const reports = h.reports.status === 200 ? h.reports.body.reports : []
  const count = (status: string) => reports.filter((r) => r.status === status).length
  const dq = h.data_quality.status === 200 ? h.data_quality.body : null
  const care = h.care.status === 200 ? h.care.body.items.filter((i) => i.status === "planned") : []
  const next = care.filter((i) => i.due_at && !i.past_due).sort((a, b) => a.due_at!.localeCompare(b.due_at!))[0]
  const many = (n: number, one: string, more: string) => `${n} ${n > 1 ? more : one}`
  const rows: { key: string; href: string; text: string }[] = []
  const add = (n: number, key: string, href: string, one: string, more: string) => { if (n) rows.push({ key, href, text: many(n, one, more) }) }
  add(count("review_required"), "review", "/labs", "report to check and confirm", "reports to check and confirm")
  add(count("failed"), "failed", "/labs", "report could not be read", "reports could not be read")
  add((dq?.laboratory.duplicate_groups_needing_review ?? 0) + (dq?.laboratory.conflict_groups_needing_review ?? 0), "dq", "/data-quality",
    "question about your records", "questions about your records")
  add(dq?.vitals.unconfirmed_device_readings ?? 0, "device", "/health-profile", "device reading to confirm", "device readings to confirm")
  for (const i of care.filter((x) => x.past_due)) rows.push({ key: i.id, href: "/care-plan", text: `Date has passed: ${i.title}, ${fmtDate(i.due_at, true)}` })
  if (next) rows.push({ key: next.id, href: "/care-plan", text: `Coming up: ${next.title}, ${fmtDate(next.due_at, true)}` })
  const unknown = [h.reports, h.data_quality, h.care].some((p) => partState(p) === "error")
  return (
    <Section title="Waiting for you" id="waiting">
      {rows.length > 0 && <Panel className="py-1 sm:py-1"><ul className="divide-y text-sm">{rows.map((r) => (
        <li key={r.key}><a className="flex min-h-11 items-center justify-between gap-2 py-2 font-medium break-words" href={r.href}>
          <span className="min-w-0">{r.text}</span><ArrowRight className="size-4 shrink-0 text-primary" aria-hidden="true" /></a></li>))}</ul></Panel>}
      {unknown ? <StatePanel state="not_known">Not everything could be checked. Try again later.</StatePanel>
        : rows.length === 0 && <p className="text-sm">Nothing is waiting for you.</p>}
    </Section>
  )
}

function Results({ h }: { h: Home }) {
  const latest = h.latest_report
  return (
    <Section title="Results of your last report" id="latest" actions={latest && <Button asChild variant="outline" className="min-h-11">
      <a href={`/labs?report=${latest.report_id}`}>Open this report<ArrowRight aria-hidden="true" /></a></Button>}>
      {h.reports.status !== 200 ? <Refused part={h.reports} name="Lab reports" />
        : !latest ? <StatePanel state="not_measured" title="No confirmed results yet"
          action={<a className="font-medium text-primary underline" href="/labs">Upload a report</a>}>
          Results appear here after you upload a report and confirm what was read.</StatePanel>
          : latest.status !== 200 ? <Refused part={latest} name="The summary of results" />
            : <LatestReportView d={latest.body} />}
    </Section>
  )
}

function Readings({ part }: { part: Home["vitals"] }) {
  // Latest and previous reading per kind, exactly as recorded (no differences computed).
  const byKind = new Map<string, Vital[]>()
  for (const v of part.status === 200 ? [...part.body.observations].sort((a, b) => b.measured_at.localeCompare(a.measured_at)) : [])
    byKind.set(v.kind, [...(byKind.get(v.kind) ?? []), v])
  return (
    <Section title="Your own readings" id="readings">
      {part.status !== 200 ? <Refused part={part} name="Readings" /> : byKind.size === 0
        ? <StatePanel state="not_measured" title="No readings recorded"
          action={<a className="font-medium text-primary underline" href="/health-profile">Add a reading</a>} />
        : <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">{[...byKind.values()].map(([latest, prev]) => (
          <li key={latest.kind} className="min-w-0 rounded-2xl border bg-card p-4 text-sm break-words">
            <h3 className="font-semibold">{latest.label}</h3>
            <p className="text-xl font-bold tabular-nums">{vitalText(latest)}</p>
            <p>Recorded {fmtDate(latest.measured_at)}</p>
            <p className="text-muted-foreground">{prev ? `Previous: ${vitalText(prev)} on ${fmtDate(prev.measured_at)}` : "No previous reading"}</p>
          </li>))}</ul>}
    </Section>
  )
}

function SwitchedOff({ h }: { h: Home }) {
  const off: { name: string; why: string; href: string }[] = []
  const unknown: string[] = []
  for (const [name, part, href] of [["Vital Score", h.score_readiness, "/vital-score"], ["Risk Insights", h.risk_readiness, "/risks"],
    ["Preventive Programs", h.program_readiness, "/programs"]] as const) {
    const state = partState(part)
    if (state === "error") unknown.push(name)
    else if (state !== "ok") off.push({ name, href, why: whyClosed(part) })
    else if (part.body.status !== "available") off.push({ name, href, why: "No method approved by a clinician is configured." })
  }
  const care = partState(h.care)
  if (care === "consent") off.push({ name: "Care Plan", href: "/my-data", why: "You have not given the permission it needs." })
  if (care === "locked") off.push({ name: "Care Plan", href: "/care-plan", why: whyClosed(h.care) })
  if (!off.length && !unknown.length) return null
  return (
    <Section title="Switched off" id="off">
      {off.length > 0 && <Panel className="flex flex-col gap-1 text-sm">
        <ul>{off.map((x) => <li key={x.name}><a className="flex min-h-11 items-center gap-2 py-1" href={x.href}>
          <Lock className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
          <span className="min-w-0"><strong>{x.name}</strong> is switched off. {x.why}</span></a></li>)}</ul>
        <p className="font-medium">This says nothing about your health.</p>
      </Panel>}
      {unknown.length > 0 && <StatePanel state="not_known">Whether {unknown.join(", ")} can be used could not be checked.</StatePanel>}
    </Section>
  )
}

export function OverviewPage({ user }: { user: User }) {
  const home = useQuery({ queryKey: ["home"], queryFn: () => api<Home>("GET", "/me/home") })
  const h = home.data
  const latest = h?.latest_report
  const critical = latest?.status === 200 ? latest.body.lab_critical.length : 0
  return (
    <AppShell current="overview" title="Home" user={user}>
      <Page>
        {user.roles.some((r) => r === "clinician" || r === "admin") && <nav aria-label="Staff work" className="flex flex-wrap items-center gap-x-4 rounded-2xl border-2 bg-card px-4 py-2 text-sm">
          <span className="font-semibold">Your staff work</span>
          <a className="inline-flex min-h-11 items-center text-primary underline" href="/workspace">Staff Workspace</a>
          <a className="inline-flex min-h-11 items-center text-primary underline" href="/review">Clinical Review</a>
          <span className="text-muted-foreground">Below are your own patient pages.</span></nav>}
        <PageHeader title="Your health records" description="Only what you uploaded, confirmed or recorded. PreventVital does not diagnose."
          actions={<>
            <Button asChild className="min-h-11"><a href="/labs"><Upload aria-hidden="true" />Upload a report</a></Button>
            <Button asChild variant="outline" className="min-h-11"><a href="/vita"><Sparkles aria-hidden="true" />Ask VITA</a></Button></>} />
        {home.isLoading ? <Skeleton className="h-72" /> : !h ? <ErrorState error={home.error} what="Your records" /> : <>
          {critical > 0 && (
            <div role="alert" className="flex gap-3 rounded-xl border-2 border-status-critical/50 bg-status-critical-soft p-3 text-sm">
              <AlertOctagon className="size-5 shrink-0 text-status-critical" aria-hidden="true" />
              <p><strong>The laboratory marked {critical} result{critical > 1 ? "s" : ""} as critical.</strong>
                {" "}Contact your doctor or the laboratory promptly. If you feel unwell now, call <a className="font-bold underline" href="tel:112">112</a>.</p>
            </div>)}
          <Waiting h={h} />
          <Results h={h} />
          <Readings part={h.vitals} />
          <SwitchedOff h={h} />
        </>}
      </Page>
    </AppShell>
  )
}
