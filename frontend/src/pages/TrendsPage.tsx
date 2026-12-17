// My Trends (Phase 12): confirmed laboratory values per test (server-built, compatible series only), a laboratory
// history table, and recorded vital-sign readings. No trend is labelled better or worse: no approved methodology exists.
import { cn } from "@/lib/utils"
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { FlaskConical, HeartPulse } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, EmptyState, ErrorState, Page, PageHeader, Panel, Section, useConsents } from "@/components/page"
import { BloodPressureChart } from "@/components/health/BloodPressureChart"
import { HistoricalTrendChart } from "@/components/health/HistoricalTrendChart"
import { MedicalIllustration, illustrationFor } from "@/components/health/MedicalIllustration"
import { LaboratoryHistoryMatrix } from "@/components/health/LaboratoryHistoryMatrix"
import { SmallMultipleCharts } from "@/components/health/SmallMultipleCharts"
import { AskVitaActions } from "@/components/health/AskVitaActions"
import { ToneNote } from "@/components/health/status"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { api } from "@/lib/api"
import type { ConfirmedObservation, RangeUsed, Trend, VitalTrend } from "@/lib/health"
import type { User } from "@/lib/types"

const sel = "min-h-11 rounded-md border border-input bg-transparent px-3 text-sm"

// A band is drawn only when every plotted report printed the same range; it comes from the server's parsed range on
// the newest card for that test (never computed here).
function useSharedRange(trend?: Trend): RangeUsed | null {
  const last = trend?.points.filter((p) => p.plotted).slice(-1)[0]
  const q = useQuery({ queryKey: ["lab-card", last?.observation_id], enabled: !!last,
    queryFn: () => api<{ deterministic_comparison: { range_used: RangeUsed | null } }>("GET", `/labs/observations/${last!.observation_id}/card`) })
  return q.data?.deterministic_comparison.range_used ?? null
}

function LabTrends() {
  const list = useQuery({ queryKey: ["lab-trends"], queryFn: () =>
    api<{ tests: { test_id: string; test_name: string; results: number }[]; notice: string }>("GET", "/labs/trends") })
  const obs = useQuery({ queryKey: ["lab-observations"], queryFn: () => api<{ observations: ConfirmedObservation[] }>("GET", "/labs/observations") })
  const [test, setTest] = React.useState<string | null>(null)
  const tests = list.data?.tests ?? []
  const chosen = test ?? tests[0]?.test_id ?? null
  const tr = useQuery({ queryKey: ["lab-trend", chosen], enabled: !!chosen, queryFn: () => api<Trend>("GET", `/labs/trends/${chosen}`) })
  const range = useSharedRange(tr.data)
  if (list.isLoading) return <Skeleton className="h-64" />
  if (list.isError) return <ErrorState error={list.error} what="Your laboratory trends" />
  if (!tests.length) return <EmptyState icon={FlaskConical} title="No confirmed laboratory results yet"
    action={<a className="text-sm font-medium text-primary underline" href="/labs">Upload a report</a>}>Trends appear once you
    confirm results from at least one report.</EmptyState>
  return (
    <div className="flex flex-col gap-6">
      <Panel className="flex flex-col gap-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="grid gap-1"><label htmlFor="trend-test" className="text-sm font-medium">Test</label>
            <select id="trend-test" className={sel} value={chosen ?? ""} onChange={(e) => setTest(e.target.value)}>
              {tests.map((t) => <option key={t.test_id} value={t.test_id}>{t.test_name} ({t.results})</option>)}</select></div>
          {tr.data && <AskVitaActions name={tr.data.test_name} />}
        </div>
        <div className={cn("grid min-w-0 gap-4 lg:items-start", chosen && illustrationFor(chosen) && "lg:grid-cols-[minmax(0,1fr)_16rem]")}>
          {tr.isLoading ? <Skeleton className="h-60" /> : tr.data ? <HistoricalTrendChart trend={tr.data} range={range} /> : <div />}
          {chosen && illustrationFor(chosen) && <MedicalIllustration id={illustrationFor(chosen)!} size="md" />}
        </div>
        <p className="text-xs text-muted-foreground">{list.data!.notice}</p>
      </Panel>
      <Section title="All tests at a glance" description="One small chart per test. Dots are measurements; nothing is drawn
        between them.">
        <SmallMultipleCharts tests={tests} onSelect={(id) => { setTest(id); window.scrollTo({ top: 0, behavior: "smooth" }) }} />
      </Section>
      <Section title="Laboratory history" description="Values exactly as confirmed, newest first, with the laboratory's own flags.">
        {obs.isLoading ? <Skeleton className="h-40" /> : <LaboratoryHistoryMatrix observations={obs.data?.observations ?? []} />}
      </Section>
    </div>
  )
}

function VitalTrends() {
  const cat = useQuery({ queryKey: ["health-catalogue"], queryFn: () => api<{ kinds: { kind: string; label: string }[] }>("GET", "/health/catalogue"), staleTime: Infinity })
  const [kind, setKind] = React.useState("blood_pressure")
  const [days, setDays] = React.useState("365")
  const q = useQuery({ queryKey: ["vital-trend", kind, days], queryFn: () => api<VitalTrend>("GET", `/health/trends?kind=${kind}&days=${days}`) })
  const d = q.data
  const keys = d ? Object.keys(d.series) : []
  return (
    <Panel className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-3">
        <div className="grid gap-1"><label htmlFor="vt-kind" className="text-sm font-medium">Measurement</label>
          <select id="vt-kind" className={sel} value={kind} onChange={(e) => setKind(e.target.value)}>
            {(cat.data?.kinds ?? [{ kind: "blood_pressure", label: "Blood pressure" }]).map((k) => <option key={k.kind} value={k.kind}>{k.label}</option>)}</select></div>
        <div className="grid gap-1"><label htmlFor="vt-days" className="text-sm font-medium">Period</label>
          <select id="vt-days" className={sel} value={days} onChange={(e) => setDays(e.target.value)}>
            <option value="30">Last 30 days</option><option value="90">Last 90 days</option><option value="365">Last year</option>
            <option value="all">All</option></select></div>
      </div>
      {(kind === "blood_pressure" || kind === "heart_rate") && illustrationFor(kind) && (
        <MedicalIllustration id={illustrationFor(kind)!} size="sm" className="sm:max-w-xs"
          caption="Your heart pumps blood through the arteries; blood pressure is the force on the artery walls." />)}
      {q.isLoading ? <Skeleton className="h-60" /> : q.isError ? <ErrorState error={q.error} what="Your readings" /> : !d!.points.length
        ? <p className="text-sm text-muted-foreground">{d!.missing ?? "No confirmed readings in this period."}</p>
        : kind === "blood_pressure" ? <BloodPressureChart trend={d!} /> : (
          <HistoricalTrendChart trend={{ test_id: kind, test_name: d!.label, plot_unit: d!.series[keys[0]].unit, order: "oldest_first",
            notice: d!.note, trend_assessment: null, trend_assessment_status: "", plotted_count: d!.points.length, excluded_count: 0,
            points: d!.points.map((p) => ({ observation_id: p.id, report_id: "", sample_date: p.measured_at.slice(0, 10),
              value_as_reported: p.values[keys[0]], comparator: null, unit_as_reported: d!.series[keys[0]].unit, reported_range: null,
              plotted: true, plot_value: p.values[keys[0]], change_from_previous: null, excluded_reason: null })) }} />
        )}
      {d && keys.length > 0 && d.points.length > 0 && (
        <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label="Summary of recorded readings"><table className="w-full min-w-max text-sm">
          <caption className="sr-only">Summary of recorded readings</caption>
          <thead className="bg-muted/60 text-left text-xs text-muted-foreground"><tr>{["", "Readings", "First", "Latest", "Lowest–highest", "Mean", "Latest − first"].map((h) =>
            <th key={h} scope="col" className="px-3 py-2 font-semibold">{h}</th>)}</tr></thead>
          <tbody>{keys.map((k) => { const s = d.series[k].summary as unknown as Record<string, unknown>
            const v = (x: unknown) => (x && typeof x === "object" ? (x as { value: string }).value : (x as string)) ?? "—"
            return <tr key={k} className="border-t"><th scope="row" className="px-3 py-2 text-left">{d.series[k].label} ({d.series[k].unit})</th>
              <td className="px-3 py-2">{String(s.count)}</td><td className="px-3 py-2">{v(s.first)}</td><td className="px-3 py-2">{v(s.latest)}</td>
              <td className="px-3 py-2">{v(s.min)}–{v(s.max)}</td><td className="px-3 py-2">{v(s.mean)}</td>
              <td className="px-3 py-2">{v(s.difference_latest_minus_first) ?? "—"}</td></tr> })}</tbody>
        </table></div>
      )}
      {d && <p className="text-xs text-muted-foreground">{d.note} {(Object.values(d.series)[0]?.summary.difference_note) ?? ""}</p>}
    </Panel>
  )
}

function Trends() {
  const c = useConsents()
  const s = c.data?.status ?? {}
  const labs = s.health_data_storage?.granted && s.lab_report_processing?.granted
  // The default tab is chosen once consents are known (a ?tab= link wins), so it never flips after loading.
  const asked = new URLSearchParams(window.location.search).get("tab")
  if (c.isLoading) return <Skeleton className="h-72" />
  return (
    <Tabs defaultValue={asked === "vitals" || asked === "labs" ? asked : labs ? "labs" : "vitals"}>
      <TabsList className="grid h-auto w-full grid-cols-2 gap-1 p-1 group-data-[orientation=horizontal]/tabs:h-auto sm:w-96">
        <TabsTrigger value="labs" className="min-h-11"><FlaskConical aria-hidden="true" />Laboratory results</TabsTrigger>
        <TabsTrigger value="vitals" className="min-h-11"><HeartPulse aria-hidden="true" />Vital signs</TabsTrigger>
      </TabsList>
      <TabsContent value="labs" className="pt-3"><ConsentGate need={["health_data_storage", "lab_report_processing"]} what="laboratory trends"><LabTrends /></ConsentGate></TabsContent>
      <TabsContent value="vitals" className="pt-3"><ConsentGate need={["health_data_storage", "health_tracking"]} what="vital-sign trends"><VitalTrends /></ConsentGate></TabsContent>
    </Tabs>
  )
}

export function TrendsPage({ user }: { user: User }) {
  return (
    <AppShell current="trends" title="My Trends" user={user}>
      <Page wide>
        <PageHeader title="My Trends" description="Your confirmed values over time. Only results in the same unit are placed
          on one chart; values reported as a limit, or without a date, are listed but not plotted." />
        <ToneNote tone="info" title="Changes are arithmetic only">A number going up or down is not labelled as better or worse:
          no approved method for that exists in PreventVital. Each value keeps the range printed on its own report.</ToneNote>
        <Trends />
      </Page>
    </AppShell>
  )
}
