// Phase 18B evidence-intelligence dashboard (§6). Every figure comes from GET /admin/knowledge/evidence-intelligence,
// which reads committed registries and the live review queue; nothing is hardcoded here. Each table states its
// denominator, and the source files are listed with their timestamps. Filters are applied by the server.
import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { ErrorState, Section } from "@/components/page"
import { DataTable, human } from "@/components/evidence"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"

type Counts = Record<string, number>
export interface EvidenceIntel {
  generated_at: string
  filters: Record<string, string>
  filter_options: Record<"disease" | "source_type" | "geography" | "review_status", string[]>
  sources: { denominator: number; matching_filters: number; eligible_for_retrieval: number; by_source_type: Counts
    by_disease: Counts; by_review_status: Counts; india_or_south_asia: number; currency_review_flags: number
    excluded_reasons: Counts }
  guidelines: { families: number; versions: number; by_state: Counts; active: number }
  conflicts: { total: number; unresolved: number; items: { conflict_id: string; concept: string; state: string
    source_pairs: number; explanations: Counts; candidate_disagreement: boolean }[] }
  retractions: { last_run: string | null; targets: number | null; findings: number; services_failed: string[]
    scheduler: { configured: boolean; verified: boolean }; quarantined_active: number }
  integrity: { manifest_files: number; manifest_created: string | null; note: string }
  duplicates: { documents: number; exact: number; identifier: number; near: number; unique_documents_estimate: number
    version_relationships: number }
  applicability: { sources: number; stated: Counts }
  terminology: { terms: number; active: number; reviewed: number; mesh: Counts; regional_forms: number
    regional_by_language: Counts; regional_active: number }
  illustrations: { illustrations: number; illustrations_with_exact_concept: number; conditions: number
    conditions_with_exact_illustration: number; illustrations_unmapped: number; production_status: Counts
    servier_assets: number }
  question_bank: { total: number; by_category: Counts; by_split: Counts; targets: Counts }
  review_tasks: Counts
  review_queue: { items: number; by_state: Counts; verified_reviewers: number; generated_at: string; note: string } | null
  unanswered: { live: { since: string; real: Record<string, Counts>; synthetic: Record<string, Counts>; note: string } | null
    synthetic_evaluation: Record<string, Counts> | null
    gap_backlog: { question_category: string; cause: string; count: number; priority: number; status: string }[] }
  evaluation: { phase18a: Metrics; phase18b: Metrics; phase18b_title_rule_reapplied: Record<string, number | null> | null
    locked_holdout: Record<string, unknown>; locked_holdout_run1: Record<string, unknown> | null; relevance_note: string } | null
  limitations: string[]
  provenance: Record<string, { file: string; present: boolean; modified?: string }>
}
type Metrics = { retrieval: Record<string, number | null>; end_to_end: Record<string, number | null> }

const FILTERS = [["disease", "Disease area"], ["source_type", "Source type"], ["geography", "Geography"],
  ["review_status", "Review status"]] as const
const pct = (n: number, d: number) => (d ? `${n} of ${d} (${((100 * n) / d).toFixed(1)}%)` : `${n} of 0`)
const fmt = (v: unknown) => (v == null ? "not measured" : typeof v === "number" ? (Number.isInteger(v) ? String(v)
  : v > 1 ? v.toFixed(1) : v.toFixed(3)) : String(v))
const rows = (c: Counts, total?: number) => Object.entries(c).sort((a, b) => b[1] - a[1])
  .map(([k, v]) => [human(k), total == null ? String(v) : pct(v, total)])
const orNone = (r: React.ReactNode[][], msg: string) => (r.length ? r : [[msg, "–"]])
const conf = (c: Counts) => `${c.confirmed ?? 0} confirmed · ${c.candidate ?? 0} candidate`

export function EvidenceIntelligence() {
  const [f, setF] = useState<Record<string, string>>({})
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString()
  const q = useQuery({ queryKey: ["r", "intel", qs], queryFn: () =>
    api<EvidenceIntel>("GET", `/admin/knowledge/evidence-intelligence${qs ? `?${qs}` : ""}`) })
  if (q.isError) return <ErrorState error={q.error} what="Evidence intelligence" />
  const x = q.data
  if (!x) return <Skeleton className="h-96" />
  const s = x.sources, sel = "min-h-11 rounded-md border border-input bg-transparent px-3 text-sm"
  return (
    <div className="flex flex-col gap-6">
      <form className="flex flex-wrap items-end gap-3" aria-label="Evidence filters" onSubmit={(e) => e.preventDefault()}>
        {FILTERS.map(([k, label]) => (
          <label key={k} className="flex flex-col gap-1 text-xs font-medium">{label}
            <select className={sel} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
              <option value="">All</option>
              {x.filter_options[k].map((o) => <option key={o} value={o}>{human(o)}</option>)}
            </select></label>))}
        <p className="text-xs text-muted-foreground">Generated {x.generated_at}. Filters apply to the source tables.</p>
      </form>

      <Section title="Sources" description={`${pct(s.matching_filters, s.denominator)} register records match the filters.
        Evidence type describes study design; it is not a quality grade.`}>
        <DataTable caption="Source summary" head={["Measure", "Value"]} rows={[
          ["Eligible for retrieval (all records)", pct(s.eligible_for_retrieval, s.denominator)],
          ["India or South Asia (matching)", pct(s.india_or_south_asia, s.matching_filters)],
          ["Flagged for currency review (matching)", String(s.currency_review_flags)],
          ...Object.entries(s.excluded_reasons).map(([k, v]) => [`Excluded: ${human(k)}`, String(v)]),
        ]} />
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption="Matching sources by evidence type" head={["Evidence type", "Sources"]}
            rows={rows(s.by_source_type, s.matching_filters)} />
          <DataTable caption="Matching sources by disease area" head={["Disease area", "Sources"]}
            rows={rows(s.by_disease, s.matching_filters)} />
        </div>
      </Section>

      <Section title="Governance" description="No guideline version, term, regional form or illustration is clinically
        approved unless the live review queue says so.">
        <DataTable caption="Governance status" head={["Area", "Status"]} rows={[
          ["Guideline versions", `${x.guidelines.versions} versions in ${x.guidelines.families} families · active (approved): ${x.guidelines.active} · ${Object.entries(x.guidelines.by_state).map(([k, v]) => `${human(k)} ${v}`).join(", ")}`],
          ["Conflicts", `${x.conflicts.unresolved} unresolved of ${x.conflicts.total} · routed to clinical review, never resolved automatically`],
          ["Retraction monitor", x.retractions.last_run ? `last run ${x.retractions.last_run} · ${x.retractions.targets} targets · ${x.retractions.findings} findings for review · services with at least one failed request: ${x.retractions.services_failed.join(", ") || "none"}` : "never run"],
          ["Retraction scheduler", x.retractions.scheduler.configured ? "configured" : "not configured (operator-run only)"],
          ["Quarantined (retraction/integrity)", String(x.retractions.quarantined_active)],
          ["Integrity manifest", `${x.integrity.manifest_files} files · created ${x.integrity.manifest_created ?? "not recorded"}`],
          ["Duplicates", `${x.duplicates.exact} exact · ${x.duplicates.identifier} identifier · ${x.duplicates.near} near (review only, nothing deleted) of ${x.duplicates.documents} documents`],
          ["Terminology", `${x.terminology.terms} terms · ${x.terminology.reviewed} reviewed · ${x.terminology.active} active · MeSH ${Object.entries(x.terminology.mesh).map(([k, v]) => `${human(k)} ${v}`).join(", ")}`],
          ["Regional forms", `${x.terminology.regional_forms} (${Object.entries(x.terminology.regional_by_language).map(([k, v]) => `${k} ${v}`).join(", ")}) · active ${x.terminology.regional_active}`],
          ["Illustrations", `${x.illustrations.illustrations_with_exact_concept} of ${x.illustrations.illustrations} with an exact concept · conditions with an exact illustration: ${pct(x.illustrations.conditions_with_exact_illustration, x.illustrations.conditions)} · Servier assets ${x.illustrations.servier_assets}`],
          ["Illustration production status", Object.entries(x.illustrations.production_status).map(([k, v]) => `${human(k)} ${v}`).join(", ")],
        ]} />
        <DataTable caption="Conflicts" head={["Conflict", "Concept", "State", "Source pairs", "Explanations"]}
          rows={x.conflicts.items.map((c) => [c.conflict_id, human(c.concept), human(c.state), String(c.source_pairs),
            Object.entries(c.explanations).map(([k, v]) => `${human(k)} ${v}`).join(", ")])} />
        <DataTable caption="Applicability stated by sources" head={["Population field", "Sources stating it"]}
          rows={rows(x.applicability.stated, x.applicability.sources)} />
      </Section>

      <Section title="Clinical review" description={x.review_queue?.note ?? "Review queue unavailable."}>
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption="Review package tasks" head={["Task type", "Tasks"]} rows={rows(x.review_tasks)} />
          <DataTable caption="Live review queue" head={["State", "Items"]} rows={x.review_queue ? [
            ...rows(x.review_queue.by_state, x.review_queue.items),
            ["Verified reviewers", String(x.review_queue.verified_reviewers)]] : []} />
        </div>
      </Section>

      <Section title="Questions and gaps" description={x.unanswered.live?.note ?? "Aggregate counts only."}>
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption="Question bank by category" head={["Category", "Items", "Target"]}
            rows={Object.entries(x.question_bank.by_category).map(([k, v]) => [human(k), String(v), String(x.question_bank.targets[k] ?? "–")])} />
          <DataTable caption="Question bank by split" head={["Split", "Items"]} rows={rows(x.question_bank.by_split, x.question_bank.total)} />
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption="Unanswered questions, live users" head={["Live users: cause", "Count"]}
            rows={orNone(Object.entries(x.unanswered.live?.real ?? {}).map(([k, v]) => [human(k), conf(v)]),
              `None since ${x.unanswered.live?.since ?? "process start"}`)} />
          <DataTable caption="Unanswered questions, synthetic evaluation" head={["Synthetic evaluation: cause", "Count"]}
            rows={orNone(Object.entries(x.unanswered.synthetic_evaluation ?? {}).map(([k, v]) => [human(k), conf(v)]),
              "No evaluation recorded")} />
        </div>
        <DataTable caption="Knowledge gap backlog (synthetic evaluation)" head={["Question category", "Cause", "Count", "Priority", "Status"]}
          rows={x.unanswered.gap_backlog.map((b) => [human(b.question_category), human(b.cause), String(b.count), String(b.priority), human(b.status)])} />
      </Section>

      <Section title="Evaluation" description={x.evaluation?.relevance_note ?? "No Phase 18B evaluation file recorded."}>
        {x.evaluation && <DataTable caption="Frozen Phase 18 set, 18A vs 18B" head={["Metric", "Phase 18A", "Phase 18B"]} rows={[
          ...Object.keys(x.evaluation.phase18b.retrieval).map((m) => [m, fmt(x.evaluation!.phase18a.retrieval[m]), fmt(x.evaluation!.phase18b.retrieval[m])]),
          ...Object.keys(x.evaluation.phase18b.end_to_end).map((m) => [human(m), fmt(x.evaluation!.phase18a.end_to_end[m]), fmt(x.evaluation!.phase18b.end_to_end[m])]),
          ...(x.evaluation.phase18b_title_rule_reapplied ? [["Hit@4, frozen title rule also matched on 18B documents (secondary)",
            "–", fmt(x.evaluation.phase18b_title_rule_reapplied["Hit@4"])]] : []),
        ]} />}
        {x.evaluation && <DataTable caption="Locked hold-out" head={["Measure", "Run 1 (before corrections)", "Run 2 (reported)"]}
          rows={Object.entries(x.evaluation.locked_holdout).map(([k, v]) => [human(k), fmt(x.evaluation!.locked_holdout_run1?.[k]), fmt(v)])} />}
      </Section>

      <Section title="Limitations and sources">
        <ul className="list-disc pl-5 text-sm">{x.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        <DataTable caption="Source files" head={["Data", "File", "File timestamp"]} rows={Object.entries(x.provenance).map(([k, p]) =>
          [human(k), <span className="font-mono text-xs">{p.file}</span>, p.present ? (p.modified ?? "not recorded") : "missing"])} />
      </Section>
    </div>
  )
}
