// Phase 21 research view: the frozen synthetic benchmark and this deployment's operational counts, in two separate
// sections that are never combined. Every figure comes from the API (a committed results file or an aggregate
// query); a missing measurement is shown as "not measured". Small operational counts are suppressed by the server.
import { useQuery } from "@tanstack/react-query"
import { ErrorState, Section } from "@/components/page"
import { DataTable, human } from "@/components/evidence"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import { pageText, useTexts } from "@/i18n/page"
import { docResearch } from "@/i18n/pages/docResearch"

type Cell = { count: number | null; suppressed: boolean }
type Metric = { value: number | null; ci_low?: number | null; ci_high?: number | null; n?: number | null } | number | null
export interface DocIntel {
  synthetic: { status: "measured" | "not_measured"; source?: string; note?: string
    dataset?: { base_reports: number; documents: number; generator: string; frozen_sha256?: string } | null
    splits?: Record<string, { base_reports: number; documents: number }> | null
    pipelines?: { pipeline: string; split: string; metrics: Record<string, Metric> }[] | null }
  operational: { note: string; small_count_threshold: number
    reports_by_status: Record<string, Cell>; reports_by_document_class: Record<string, Cell>
    failures_by_code: Record<string, Cell>; observations: Cell; observations_with_provenance: Cell
    observations_by_route: Record<string, Cell>; observations_with_mandatory_checks: Cell
    observations_with_user_verified_fields: Cell }
}

const SHOWN = ["complete_observation_recall", "complete_observation_precision", "numeric_exact_match", "unit_accuracy",
  "reference_interval_accuracy", "whole_report_exact", "false_acceptance", "no_mandatory_check_wrong_rate"] as const

export function fmtMetric(m: Metric | undefined, notMeasured = pageText(docResearch, "notMeasured", "en").text): string {
  if (m == null) return notMeasured
  if (typeof m === "number") return m.toFixed(3)
  if (m.value == null) return notMeasured
  const ci = m.ci_low != null && m.ci_high != null ? ` (95% CI ${m.ci_low.toFixed(3)}–${m.ci_high.toFixed(3)})` : ""
  return `${m.value.toFixed(3)}${ci}${m.n != null ? `, n=${m.n}` : ""}`
}


export function DocumentIntelligenceResearch() {
  const { t: tx } = useTexts(docResearch)
  const q = useQuery({ queryKey: ["r", "docintel"], queryFn: () => api<DocIntel>("GET", "/admin/assurance/document-intelligence") })
  if (q.isLoading) return <Skeleton className="h-64" />
  if (q.isError) return <ErrorState error={q.error} what={tx("what")} />
  const { synthetic: syn, operational: op } = q.data!
  const t = op.small_count_threshold
  const cell = (c: Cell | undefined, threshold: number) => (!c ? "–" : c.suppressed ? tx("fewer", { count: threshold }) : String(c.count))
  const rows = (o: Record<string, Cell>) => Object.entries(o).map(([k, v]) => [human(k), cell(v, t)])
  /** An empty count table says so instead of showing a bare header. */
  const orNone = (r: React.ReactNode[][]) => (r.length ? r : [[tx("noneRecorded"), "0"]])
  return (
    <div className="flex flex-col gap-6">
      <Section title={tx("synthetic")} description={tx("syntheticNote")}>
        {syn.status !== "measured" ? <p className="text-sm text-muted-foreground">{tx("notMeasuredYet")}</p> : <>
          <p className="text-sm">{syn.dataset ? `${tx("dataset", { base: syn.dataset.base_reports, documents: syn.dataset.documents,
            generator: syn.dataset.generator })} ` : ""}{syn.note} {tx("source", { source: syn.source ?? "" })}</p>
          <DataTable caption={tx("benchmarkCaption")} head={[tx("pipeline"), tx("split"), ...SHOWN.map((k) => tx(`metric.${k}`))]}
            rows={(syn.pipelines ?? []).map((p) => [p.pipeline, p.split, ...SHOWN.map((k) => fmtMetric(p.metrics[k], tx("notMeasured")))])} />
        </>}
      </Section>
      <Section title={tx("operational")} description={op.note}>
        <div className="grid gap-4 2xl:grid-cols-2">
          <DataTable caption={tx("byStatus")} head={[tx("status"), tx("reports")]} rows={orNone(rows(op.reports_by_status))} />
          <DataTable caption={tx("byType")} head={[tx("documentType"), tx("reports")]} rows={orNone(rows(op.reports_by_document_class))} />
          <DataTable caption={tx("byReason")} head={[tx("reason"), tx("reports")]} rows={orNone(rows(op.failures_by_code))} />
          <DataTable caption={tx("extracted")} head={[tx("item"), tx("results")]} rows={[
            [tx("all"), cell(op.observations, t)], [tx("withPosition"), cell(op.observations_with_provenance, t)],
            ...rows(op.observations_by_route).map(([k, v]) => [tx("readVia", { route: k }), v]),
            [tx("mandatory"), cell(op.observations_with_mandatory_checks, t)],
            [tx("verified"), cell(op.observations_with_user_verified_fields, t)]]} />
        </div>
        <p className="text-sm text-muted-foreground">{tx("suppressed", { max: t - 1 })}</p>
      </Section>
    </div>
  )
}
