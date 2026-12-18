// Phase 21 research view: the frozen synthetic benchmark and this deployment's operational counts, in two separate
// sections that are never combined. Every figure comes from the API (a committed results file or an aggregate
// query); a missing measurement is shown as "not measured". Small operational counts are suppressed by the server.
import { useQuery } from "@tanstack/react-query"
import { ErrorState, Section } from "@/components/page"
import { DataTable, human } from "@/components/evidence"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"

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

const SHOWN: [string, string][] = [
  ["complete_observation_recall", "Complete observations found"], ["complete_observation_precision", "Complete observation precision"],
  ["numeric_exact_match", "Numeric values exact"], ["unit_accuracy", "Units"], ["reference_interval_accuracy", "Reference intervals"],
  ["whole_report_exact", "Whole report exact"], ["false_acceptance", "Wrong among not-highlighted"],
  ["no_mandatory_check_wrong_rate", "Wrong among no mandatory check"],
]

export function fmtMetric(m: Metric | undefined): string {
  if (m == null) return "not measured"
  if (typeof m === "number") return m.toFixed(3)
  if (m.value == null) return "not measured"
  const ci = m.ci_low != null && m.ci_high != null ? ` (95% CI ${m.ci_low.toFixed(3)}–${m.ci_high.toFixed(3)})` : ""
  return `${m.value.toFixed(3)}${ci}${m.n != null ? `, n=${m.n}` : ""}`
}
const cell = (c: Cell | undefined, threshold: number) => (!c ? "–" : c.suppressed ? `fewer than ${threshold}` : String(c.count))

/** An empty count table says so instead of showing a bare header. */
const orNone = (r: React.ReactNode[][]) => (r.length ? r : [["None recorded", "0"]])

export function DocumentIntelligenceResearch() {
  const q = useQuery({ queryKey: ["r", "docintel"], queryFn: () => api<DocIntel>("GET", "/admin/assurance/document-intelligence") })
  if (q.isLoading) return <Skeleton className="h-64" />
  if (q.isError) return <ErrorState error={q.error} what="Document intelligence results" />
  const { synthetic: syn, operational: op } = q.data!
  const t = op.small_count_threshold
  const rows = (o: Record<string, Cell>) => Object.entries(o).map(([k, v]) => [human(k), cell(v, t)])
  return (
    <div className="flex flex-col gap-6">
      <Section title="Synthetic benchmark (generated reports)" description="Generated, synthetic laboratory reports with
        known answers. They are not real patient reports and are not representative of real clinical practice; these
        figures are engineering measurements, not clinical validation.">
        {syn.status !== "measured" ? <p className="text-sm text-muted-foreground">Not measured.</p> : <>
          <p className="text-sm">{syn.dataset ? `${syn.dataset.base_reports} base reports, ${syn.dataset.documents} documents
            (${syn.dataset.generator}). ` : ""}{syn.note} Source: {syn.source}</p>
          <DataTable caption="Synthetic benchmark results by pipeline and split" head={["Pipeline", "Split", ...SHOWN.map(([, l]) => l)]}
            rows={(syn.pipelines ?? []).map((p) => [p.pipeline, p.split, ...SHOWN.map(([k]) => fmtMetric(p.metrics[k]))])} />
        </>}
      </Section>
      <Section title="This deployment (operational counts)" description={op.note}>
        <div className="grid gap-4 2xl:grid-cols-2">
          <DataTable caption="Reports by status" head={["Status", "Reports"]} rows={orNone(rows(op.reports_by_status))} />
          <DataTable caption="Reports by document type" head={["Document type", "Reports"]} rows={orNone(rows(op.reports_by_document_class))} />
          <DataTable caption="Failed reports by reason" head={["Reason", "Reports"]} rows={orNone(rows(op.failures_by_code))} />
          <DataTable caption="Extracted results" head={["Item", "Results"]} rows={[
            ["All results", cell(op.observations, t)], ["With source position", cell(op.observations_with_provenance, t)],
            ...rows(op.observations_by_route).map(([k, v]) => [`Read via ${k}`, v]),
            ["With a mandatory check", cell(op.observations_with_mandatory_checks, t)],
            ["With fields the user verified", cell(op.observations_with_user_verified_fields, t)]]} />
        </div>
        <p className="text-xs text-muted-foreground">Counts from 1 to {t - 1} are not shown exactly. No names, values or files are included.</p>
      </Section>
    </div>
  )
}
