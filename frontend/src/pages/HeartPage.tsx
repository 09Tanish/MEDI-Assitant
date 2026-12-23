// Heart Health (Phase 22, UX-07/UX-08): recorded blood pressure, resting heart rate, blood fats and sugar, lifestyle
// answers, and what the published methods would need. No estimate, score, category or gauge is computed here; the
// methodology panel shows a number only when the server returns one from an approved method (none is approved).
import { useQuery } from "@tanstack/react-query"
import { CircleCheck, CircleDashed, CircleSlash, FlaskConical, HeartPulse } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { AskVitaActions } from "@/components/health/AskVitaActions"
import { BloodPressureChart } from "@/components/health/BloodPressureChart"
import { CardioMethodology } from "@/components/health/CardioMethodology"
import { HistoricalTrendChart } from "@/components/health/HistoricalTrendChart"
import { ToneNote, fmtDate } from "@/components/health/status"
import { vitalAsTrend } from "@/lib/trends"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { Trend, VitalTrend } from "@/lib/health"
import type { User } from "@/lib/types"

const LABS = [["cholesterol_total", "Total cholesterol"], ["ldl_cholesterol", "LDL cholesterol"], ["hdl_cholesterol", "HDL cholesterol"],
  ["triglycerides", "Triglycerides"], ["glucose_fasting", "Fasting glucose"], ["hba1c", "HbA1c"]] as const

function Vital({ kind, title }: { kind: string; title: string }) {
  const q = useQuery({ queryKey: ["vital-trend", kind, "365", ""],
    queryFn: ({ signal }) => api<VitalTrend>("GET", `/health/trends?kind=${kind}&days=365`, undefined, signal) })
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="font-semibold">{title}, last 12 months</h3>
      {q.isLoading ? <Skeleton className="h-56" /> : q.isError ? <ErrorState error={q.error} what={title} />
        : !q.data!.points.length ? <p className="text-sm text-muted-foreground">No confirmed readings in this period. <a className="text-primary
          underline" href="/health-profile">Add a reading</a></p>
        : kind === "blood_pressure" ? <BloodPressureChart trend={q.data!} height={220} />
        : <HistoricalTrendChart trend={vitalAsTrend(q.data!)} height={220} />}
    </Panel>
  )
}

function Lab({ id, name }: { id: string; name: string }) {
  const q = useQuery({ queryKey: ["lab-trend", id],
    queryFn: ({ signal }) => api<Trend>("GET", `/labs/trends/${id}`, undefined, signal) })
  return (
    <Panel className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">{name}</h3><AskVitaActions name={name} compact /></div>
      {q.isLoading ? <Skeleton className="h-48" /> : q.isError ? <ErrorState error={q.error} what={name} />
        : !q.data!.points.length ? <p className="text-sm text-muted-foreground">No confirmed result recorded.</p>
        : <HistoricalTrendChart trend={q.data!} height={190} />}
    </Panel>
  )
}

export interface Le8 { name: string; notice: string; recorded: number; metric_count: number; indian_applicability: string; blocked_by: string[]
  metrics: { metric: string; label: string; status: string; inputs: { key: string; label: string; status: string; date: string | null
    reasons: string[]; explanation?: string }[] }[] }
const LE8: Record<string, { text: string; icon: typeof CircleCheck }> = {
  recorded: { text: "Recorded", icon: CircleCheck }, partly_recorded: { text: "Partly recorded", icon: CircleDashed },
  missing: { text: "Not recorded", icon: CircleDashed }, not_collected: { text: "Not collected by PreventVital", icon: CircleSlash } }
const INPUT: Record<string, string> = { available: "recorded", missing: "not recorded", not_usable: "recorded, but cannot be used",
  no_consent: "permission not given", not_collected: "not collected" }

export function Le8Readiness({ d }: { d: Le8 }) {
  return (
    <Panel className="flex flex-col gap-4">
      <ToneNote tone="missing" title="No score is available">{d.notice}</ToneNote>
      <ul className="grid gap-3 sm:grid-cols-2">{d.metrics.map((m) => {
        const s = LE8[m.status] ?? LE8.missing
        return (
          <li key={m.metric} className="rounded-xl border p-3 text-sm">
            <div className="flex items-start justify-between gap-2"><span className="font-medium">{m.label}</span>
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground"><s.icon className="size-4" aria-hidden="true" />{s.text}</span></div>
            <ul className="mt-1 text-xs text-muted-foreground">{m.inputs.map((i) => <li key={i.key}>{i.label}: {i.explanation ?? INPUT[i.status] ?? i.status}
              {i.date && i.status === "available" ? `, ${fmtDate(i.date)}` : ""}</li>)}</ul>
          </li>)
      })}</ul>
      <div className="text-sm"><h3 className="font-semibold">Why there is no score</h3><ul className="mt-1 list-disc pl-5">
        {d.blocked_by.map((b) => <li key={b}>{b}</li>)}</ul>
        <p className="mt-2 text-muted-foreground">For people in India: {d.indian_applicability}</p></div>
    </Panel>
  )
}

function Le8Section() {
  const q = useQuery({ queryKey: ["le8-readiness"], queryFn: () => api<Le8>("GET", "/experience/le8-readiness") })
  return q.isLoading ? <Skeleton className="h-64" /> : q.isError ? <ErrorState error={q.error} what="The list of inputs" /> : <Le8Readiness d={q.data!} />
}

export function HeartPage({ user }: { user: User }) {
  return (
    <AppShell current="heart" title="Heart Health" user={user}>
      <Page wide>
        <PageHeader title="Heart Health" description="Your recorded readings and results that relate to the heart and blood vessels, and what
          is missing. PreventVital does not estimate your heart risk: no method has been approved for that here."
          actions={<a href="/body?part=heart" className="inline-flex min-h-11 items-center rounded-md border px-4 text-sm font-medium">Learn about the heart</a>} />
        <ToneNote tone="critical" title="Chest pain, trouble breathing, or signs of a stroke?">Call <a className="font-bold underline"
          href="tel:112">112</a> now. Do not wait for a reading or an answer in this app.</ToneNote>
        <Section title="Readings" id="readings" description="Readings you confirmed. No target or category is drawn.">
          <ConsentGate need={["health_data_storage", "health_tracking"]} what="your readings">
            <div className="grid gap-4 xl:grid-cols-2"><Vital kind="blood_pressure" title="Blood pressure" /><Vital kind="heart_rate" title="Resting heart rate" /></div>
          </ConsentGate>
        </Section>
        <Section title="Blood fats and blood sugar" id="labs" description="Confirmed laboratory results. Each keeps the range its own report printed.">
          <ConsentGate need={["health_data_storage", "lab_report_processing"]} what="your laboratory results">
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{LABS.map(([id, name]) => <Lab key={id} id={id} name={name} />)}</div>
          </ConsentGate>
        </Section>
        <Section title="Published heart-risk methods" id="methods"><CardioMethodology /></Section>
        <Section title="Life's Essential 8: what is recorded" id="le8" description="A published way to look at eight areas of heart health."><Le8Section /></Section>
        <p className="flex flex-wrap items-center gap-3 text-sm"><a className="inline-flex min-h-11 items-center gap-1.5 text-primary underline" href="/health-profile">
          <HeartPulse className="size-4" aria-hidden="true" />Add readings or lifestyle answers</a>
          <a className="inline-flex min-h-11 items-center gap-1.5 text-primary underline" href="/labs"><FlaskConical className="size-4" aria-hidden="true" />Upload a report</a></p>
      </Page>
    </AppShell>
  )
}
