// My Trends (Phase 12): confirmed laboratory values per test (server-built, compatible series only), a laboratory
// history table, recorded vital-sign readings and, since UX-04, a timeline. No trend is labelled better or worse: no approved methodology exists.
import { cn } from "@/lib/utils"
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { Columns2, FlaskConical, HeartPulse, History, Pin } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, EmptyState, ErrorState, Page, PageHeader, Panel, Section, useConsents } from "@/components/page"
import { BloodPressureChart } from "@/components/health/BloodPressureChart"
import { HistoricalTrendChart } from "@/components/health/HistoricalTrendChart"
import { MedicalIllustration, illustrationFor } from "@/components/health/MedicalIllustration"
import { LaboratoryHistoryMatrix } from "@/components/health/LaboratoryHistoryMatrix"
import { SmallMultipleCharts } from "@/components/health/SmallMultipleCharts"
import { AskVitaActions } from "@/components/health/AskVitaActions"
import { ToneNote } from "@/components/health/status"
import { LeftOut } from "@/components/health/LeftOut"
import { Timeline } from "@/components/health/Timeline"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { api } from "@/lib/api"
import { lastTest, openingTest, pinnedTests, rememberTest, savePinned } from "@/lib/trendPrefs"
import { PERIODS, filterTrend, vitalAsTrend } from "@/lib/trends"
import { ReportCompare } from "@/components/health/ReportCompare"
import type { LabReport, ConfirmedObservation, Trend, VitalTrend } from "@/lib/health"
import type { User } from "@/lib/types"
import { useTexts } from "@/i18n/page"
import { trends } from "@/i18n/pages/trends"

const sel = "min-h-11 rounded-md border border-input bg-transparent px-3 text-sm"

function LabTrends() {
  const { t } = useTexts(trends)
  const list = useQuery({ queryKey: ["lab-trends"], queryFn: () =>
    api<{ tests: { test_id: string; test_name: string; results: number; comparable: number }[]; notice: string }>("GET", "/labs/trends") })
  const obs = useQuery({ queryKey: ["lab-observations"], queryFn: () => api<{ observations: ConfirmedObservation[] }>("GET", "/labs/observations") })
  const [test, setTest] = React.useState<string | null>(null)
  const [last] = React.useState(lastTest)
  const [pins, setPins] = React.useState(pinnedTests)
  const tests = list.data?.tests ?? []
  const chosen = test ?? openingTest(tests, last)
  const choose = (id: string) => { setTest(id); rememberTest(id) }
  const pinned = tests.filter((x) => pins.includes(x.test_id))
  const togglePin = (id: string) => setPins((old) => {
    const next = old.includes(id) ? old.filter((x) => x !== id) : [...old, id]
    savePinned(next)
    return next
  })
  const tr = useQuery({ queryKey: ["lab-trend", chosen], enabled: !!chosen, queryFn: () => api<Trend>("GET", `/labs/trends/${chosen}`) })
  const reports = useQuery({ queryKey: ["lab-reports"], queryFn: () => api<{ reports: LabReport[] }>("GET", "/labs/reports") })
  const [period, setPeriod] = React.useState("all")
  const [lab, setLab] = React.useState("")
  const labOf = new Map((reports.data?.reports ?? []).map((r) => [r.id, r.lab_name || t("noLab")]))
  const labsHere = [...new Set((tr.data?.points ?? []).map((p) => labOf.get(p.report_id)).filter((x): x is string => !!x))].sort()
  const ofLab = lab && labsHere.includes(lab) ? new Set([...labOf].filter(([, n]) => n === lab).map(([id]) => id)) : null
  const shown = tr.data ? filterTrend(tr.data, period, ofLab) : null
  const undated = tr.data && period !== "all" ? tr.data.points.filter((p) => !p.sample_date).length : 0
  if (list.isLoading) return <Skeleton className="h-64" />
  if (list.isError) return <ErrorState error={list.error} what={t("errorWhat")} />
  if (!tests.length) return <><EmptyState icon={FlaskConical} title={t("emptyTitle")}
    action={<a className="text-sm font-medium text-primary underline" href="/labs">{t("upload")}</a>}>{t("emptyBody")}</EmptyState>
    {!!obs.data?.observations.length && <LeftOut uncatalogued={obs.data.observations.filter((o) => o.counted !== false)} />}</>
  return (
    <div className="flex flex-col gap-6">
      <Panel className="flex flex-col gap-4">
        {pinned.length > 0 && <div role="group" aria-label={t("pinned")} className="flex flex-wrap gap-2">
          {pinned.map((x) => <Button key={x.test_id} variant={x.test_id === chosen ? "default" : "outline"} aria-pressed={x.test_id === chosen}
            className="h-auto min-h-11 max-w-full whitespace-normal" onClick={() => choose(x.test_id)}>
            <Pin aria-hidden="true" />{x.test_name}</Button>)}</div>}
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="grid min-w-0 max-w-full gap-1"><label htmlFor="trend-test" className="text-sm font-medium">{t("test")}</label>
            <select id="trend-test" className={cn(sel, "w-full max-w-full min-w-0")} value={chosen ?? ""} onChange={(e) => choose(e.target.value)}>
              {tests.map((x) => <option key={x.test_id} value={x.test_id}>{t("comparable", { name: x.test_name, count: x.comparable })}</option>)}</select></div>
          {chosen && <Button variant="outline" className="min-h-11" aria-pressed={pins.includes(chosen)} onClick={() => togglePin(chosen)}>
            <Pin aria-hidden="true" />{pins.includes(chosen) ? t("unpin") : t("pin")}</Button>}
          <div className="grid gap-1"><label htmlFor="trend-period" className="text-sm font-medium">{t("period")}</label>
            <select id="trend-period" className={sel} value={period} onChange={(e) => setPeriod(e.target.value)}>
              {PERIODS.map(([v, l]) => <option key={v} value={v}>{l}{tr.data ? ` (${filterTrend(tr.data, v, ofLab).points.length})` : ""}</option>)}</select></div>
          {labsHere.length > 1 && <div className="grid gap-1"><label htmlFor="trend-lab" className="text-sm font-medium">{t("laboratory")}</label>
            <select id="trend-lab" className={sel} value={ofLab ? lab : ""} onChange={(e) => setLab(e.target.value)}>
              <option value="">{t("allLaboratories")}</option>{labsHere.map((l) => <option key={l}>{l}</option>)}</select></div>}
          {tr.data && <AskVitaActions name={tr.data.test_name} />}
        </div>
        <div className={cn("grid min-w-0 gap-4 lg:items-start", chosen && illustrationFor(chosen) && "lg:grid-cols-[minmax(0,1fr)_16rem]")}>
          {tr.isLoading ? <Skeleton className="h-60" /> : shown ? (shown.points.length
            ? <HistoricalTrendChart trend={shown} />
            : <p role="status" className="text-sm text-muted-foreground">{t("noneInPeriod")}</p>) : <div />}
          {chosen && illustrationFor(chosen) && <MedicalIllustration id={illustrationFor(chosen)!} size="md" />}
        </div>
        {(period !== "all" || ofLab) && <p className="text-xs text-muted-foreground">{t("previousAlways")}{undated ? ` ${t(undated > 1 ? "undatedMany" : "undatedOne", { count: undated })}` : ""}</p>}
        <LeftOut trend={tr.data} uncatalogued={(obs.data?.observations ?? []).filter((o) => o.counted !== false
          && !tests.some((x) => x.test_id === o.test_id))} />
        <p className="text-sm text-muted-foreground">{list.data!.notice}</p>
      </Panel>
      <Section title={t("glance")} description={t("glanceNote")}>
        <SmallMultipleCharts tests={tests} onSelect={(id) => { choose(id); window.scrollTo({ top: 0, behavior: "smooth" }) }} />
      </Section>
      <Section title={t("labHistory")} description={t("labHistoryNote")}>
        {obs.isLoading ? <Skeleton className="h-40" /> : <LaboratoryHistoryMatrix observations={obs.data?.observations ?? []} />}
      </Section>
    </div>
  )
}

function VitalTrends() {
  const { t } = useTexts(trends)
  const cat = useQuery({ queryKey: ["health-catalogue"], queryFn: () => api<{ kinds: { kind: string; label: string }[] }>("GET", "/health/catalogue"), staleTime: Infinity })
  const [kind, setKind] = React.useState("blood_pressure")
  const [days, setDays] = React.useState("365")
  const [source, setSource] = React.useState("")
  const q = useQuery({ queryKey: ["vital-trend", kind, days, source], queryFn: ({ signal }) => api<VitalTrend>("GET",
    `/health/trends?kind=${kind}&days=${days}${source ? `&source=${encodeURIComponent(source)}` : ""}`, undefined, signal) })
  const d = q.data
  const keys = d ? Object.keys(d.series) : []
  return (
    <Panel className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-3">
        <div className="grid gap-1"><label htmlFor="vt-kind" className="text-sm font-medium">{t("measurement")}</label>
          <select id="vt-kind" className={sel} value={kind} onChange={(e) => { setKind(e.target.value); setSource("") }}>
            {(cat.data?.kinds ?? [{ kind: "blood_pressure", label: t("bloodPressure") }]).map((k) => <option key={k.kind} value={k.kind}>{k.label}</option>)}</select></div>
        <div className="grid gap-1"><label htmlFor="vt-days" className="text-sm font-medium">{t("period")}</label>
          <select id="vt-days" className={sel} value={days} onChange={(e) => setDays(e.target.value)}>
            {PERIODS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
        {(source || Object.keys(d?.sources ?? {}).length > 1) && <div className="grid gap-1"><label htmlFor="vt-source" className="text-sm font-medium">{t("source")}</label>
          <select id="vt-source" className={sel} value={source} onChange={(e) => setSource(e.target.value)}><option value="">{t("allSources")}</option>
            {Object.entries(d?.sources ?? {}).map(([k, n]) => <option key={k} value={k}>{k.replace(/_/g, " ")} ({n})</option>)}
            {source && !(source in (d?.sources ?? {})) && <option value={source}>{source.replace(/_/g, " ")} (0)</option>}</select></div>}
      </div>
      {(kind === "blood_pressure" || kind === "heart_rate") && illustrationFor(kind) && (
        <MedicalIllustration id={illustrationFor(kind)!} size="sm" className="sm:max-w-xs"
          caption={t("heart")} />)}
      {q.isLoading ? <Skeleton className="h-60" /> : q.isError ? <ErrorState error={q.error} what={t("readingsWhat")} /> : !d!.points.length
        ? <p className="text-sm text-muted-foreground">{d!.missing ?? t("noReadings")}</p>
        : kind === "blood_pressure" ? <BloodPressureChart trend={d!} /> : (
          <HistoricalTrendChart trend={vitalAsTrend(d!)} />
        )}
      {d && keys.length > 0 && d.points.length > 0 && (
        <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label={t("summary")}><table className="w-full min-w-max text-sm">
          <caption className="sr-only">{t("summary")}</caption>
          <thead className="bg-muted/60 text-left text-xs text-muted-foreground"><tr>{["", t("readings"), t("first"), t("latest"), t("range"), t("mean"), t("difference")].map((h) =>
            <th key={h} scope="col" className="px-3 py-2 font-semibold">{h}</th>)}</tr></thead>
          <tbody>{keys.filter((k) => d.series[k].summary).map((k) => { const s = d.series[k].summary as unknown as Record<string, unknown>
            const v = (x: unknown) => (x && typeof x === "object" ? (x as { value: string }).value : (x as string)) ?? "—"
            return <tr key={k} className="border-t"><th scope="row" className="px-3 py-2 text-left">{d.series[k].label} ({d.series[k].unit})</th>
              <td className="px-3 py-2">{String(s.count)}</td><td className="px-3 py-2">{v(s.first)}</td><td className="px-3 py-2">{v(s.latest)}</td>
              <td className="px-3 py-2">{v(s.min)}–{v(s.max)}</td><td className="px-3 py-2">{v(s.mean)}</td>
              <td className="px-3 py-2">{v(s.difference_latest_minus_first) ?? "—"}</td></tr> })}</tbody>
        </table></div>
      )}
      {d && <p className="text-xs text-muted-foreground">{d.note} {(Object.values(d.series)[0]?.summary?.difference_note) ?? ""}</p>}
    </Panel>
  )
}

function Trends() {
  const { t } = useTexts(trends)
  const c = useConsents()
  const s = c.data?.status ?? {}
  const labs = s.health_data_storage?.granted && s.lab_report_processing?.granted
  // The default tab is chosen once consents are known (a ?tab= link wins), so it never flips after loading.
  const asked = new URLSearchParams(window.location.search).get("tab")
  if (c.isLoading) return <Skeleton className="h-72" />
  return (
    <Tabs defaultValue={asked && ["labs", "vitals", "compare", "timeline"].includes(asked) ? asked : labs ? "labs" : "vitals"}>
      <TabsList className="grid h-auto w-full grid-cols-1 gap-1 p-1 group-data-[orientation=horizontal]/tabs:h-auto min-[480px]:grid-cols-2 lg:w-[48rem] lg:grid-cols-4">
        <TabsTrigger value="labs" className="min-h-11"><FlaskConical aria-hidden="true" />{t("labTab")}</TabsTrigger>
        <TabsTrigger value="vitals" className="min-h-11"><HeartPulse aria-hidden="true" />{t("vitalTab")}</TabsTrigger>
        <TabsTrigger value="compare" className="min-h-11"><Columns2 aria-hidden="true" />{t("compareTab")}</TabsTrigger>
        <TabsTrigger value="timeline" className="min-h-11"><History aria-hidden="true" />{t("timelineTab")}</TabsTrigger>
      </TabsList>
      <TabsContent value="labs" className="pt-3"><ConsentGate need={["health_data_storage", "lab_report_processing"]} what={t("needLabs")}><LabTrends /></ConsentGate></TabsContent>
      <TabsContent value="vitals" className="pt-3"><ConsentGate need={["health_data_storage", "health_tracking"]} what={t("needVitals")}><VitalTrends /></ConsentGate></TabsContent>
      <TabsContent value="compare" className="pt-3"><ConsentGate need={["health_data_storage", "lab_report_processing"]} what={t("needCompare")}><ReportCompare /></ConsentGate></TabsContent>
      <TabsContent value="timeline" className="pt-3"><Timeline /></TabsContent>
    </Tabs>
  )
}

export function TrendsPage({ user }: { user: User }) {
  const { t } = useTexts(trends)
  return (
    <AppShell current="trends" title={t("title")} user={user}>
      <Page wide>
        <PageHeader title={t("title")} description={t("intro")} />
        <ToneNote tone="info" title={t("arithmeticTitle")}>{t("arithmetic")}</ToneNote>
        <Trends />
      </Page>
    </AppShell>
  )
}
