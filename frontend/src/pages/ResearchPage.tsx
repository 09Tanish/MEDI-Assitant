// Research administration dashboard (Phase 12, §19). Administrators only (the API enforces it). Every figure comes
// from an existing endpoint or a committed evidence file and is shown with its denominator, its source and, where
// recorded, a date. Engineering verification is kept visibly separate from clinical validation, which is not claimed.
import { useQueries } from "@tanstack/react-query"
import { Microscope } from "lucide-react"
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { AppShell } from "@/components/shell/AppShell"
import { EmptyState, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { EvidenceIntelligence } from "@/components/EvidenceIntelligence"
import { DocumentIntelligenceResearch } from "@/components/labs/DocumentIntelligenceResearch"
import { AccessibleChartTable } from "@/components/health/AccessibleChartTable"
import {
  ClaimsTable, DataTable, EmergencyTable, LabTable, NotProven, StatusLevelsTable, human, type Dashboard,
} from "@/components/evidence"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { api, ApiError } from "@/lib/api"
import { useTexts } from "@/i18n/page"
import { research } from "@/i18n/pages/research"
import type { User } from "@/lib/types"

type Counts = { complete: number; partial: number; missing: number }
export interface Coverage { conditions: { conditions: number; cells: number; totals: Counts; per_dimension: Record<string, Counts> }
  biomarkers: Record<string, unknown> }
export interface Corpus { corpus_files: number; open_ingestion_errors: number; documents_by_review_status: Record<string, number>
  sources_by_acquisition_status: Record<string, number>; health: { llm_provider: string; embedding_model: string
    semantic_model: boolean; vector_store: string; vectors?: Record<string, number>; unreviewed_allowed: boolean } }
interface EvalSet { items?: number; end_to_end?: { hybrid?: Record<string, unknown> }; retrieval?: { hybrid?: Record<string, number> } }
export interface Evaluation { available: boolean; results?: { backend: string; k: number; corpus: { documents: number; chunks: number
  embedding_model: string }; sets: Record<string, EvalSet> } }
export interface Release { capabilities: { capability: string; name: string; all_passed: boolean; cleared_for_clinical_use: boolean
  gates: { gate: string; name: string; status: string }[] }[] }
export interface Overview { evidence: { note: string; files: { path: string; sha256: string; last_committed: string | null }[] }
  security: { status: string; source?: string; scanned_at?: string; summary?: string; dependency_advisories?: number
    affected_packages?: string[]; static_analysis?: Record<string, number>; medium_findings?: { file: string; line: number
      test: string; text: string }[] } }
export interface VitaStatus { assistant: { mode: string; note: string; tools: number } }

const g = <T,>(path: string) => () => api<T>("GET", path)
const num = (v: unknown) => (typeof v === "number" ? (v <= 1 ? v.toFixed(3) : String(v)) : v == null ? "–" : String(v))

function CoverageChart({ c }: { c: Coverage }) {
  const { t } = useTexts(research)
  const rows = Object.entries(c.conditions.per_dimension).map(([k, v]) => ({ dim: human(k), ...v }))
    .sort((a, b) => a.complete - b.complete)
  const totals = c.conditions.totals
  return (
    <AccessibleChartTable caption={t("coverageCaption")} columns={[t("dimension"), t("covered"), t("partly"), t("missing")]}
      rows={rows.map((r) => [r.dim, r.complete, r.partial, r.missing])}
      summary={t("coverageSummary", { conditions: c.conditions.conditions, dimensions: Object.keys(c.conditions.per_dimension).length,
        cells: c.conditions.cells, complete: totals.complete, partial: totals.partial, missing: totals.missing })}>
      <div style={{ height: Math.max(320, rows.length * 18) }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} layout="vertical" margin={{ left: 8, right: 12 }}>
            <CartesianGrid stroke="var(--chart-grid)" horizontal={false} />
            <XAxis type="number" domain={[0, c.conditions.conditions]} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
            <YAxis type="category" dataKey="dim" width={170} tick={{ fontSize: 10, fill: "var(--muted-foreground)" }} interval={0} />
            <Tooltip contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8,
              color: "var(--popover-foreground)" }} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="complete" name={t("covered")} stackId="a" fill="var(--chart-1)" isAnimationActive={false} />
            <Bar dataKey="partial" name={t("partly")} stackId="a" fill="var(--chart-2)" isAnimationActive={false} />
            <Bar dataKey="missing" name={t("missing")} stackId="a" fill="var(--muted)" stroke="var(--border)" isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </AccessibleChartTable>
  )
}

function Research() {
  const { t } = useTexts(research)
  const [cov, corpus, evals, dash, release, overview, vita, items, pending] = useQueries({ queries: [
    { queryKey: ["r", "cov"], queryFn: g<Coverage>("/admin/knowledge/coverage") },
    { queryKey: ["r", "corpus"], queryFn: g<Corpus>("/admin/knowledge/corpus") },
    { queryKey: ["r", "eval"], queryFn: g<Evaluation>("/admin/knowledge/evaluation") },
    { queryKey: ["r", "dash"], queryFn: g<Dashboard>("/assurance/dashboard") },
    { queryKey: ["r", "release"], queryFn: g<Release>("/assurance/release-status") },
    { queryKey: ["r", "overview"], queryFn: g<Overview>("/admin/assurance/research-overview") },
    { queryKey: ["r", "vita"], queryFn: g<VitaStatus>("/vita/status") },
    { queryKey: ["r", "items"], queryFn: g<{ items: number; by_state: Record<string, number> }>("/admin/assurance/review-queue") },
    // Only the number is needed here: the list itself is on Knowledge Admin.
    { queryKey: ["r", "pending"], queryFn: g<{ total?: number }>("/admin/knowledge/documents?review_status=pending_review&page=1&per_page=1") },
  ] })
  if (overview.error instanceof ApiError && overview.error.status === 403)
    return <EmptyState icon={Microscope} title={t("adminNeeded")}>{t("adminNeededText")}</EmptyState>
  const ov = overview.data, d = dash.data
  const dated = new Map((ov?.evidence.files ?? []).map((f) => [f.path, f.last_committed]))
  const when = (src?: string) => (src ? t("committed", { source: src, date: dated.get(src) ?? t("dateNotRecorded") }) : t("sourceNotRecorded"))
  const q = items.data, pendingItems = q ? q.items - (q.by_state.approved ?? 0) - (q.by_state.retired ?? 0) : 0
  return (
    <Tabs defaultValue="knowledge" className="gap-4">
      <TabsList className="flex h-auto w-full flex-wrap justify-start group-data-[orientation=horizontal]/tabs:h-auto">
        {([["knowledge", "tabKnowledge"], ["intel", "tabIntel"], ["evaluation", "tabEvaluations"], ["docintel", "tabLab"], ["gates", "tabGates"], ["reviews", "tabReviews"],
          ["security", "tabSecurity"], ["evidence", "tabEvidence"]] as const).map(([v, l]) =>
          <TabsTrigger key={v} value={v} className="min-h-11 flex-none px-3">{t(l)}</TabsTrigger>)}
      </TabsList>

      <TabsContent value="knowledge" className="flex flex-col gap-6">
        <Section title={t("coverageTitle")} description={t("coverageText")}>
          <Panel>{cov.isLoading ? <Skeleton className="h-80" /> : cov.isError ? <ErrorState error={cov.error} what={t("whatCoverage")} />
            : <CoverageChart c={cov.data!} />}</Panel></Section>
        <Section title={t("sourcesIndex")}>
          {corpus.isLoading ? <Skeleton className="h-32" /> : corpus.isError ? <ErrorState error={corpus.error} what={t("whatCorpus")} /> : (
            <DataTable caption={t("corpusCaption")} head={[t("item"), t("value")]} rows={[
              [t("filesOnDisk"), String(corpus.data!.corpus_files)],
              [t("byReview"), Object.entries(corpus.data!.documents_by_review_status).map(([k, v]) => `${human(k)}: ${v}`).join(", ") || t("noneImported")],
              [t("byAcquisition"), Object.entries(corpus.data!.sources_by_acquisition_status).map(([k, v]) => `${human(k)}: ${v}`).join(", ") || t("noneRecorded")],
              [t("vectors"), Object.entries(corpus.data!.health.vectors ?? {}).map(([k, v]) => `${human(k)}: ${v}`).join(", ") || "–"],
              [t("ingestionErrors"), String(corpus.data!.open_ingestion_errors)],
              [t("unreviewedUsable"), corpus.data!.health.unreviewed_allowed ? t("yesDev") : t("no")],
            ]} />)}
        </Section>
        <Section title={t("modelLimits")} description={t("modelLimitsText")}>
          <DataTable caption={t("models")} head={[t("component"), t("configuration"), t("limitation")]} rows={[
            [t("assistant"), vita.data ? t("modeTools", { mode: human(vita.data.assistant.mode), tools: vita.data.assistant.tools }) : "–", vita.data?.assistant.note ?? "–"],
            [t("answers"), corpus.data ? t("languageModel", { provider: corpus.data.health.llm_provider }) : "–",
              t("answersLimit")],
            [t("retrieval"), corpus.data ? `${corpus.data.health.embedding_model} · ${corpus.data.health.vector_store}` : "–",
              t("retrievalLimit")],
          ]} />
        </Section>
      </TabsContent>

      <TabsContent value="intel"><EvidenceIntelligence /></TabsContent>

      <TabsContent value="evaluation" className="flex flex-col gap-6">
        {d?.disclaimer && <p role="note" className="rounded-xl border border-status-info/30 bg-status-info-soft p-3 text-sm">{d.disclaimer}</p>}
        <Section title={t("evaluationTitle")} description={evals.data?.results ? t("evaluationText", { k: evals.data.results.k,
          documents: evals.data.results.corpus.documents, chunks: evals.data.results.corpus.chunks,
          model: evals.data.results.corpus.embedding_model, when: when("docs/evaluation/ncd_cardiac_results.json") }) : undefined}>
          {evals.isLoading ? <Skeleton className="h-40" /> : evals.isError ? <ErrorState error={evals.error} what={t("whatEvaluation")} />
            : !evals.data!.available ? <p className="text-sm text-muted-foreground">{t("notMeasured")}</p> : (
            <DataTable caption={t("setsCaption")} head={[t("set"), t("items"), "Hit@k", "MRR@10", "nDCG@k", t("answerable"),
              t("supported"), t("behaviour"), t("emergencySensitivity")]}
              rows={Object.entries(evals.data!.results!.sets).map(([k, s]) => {
                const e = s.end_to_end?.hybrid ?? {}, r = s.retrieval?.hybrid ?? {}
                return [human(k), num(e.n ?? s.items), num(r["Hit@4"]), num(r["MRR@10"]), num(r["nDCG@4"]), num(e.answerable_answered),
                  num(e.sentences_supported), num(e.behaviour_accuracy), num(e.emergency_sensitivity)]
              })} />)}
        </Section>
        {d && <>
          <Section title={t("emergencyDetection")} description={Object.values(d.emergency).map((r) => r.source).filter(Boolean).map((s) => when(s)).join(" | ")}>
            <EmergencyTable d={d} /></Section>
          <Section title={t("claimVerification")}><ClaimsTable d={d} /></Section>
          <Section title={t("labExtraction")} description={`${d.lab_extraction.note ?? ""} ${when(d.lab_extraction.source)}`}><LabTable d={d} /></Section>
        </>}
      </TabsContent>

      <TabsContent value="docintel"><DocumentIntelligenceResearch /></TabsContent>

      <TabsContent value="gates" className="flex flex-col gap-6">
        <Section title={t("statusTitle")} description={t("statusText")}>
          {d ? <StatusLevelsTable d={d} /> : <Skeleton className="h-40" />}</Section>
        <Section title={t("gatesTitle")}>
          {release.isLoading ? <Skeleton className="h-40" /> : release.isError ? <ErrorState error={release.error} what={t("whatRelease")} /> : (
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">{release.data!.capabilities.map((c) => (
              <Panel key={c.capability}><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">{c.name}</h3>
                <Badge variant={c.cleared_for_clinical_use ? "secondary" : "outline"}>{c.cleared_for_clinical_use ? t("cleared") : t("notCleared")}</Badge></div>
                <ul className="mt-2 flex flex-col gap-1 text-sm">{c.gates.map((x) => <li key={x.gate} className="flex justify-between gap-3">
                  <span>{x.name}</span><span className="text-muted-foreground">{human(x.status)}</span></li>)}</ul></Panel>))}</div>)}
        </Section>
      </TabsContent>

      <TabsContent value="reviews" className="flex flex-col gap-6">
        <DataTable caption={t("pendingCaption")} head={[t("queue"), t("pending"), t("where")]} rows={[
          [t("clinicalItems"), items.data ? String(pendingItems) : "–", <a className="text-primary underline" href="/review">{t("clinicalReview")}</a>],
          [t("documentsAwaiting"), pending.data ? String(pending.data.total ?? "–") : "–", <a className="text-primary underline" href="/knowledge/admin">{t("knowledgeAdmin")}</a>],
          [t("incidents"), d ? String(d.incidents.total) : "–", t("incidentQueue")],
          [t("openHazards"), d ? t("hazardsOf", { open: d.hazards.open, total: d.hazards.total }) : "–", t("hazardLog")],
        ]} />
      </TabsContent>

      <TabsContent value="security" className="flex flex-col gap-4">
        {!ov ? <Skeleton className="h-40" /> : ov.security.status !== "recorded" ? <p className="text-sm text-muted-foreground">{t("noScan")}</p> : <>
          <p className="text-sm">{t("scanned", { summary: ov.security.summary ?? "", at: ov.security.scanned_at ?? "", when: when(ov.security.source) })}</p>
          <DataTable caption={t("scanCaption")} head={[t("check"), t("result")]} rows={[
            [t("advisories"), t("advisoriesLine", { n: String(ov.security.dependency_advisories), packages: ov.security.affected_packages?.join(", ") || t("noPackages") })],
            [t("staticHigh"), String(ov.security.static_analysis?.high ?? "–")],
            [t("staticMedium"), String(ov.security.static_analysis?.medium ?? "–")],
            [t("staticLow"), String(ov.security.static_analysis?.low ?? "–")]]} />
          {!!ov.security.medium_findings?.length && <DataTable caption={t("mediumFindings")} head={[t("file"), t("test"), t("finding")]}
            rows={ov.security.medium_findings.map((f) => [`${f.file}:${f.line}`, f.test, f.text])} />}
          <p className="text-sm text-muted-foreground">{t("scanLimit")}</p>
        </>}
      </TabsContent>

      <TabsContent value="evidence">
        {ov && <><p className="mb-2 text-sm text-muted-foreground">{ov.evidence.note}</p>
          <DataTable caption={t("evidenceCaption")} head={[t("file"), t("lastCommitted"), "SHA-256"]} rows={ov.evidence.files.map((f) =>
            [f.path, f.last_committed ?? t("notRecorded"), <span className="font-mono text-xs">{f.sha256.slice(0, 16)}…</span>])} /></>}
      </TabsContent>
    </Tabs>
  )
}

export function ResearchPage({ user }: { user: User }) {
  const { t } = useTexts(research)
  return (
    <AppShell current="research" title={t("page")} user={user}>
      <Page wide>
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("pageText")} />
        <NotProven><p>{t("notProven")}</p></NotProven>
        <Research />
      </Page>
    </AppShell>
  )
}
