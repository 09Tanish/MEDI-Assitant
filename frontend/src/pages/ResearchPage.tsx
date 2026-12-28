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
  const rows = Object.entries(c.conditions.per_dimension).map(([k, v]) => ({ dim: human(k), ...v }))
    .sort((a, b) => a.complete - b.complete)
  const t = c.conditions.totals
  return (
    <AccessibleChartTable caption="Knowledge coverage per topic dimension" columns={["Dimension", "Covered", "Partly", "Missing"]}
      rows={rows.map((r) => [r.dim, r.complete, r.partial, r.missing])}
      summary={`${c.conditions.conditions} conditions × ${Object.keys(c.conditions.per_dimension).length} dimensions = ${c.conditions.cells} cells: ${t.complete} covered, ${t.partial} partly covered, ${t.missing} missing. Least-covered dimensions first.`}>
      <div style={{ height: Math.max(320, rows.length * 18) }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} layout="vertical" margin={{ left: 8, right: 12 }}>
            <CartesianGrid stroke="var(--chart-grid)" horizontal={false} />
            <XAxis type="number" domain={[0, c.conditions.conditions]} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
            <YAxis type="category" dataKey="dim" width={170} tick={{ fontSize: 10, fill: "var(--muted-foreground)" }} interval={0} />
            <Tooltip contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8,
              color: "var(--popover-foreground)" }} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="complete" name="Covered" stackId="a" fill="var(--chart-1)" isAnimationActive={false} />
            <Bar dataKey="partial" name="Partly" stackId="a" fill="var(--chart-2)" isAnimationActive={false} />
            <Bar dataKey="missing" name="Missing" stackId="a" fill="var(--muted)" stroke="var(--border)" isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </AccessibleChartTable>
  )
}

function Research() {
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
    return <EmptyState icon={Microscope} title="Administrator role needed">This dashboard is for administrators. Roles are
      assigned by an administrator, never through registration.</EmptyState>
  const ov = overview.data, d = dash.data
  const dated = new Map((ov?.evidence.files ?? []).map((f) => [f.path, f.last_committed]))
  const when = (src?: string) => (src ? `${src} · committed ${dated.get(src) ?? "date not recorded"}` : "source not recorded")
  const q = items.data, pendingItems = q ? q.items - (q.by_state.approved ?? 0) - (q.by_state.retired ?? 0) : 0
  return (
    <Tabs defaultValue="knowledge" className="gap-4">
      <TabsList className="flex h-auto w-full flex-wrap justify-start group-data-[orientation=horizontal]/tabs:h-auto">
        {[["knowledge", "Knowledge"], ["intel", "Evidence intelligence"], ["evaluation", "Evaluations"], ["docintel", "Lab documents"], ["gates", "Release gates"], ["reviews", "Reviews"],
          ["security", "Security"], ["evidence", "Evidence files"]].map(([v, l]) =>
          <TabsTrigger key={v} value={v} className="min-h-11 flex-none px-3">{l}</TabsTrigger>)}
      </TabsList>

      <TabsContent value="knowledge" className="flex flex-col gap-6">
        <Section title="Knowledge coverage" description="Which aspects of each condition the acquired sources cover.">
          <Panel>{cov.isLoading ? <Skeleton className="h-80" /> : cov.isError ? <ErrorState error={cov.error} what="Coverage" />
            : <CoverageChart c={cov.data!} />}</Panel></Section>
        <Section title="Sources and index">
          {corpus.isLoading ? <Skeleton className="h-32" /> : corpus.isError ? <ErrorState error={corpus.error} what="The corpus" /> : (
            <DataTable caption="Corpus status" head={["Item", "Value"]} rows={[
              ["Corpus files on disk", String(corpus.data!.corpus_files)],
              ["Documents by review status", Object.entries(corpus.data!.documents_by_review_status).map(([k, v]) => `${human(k)}: ${v}`).join(", ") || "none imported"],
              ["Sources by acquisition status", Object.entries(corpus.data!.sources_by_acquisition_status).map(([k, v]) => `${human(k)}: ${v}`).join(", ") || "none recorded"],
              ["Vectors", Object.entries(corpus.data!.health.vectors ?? {}).map(([k, v]) => `${human(k)}: ${v}`).join(", ") || "–"],
              ["Open ingestion errors", String(corpus.data!.open_ingestion_errors)],
              ["Unreviewed sources usable", corpus.data!.health.unreviewed_allowed ? "Yes (development only; answers labelled)" : "No"],
            ]} />)}
        </Section>
        <Section title="Model limitations" description="What generates or ranks text in this deployment.">
          <DataTable caption="Models" head={["Component", "Configuration", "Limitation"]} rows={[
            ["VITA assistant", vita.data ? `${human(vita.data.assistant.mode)} · ${vita.data.assistant.tools} tools` : "–", vita.data?.assistant.note ?? "–"],
            ["Knowledge answers", corpus.data ? `language model: ${corpus.data.health.llm_provider}` : "–",
              "Answers are assembled from retrieved, cited passages; there is no clinical validation of answer quality."],
            ["Retrieval", corpus.data ? `${corpus.data.health.embedding_model} · ${corpus.data.health.vector_store}` : "–",
              "Similarity is not medical confidence and is never shown to patients as such."],
          ]} />
        </Section>
      </TabsContent>

      <TabsContent value="intel"><EvidenceIntelligence /></TabsContent>

      <TabsContent value="evaluation" className="flex flex-col gap-6">
        {d?.disclaimer && <p role="note" className="rounded-xl border border-status-info/30 bg-status-info-soft p-3 text-sm">{d.disclaimer}</p>}
        <Section title="Retrieval and answer evaluation" description={evals.data?.results ? `Hybrid retrieval, k=${evals.data.results.k}, ${evals.data.results.corpus.documents} documents / ${evals.data.results.corpus.chunks} chunks, ${evals.data.results.corpus.embedding_model}. ${when("docs/evaluation/ncd_cardiac_results.json")}` : undefined}>
          {evals.isLoading ? <Skeleton className="h-40" /> : evals.isError ? <ErrorState error={evals.error} what="The evaluation" />
            : !evals.data!.available ? <p className="text-sm text-muted-foreground">Not measured.</p> : (
            <DataTable caption="Evaluation sets" head={["Set", "Items", "Hit@k", "MRR@10", "nDCG@k", "Answerable answered",
              "Sentences supported", "Behaviour accuracy", "Emergency sensitivity"]}
              rows={Object.entries(evals.data!.results!.sets).map(([k, s]) => {
                const e = s.end_to_end?.hybrid ?? {}, r = s.retrieval?.hybrid ?? {}
                return [human(k), num(e.n ?? s.items), num(r["Hit@4"]), num(r["MRR@10"]), num(r["nDCG@4"]), num(e.answerable_answered),
                  num(e.sentences_supported), num(e.behaviour_accuracy), num(e.emergency_sensitivity)]
              })} />)}
        </Section>
        {d && <>
          <Section title="Emergency detection" description={Object.values(d.emergency).map((r) => r.source).filter(Boolean).map((s) => when(s)).join(" | ")}>
            <EmergencyTable d={d} /></Section>
          <Section title="Claim verification"><ClaimsTable d={d} /></Section>
          <Section title="Lab extraction" description={`${d.lab_extraction.note ?? ""} ${when(d.lab_extraction.source)}`}><LabTable d={d} /></Section>
        </>}
      </TabsContent>

      <TabsContent value="docintel"><DocumentIntelligenceResearch /></TabsContent>

      <TabsContent value="gates" className="flex flex-col gap-6">
        <Section title="Engineering and clinical status" description="Technical verification is engineering evidence. Clinical
          review, clinical validation and authorisation are separate gates and are shown separately.">
          {d ? <StatusLevelsTable d={d} /> : <Skeleton className="h-40" />}</Section>
        <Section title="Release gates per capability">
          {release.isLoading ? <Skeleton className="h-40" /> : release.isError ? <ErrorState error={release.error} what="Release status" /> : (
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">{release.data!.capabilities.map((c) => (
              <Panel key={c.capability}><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">{c.name}</h3>
                <Badge variant={c.cleared_for_clinical_use ? "secondary" : "outline"}>{c.cleared_for_clinical_use ? "Cleared" : "Not cleared for clinical use"}</Badge></div>
                <ul className="mt-2 flex flex-col gap-1 text-sm">{c.gates.map((x) => <li key={x.gate} className="flex justify-between gap-3">
                  <span>{x.name}</span><span className="text-muted-foreground">{human(x.status)}</span></li>)}</ul></Panel>))}</div>)}
        </Section>
      </TabsContent>

      <TabsContent value="reviews" className="flex flex-col gap-6">
        <DataTable caption="Pending reviews" head={["Queue", "Pending", "Where"]} rows={[
          ["Clinical review items not approved", items.data ? String(pendingItems) : "–", <a className="text-primary underline" href="/review">Clinical review</a>],
          ["Knowledge documents awaiting review", pending.data ? String(pending.data.total ?? "–") : "–", <a className="text-primary underline" href="/knowledge/admin">Knowledge admin</a>],
          ["Incident reports", d ? String(d.incidents.total) : "–", "Administrator incident queue (API)"],
          ["Open hazards", d ? `${d.hazards.open} of ${d.hazards.total}` : "–", "docs/safety hazard log"],
        ]} />
      </TabsContent>

      <TabsContent value="security" className="flex flex-col gap-4">
        {!ov ? <Skeleton className="h-40" /> : ov.security.status !== "recorded" ? <p className="text-sm text-muted-foreground">No
          security scan is recorded.</p> : <>
          <p className="text-sm">{ov.security.summary} Scanned {ov.security.scanned_at} · {when(ov.security.source)}</p>
          <DataTable caption="Security scan summary" head={["Check", "Result"]} rows={[
            ["Dependency advisories (unique)", `${ov.security.dependency_advisories} in ${ov.security.affected_packages?.join(", ") || "no packages"}`],
            ["Static analysis: high", String(ov.security.static_analysis?.high ?? "–")],
            ["Static analysis: medium", String(ov.security.static_analysis?.medium ?? "–")],
            ["Static analysis: low", String(ov.security.static_analysis?.low ?? "–")]]} />
          {!!ov.security.medium_findings?.length && <DataTable caption="Medium findings" head={["File", "Test", "Finding"]}
            rows={ov.security.medium_findings.map((f) => [`${f.file}:${f.line}`, f.test, f.text])} />}
          <p className="text-sm text-muted-foreground">Automated scans, not a penetration test. Triage: docs/security/SECURITY_VALIDATION_PLAN.md.</p>
        </>}
      </TabsContent>

      <TabsContent value="evidence">
        {ov && <><p className="mb-2 text-sm text-muted-foreground">{ov.evidence.note}</p>
          <DataTable caption="Evidence files" head={["File", "Last committed", "SHA-256"]} rows={ov.evidence.files.map((f) =>
            [f.path, f.last_committed ?? "not recorded", <span className="font-mono text-xs">{f.sha256.slice(0, 16)}…</span>])} /></>}
      </TabsContent>
    </Tabs>
  )
}

export function ResearchPage({ user }: { user: User }) {
  return (
    <AppShell current="research" title="Research admin" user={user}>
      <Page wide>
        <PageHeader eyebrow="Administration" title="Research and evidence" description="Measured engineering evidence with
          denominators, sources and dates. None of it is clinical validation." />
        <NotProven><p>Nothing here shows that PreventVital is clinically safe or useful. The figures are engineering measurements on
          developer-written sets; no clinician has validated them and no study with patients or users has been done.</p></NotProven>
        <Research />
      </Page>
    </AppShell>
  )
}
