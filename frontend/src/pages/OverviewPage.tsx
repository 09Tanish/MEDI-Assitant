// Home (Phase 12, §11). Only real, recorded data: the latest confirmed report's counts and laboratory flags (from the
// server's report summary), the latest recorded readings with the previous one beside them, goals, joined programs
// and VITA. Nothing is calculated, scored or invented here; an area without data says so and links to where it is added.
import { useQueries, useQuery } from "@tanstack/react-query"
import {
  Activity, AlertOctagon, ArrowRight, CalendarDays, ClipboardCheck, ClipboardList, DatabaseZap, FlaskConical, Gauge, HeartPulse, ListChecks, Lock, Sparkles, Target, Upload,
} from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { Page, Panel, Section } from "@/components/page"
import { useDqSummary } from "@/components/health/InputReadiness"
import { HealthCategoryCard } from "@/components/health/HealthCategoryCard"
import { ReportDistributionDonut } from "@/components/health/ReportDistributionDonut"
import { StatusBadge, fmtDate } from "@/components/health/status"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { LabReport, ReportSummary } from "@/lib/health"
import type { User, VitaStatus } from "@/lib/types"

interface Vital { id: string; kind: string; label: string; measured_at: string; values: Record<string, { value: string; unit: string }> }
interface Goal { id: string; title: string; status: string; progress?: { latest_value: string | null; target_value: string
  unit: string; status: string } | null }
export interface Enrollment { id: string; status: string; program: { name: string } }
export interface Readiness { status: string; mode: string | null }
export interface Consents { status: Record<string, { granted: boolean }> }

const opt = <T,>(path: string) => () => api<T>("GET", path).catch(() => null)
const vitalText = (v: Vital) => {
  const e = Object.entries(v.values)
  if (v.kind === "blood_pressure" && v.values.systolic && v.values.diastolic)
    return `${v.values.systolic.value}/${v.values.diastolic.value} ${v.values.systolic.unit}`
  return e.map(([, x]) => `${x.value} ${x.unit}`).join(", ")
}

function LatestReport({ report }: { report: LabReport }) {
  const s = useQuery({ queryKey: ["report-summary", report.id], queryFn: () => api<ReportSummary>("GET", `/labs/reports/${report.id}/summary`) })
  if (s.isLoading) return <Skeleton className="h-64" />
  if (!s.data) return <p className="text-sm text-muted-foreground">The summary of this report could not be loaded.</p>
  return <LatestReportView report={report} d={s.data} />
}

export function LatestReportView({ report, d }: { report: LabReport; d: ReportSummary }) {
  const t = d.totals
  // The server lists these as observation ids (Phase 22 fix: they were looked up by name, so ids were shown and every
  // result outside its range was labelled "above").
  const byId = new Map(d.observations.map((o) => [o.observation_id, o]))
  const pick = (ids: string[]) => ids.map((i) => byId.get(i)).filter((o) => o !== undefined)
  const outside = pick(d.outside_range), flagged = pick(d.lab_flagged)
  return (
    <div className="flex flex-col gap-4">
      {d.lab_critical.length > 0 && (
        <div role="alert" className="flex gap-3 rounded-xl border-2 border-status-critical/50 bg-status-critical-soft p-3 text-sm">
          <AlertOctagon className="size-5 shrink-0 text-status-critical" aria-hidden="true" />
          <p><strong>The laboratory marked {d.lab_critical.length} result{d.lab_critical.length > 1 ? "s" : ""} as critical.</strong>
            {" "}Contact your doctor or the laboratory promptly. If you feel unwell now, call <a className="font-bold underline" href="tel:112">112</a>.</p>
        </div>)}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <ReportDistributionDonut s={d} />
        <div className="flex flex-col gap-3 text-sm">
          <div className="rounded-xl border p-3">
            <h3 className="font-semibold">Outside the printed range</h3>
            {d.outside_range.length ? <ul className="mt-1 flex flex-wrap gap-1.5">{outside.map((o) =>
              <li key={o.observation_id}><StatusBadge bucket={o.comparison} critical={o.lab_critical} short /> <span className="ml-1">{o.name}</span></li>)}</ul> : <p className="text-muted-foreground">No result was outside the range printed on this report.</p>}
          </div>
          <div className="rounded-xl border p-3">
            <h3 className="font-semibold">Flags printed by the laboratory</h3>
            <p className="text-muted-foreground">{flagged.length ? flagged.map((o) => `${o.name} (${o.printed_flag_text ?? o.printed_flag})`).join(", ") : "None printed."}</p>
          </div>
          <div className="rounded-xl border p-3">
            <h3 className="font-semibold">Missing information</h3>
            <p className="text-muted-foreground">{d.missing_information.length ? `${d.missing_information.length} item${
              d.missing_information.length > 1 ? "s" : ""} — see the report page` : "Nothing missing for this report."}</p>
          </div>
          <p className="px-1 text-sm text-muted-foreground">{t.observations} results confirmed by you. Inside the printed range is
            not proof of good health; outside it is not a diagnosis.</p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button asChild className="min-h-11"><a href={`/labs?report=${report.id}`}>Understand this report<ArrowRight aria-hidden="true" /></a></Button>
        <Button asChild variant="outline" className="min-h-11"><a href="/trends"><Activity aria-hidden="true" />My trends</a></Button>
      </div>
    </div>
  )
}

export function OverviewPage({ user }: { user: User }) {
  const consents = useQuery({ queryKey: ["consents"], queryFn: opt<Consents>("/me/consents") })
  const g = (p: string) => !!consents.data?.status[p]?.granted
  const labsOk = g("health_data_storage") && g("lab_report_processing")
  const [reports, vitals, goals, enr, vita, score, risk, prog] = useQueries({ queries: [
    { queryKey: ["lab-reports"], enabled: labsOk, queryFn: () => api<{ reports: LabReport[] }>("GET", "/labs/reports") },
    { queryKey: ["vitals"], enabled: g("health_data_storage") && g("health_tracking"), queryFn: opt<{ observations: Vital[] }>("/health/vitals") },
    { queryKey: ["goals"], enabled: g("health_data_storage"), queryFn: opt<{ goals: Goal[] }>("/health/goals") },
    { queryKey: ["programs", "enrollments"], enabled: g("health_data_storage"), queryFn: opt<{ enrollments: Enrollment[] }>("/programs/enrollments") },
    { queryKey: ["vita-status"], queryFn: () => api<VitaStatus>("GET", "/vita/status") },
    { queryKey: ["score-ready"], queryFn: opt<Readiness>("/vital-score/readiness") },
    { queryKey: ["risk-ready"], queryFn: opt<Readiness>("/risks/readiness") },
    { queryKey: ["prog-ready"], queryFn: opt<Readiness>("/programs/readiness") },
  ] })
  const dq = useDqSummary(g("health_data_storage"))
  const care = useQuery({ queryKey: ["care"], enabled: g("health_data_storage") && g("care_planning"),
    queryFn: opt<{ items: { id: string; kind: string; title: string; status: string; due_at: string | null; past_due: boolean }[] }>("/experience/care") })
  const upcoming = (care.data?.items ?? []).filter((i) => i.status === "planned" && i.due_at && !i.past_due)
    .sort((a, b) => a.due_at!.localeCompare(b.due_at!))
  const lab = dq.data?.laboratory, chart = lab?.readiness?.trend_chart
  const confirmed = (reports.data?.reports ?? []).filter((r) => r.status === "confirmed")
    .sort((a, b) => (b.sample_date ?? "").localeCompare(a.sample_date ?? "") || (b.confirmed_at ?? "").localeCompare(a.confirmed_at ?? ""))
  const waiting = (reports.data?.reports ?? []).filter((r) => r.status === "review_required").length
  // Latest and previous reading per kind, exactly as recorded (no differences computed).
  const byKind = new Map<string, Vital[]>()
  for (const v of (vitals.data?.observations ?? []).slice().sort((a, b) => b.measured_at.localeCompare(a.measured_at)))
    byKind.set(v.kind, [...(byKind.get(v.kind) ?? []), v])
  const openGoals = (goals.data?.goals ?? []).filter((x) => x.status === "active")
  const active = (enr.data?.enrollments ?? []).filter((e) => e.status !== "left")
  const assess = (r?: Readiness | null) => !r ? "Status unavailable" : r.status === "available"
    ? (r.mode === "demonstration" ? "Demonstration only (synthetic)" : "Available") : "Not available: no approved configuration"
  return (
    <AppShell current="overview" title="Home" user={user}>
      <Page>
        {user.roles.some((r) => r === "clinician" || r === "admin") && <nav aria-label="Staff work" className="flex flex-wrap items-center gap-x-4 rounded-2xl border-2 bg-card px-4 py-2 text-sm">
          <span className="font-semibold">Your staff work</span>
          <a className="inline-flex min-h-11 items-center text-primary underline" href="/workspace">Staff Workspace</a>
          <a className="inline-flex min-h-11 items-center text-primary underline" href="/review">Clinical Review</a>
          <span className="text-muted-foreground">Below are your own patient pages.</span></nav>}
        <section className="relative overflow-hidden rounded-2xl border bg-card p-5 sm:p-7">
          <div className="absolute inset-x-0 top-0 h-1.5 bg-brand-gradient" aria-hidden="true" />
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Your health records</h1>
              <p className="mt-1 max-w-2xl text-sm text-muted-foreground">Everything here comes from what you uploaded, confirmed or
                recorded. PreventVital explains your records; it does not diagnose. Signed in as {user.email}.</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button asChild className="min-h-11"><a href="/labs"><Upload aria-hidden="true" />Upload a report</a></Button>
              <Button asChild variant="outline" className="min-h-11"><a href="/vita"><Sparkles aria-hidden="true" />Ask VITA</a></Button>
            </div>
          </div>
        </section>

        <Section title="Latest confirmed report" id="latest" description={confirmed[0] ? `${confirmed[0].lab_name ?? "Laboratory not recorded"} ·
          sample date ${fmtDate(confirmed[0].sample_date)} · confirmed ${fmtDate(confirmed[0].confirmed_at)}` : undefined}>
          <Panel>
            {consents.isLoading || reports.isLoading ? <Skeleton className="h-48" /> : !labsOk ? (
              <p className="flex items-center gap-2 text-sm"><Lock className="size-4 text-muted-foreground" aria-hidden="true" />Lab reports
                need your permission to store and process them. <a className="font-medium text-primary underline" href="/labs">Set this up</a></p>
            ) : !confirmed.length ? (
              <p className="text-sm">No confirmed report yet.{waiting ? ` ${waiting} report${waiting > 1 ? "s are" : " is"} waiting for you to check and confirm.` : ""}
                {" "}<a className="font-medium text-primary underline" href="/labs">{waiting ? "Review now" : "Upload a report"}</a></p>
            ) : <LatestReport report={confirmed[0]} />}
            {waiting > 0 && confirmed.length > 0 && <p className="mt-3 text-sm"><a className="font-medium text-primary underline" href="/labs">
              {waiting} report{waiting > 1 ? "s" : ""} waiting for your confirmation</a></p>}
          </Panel>
        </Section>

        <Section title="Your records at a glance" id="records" description="How complete your records are. This is not a measure of health.">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <HealthCategoryCard title="Confirmed results" icon={ClipboardCheck} href="/data-quality" state={lab?.confirmed ? "recorded" : "missing"}
              value={lab?.confirmed || undefined} detail={lab?.confirmed ? "Laboratory results you checked and confirmed." : "No confirmed results yet."} />
            <HealthCategoryCard title="Waiting for you" icon={ClipboardList} href="/labs" state={lab?.unconfirmed ? "recorded" : "missing"}
              value={lab?.unconfirmed || undefined} detail={lab?.unconfirmed ? "Results read from a report that you have not confirmed." : "Nothing is waiting for confirmation."} />
            <HealthCategoryCard title="Ready to use" icon={DatabaseZap} href="/data-quality" state={chart?.considered ? "recorded" : "missing"}
              value={chart?.considered ? `${chart.eligible} of ${chart.considered}` : undefined}
              detail={chart?.considered ? "Confirmed results complete enough for charts." : "No results to check yet."} footnote="About your records, not your health." />
            <HealthCategoryCard title="Coming up" icon={CalendarDays} href="/care-plan" state={!g("care_planning") ? "locked" : upcoming.length ? "recorded" : "missing"}
              value={upcoming.length || undefined} detail={!g("care_planning") ? "Keep appointments and reminders here if you allow it." : upcoming.length
                ? `${upcoming[0].title}, ${fmtDate(upcoming[0].due_at, true)}` : "No planned appointment or reminder."} footnote="Entered by you. No alerts are sent." />
          </div>
        </Section>

        <Section title="Recorded readings and goals">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {!g("health_tracking") ? <HealthCategoryCard title="Readings" icon={HeartPulse} href="/health-profile" state="locked"
              detail="Recording readings needs your permission for health tracking." /> : byKind.size === 0
              ? <HealthCategoryCard title="Readings" icon={HeartPulse} href="/health-profile" state="missing" detail="No readings recorded yet." />
              : [...byKind.values()].slice(0, 4).map(([latest, prev]) => (
                <HealthCategoryCard key={latest.kind} title={latest.label} icon={HeartPulse} href="/health-profile" value={vitalText(latest)}
                  detail={`Recorded ${fmtDate(latest.measured_at)}`} footnote={prev ? `Previous: ${vitalText(prev)} on ${fmtDate(prev.measured_at)}`
                    : "No previous reading"} />))}
            <HealthCategoryCard title="Goals you set" icon={Target} href="/health-profile" state={openGoals.length ? "recorded" : "missing"}
              value={openGoals.length || undefined} detail={openGoals.length ? openGoals.slice(0, 3).map((x) => x.title).join(" · ")
                : "No active goals."} footnote="Progress is compared with the target you set, not a medical assessment." />
            <HealthCategoryCard title="Programs you joined" icon={ListChecks} href="/programs" state={active.length ? "recorded" : "missing"}
              value={active.length || undefined} detail={active.length ? active.map((e) => e.program.name).join(" · ") : "You have not joined a program."} />
          </div>
        </Section>

        <Section title="Prevention tools" description="Each runs only with a clinician-approved configuration.">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <HealthCategoryCard title="Vital Score" icon={Gauge} href="/vital-score" state={score.data?.status === "available" ? "recorded" : "unavailable"} detail={assess(score.data)} />
            <HealthCategoryCard title="Risk insights" icon={HeartPulse} href="/risks" state={risk.data?.status === "available" ? "recorded" : "unavailable"} detail={assess(risk.data)} />
            <HealthCategoryCard title="Programs" icon={ListChecks} href="/programs" state={prog.data?.status === "available" ? "recorded" : "unavailable"} detail={assess(prog.data)} />
          </div>
        </Section>

        <Panel className="flex flex-col gap-3 bg-brand-pale-blue sm:flex-row sm:items-center">
          <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-card text-primary"><Sparkles className="size-6" aria-hidden="true" /></span>
          <div className="flex-1"><h2 className="font-semibold">VITA, your records assistant</h2><p className="text-sm text-muted-foreground">
            {vita.data?.assistant?.note ?? "Ask about your confirmed results or general health topics."}</p></div>
          <Button asChild className="min-h-11"><a href="/vita">Open VITA<ArrowRight aria-hidden="true" /></a></Button>
        </Panel>
        <p className="flex items-center gap-1.5 text-sm text-muted-foreground"><FlaskConical className="size-3.5" aria-hidden="true" />
          No appointments, diagnoses or assessments are shown unless they exist in your records.</p>
      </Page>
    </AppShell>
  )
}
