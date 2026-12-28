// Phase 18B evidence-intelligence dashboard (§6). Every figure comes from GET /admin/knowledge/evidence-intelligence,
// which reads committed registries and the live review queue; nothing is hardcoded here. Each table states its
// denominator, and the source files are listed with their timestamps. Filters are applied by the server.
import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { ErrorState, Section } from "@/components/page"
import { DataTable, human } from "@/components/evidence"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import { useTexts } from "@/i18n/page"
import { intel } from "@/i18n/pages/intel"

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

const FILTERS = [["disease", "disease"], ["source_type", "sourceType"], ["geography", "geography"],
  ["review_status", "reviewStatus"]] as const
const orNone = (r: React.ReactNode[][], msg: string) => (r.length ? r : [[msg, "–"]])

export function EvidenceIntelligence() {
  const { t } = useTexts(intel)
  const pct = (n: number, d: number) => (d ? t("pctOf", { n, d, percent: ((100 * n) / d).toFixed(1) }) : t("ofZero", { n }))
  const fmt = (v: unknown) => (v == null ? t("notMeasured") : typeof v === "number" ? (Number.isInteger(v) ? String(v)
    : v > 1 ? v.toFixed(1) : v.toFixed(3)) : String(v))
  const rows = (c: Counts, total?: number) => Object.entries(c).sort((a, b) => b[1] - a[1])
    .map(([k, v]) => [human(k), total == null ? String(v) : pct(v, total)])
  const conf = (c: Counts) => t("confirmed", { confirmed: c.confirmed ?? 0, candidate: c.candidate ?? 0 })
  const [f, setF] = useState<Record<string, string>>({})
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString()
  const q = useQuery({ queryKey: ["r", "intel", qs], queryFn: () =>
    api<EvidenceIntel>("GET", `/admin/knowledge/evidence-intelligence${qs ? `?${qs}` : ""}`) })
  if (q.isError) return <ErrorState error={q.error} what={t("what")} />
  const x = q.data
  if (!x) return <Skeleton className="h-96" />
  const s = x.sources, sel = "min-h-11 rounded-md border border-input bg-transparent px-3 text-sm"
  return (
    <div className="flex flex-col gap-6">
      <form className="flex flex-wrap items-end gap-3" aria-label={t("filtersLabel")} onSubmit={(e) => e.preventDefault()}>
        {FILTERS.map(([k, label]) => (
          <label key={k} className="flex flex-col gap-1 text-xs font-medium">{t(label)}
            <select className={sel} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
              <option value="">{t("all")}</option>
              {x.filter_options[k].map((o) => <option key={o} value={o}>{human(o)}</option>)}
            </select></label>))}
        <p className="text-xs text-muted-foreground">{t("generated", { when: x.generated_at })}</p>
      </form>

      <Section title={t("sources")} description={t("matchText", { share: pct(s.matching_filters, s.denominator) })}>
        <DataTable caption={t("summary")} head={[t("measure"), t("value")]} rows={[
          [t("eligible"), pct(s.eligible_for_retrieval, s.denominator)],
          [t("india"), pct(s.india_or_south_asia, s.matching_filters)],
          [t("currency"), String(s.currency_review_flags)],
          ...Object.entries(s.excluded_reasons).map(([k, v]) => [t("excluded", { reason: human(k) }), String(v)]),
        ]} />
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption={t("byType")} head={[t("evidenceType"), t("sources")]}
            rows={rows(s.by_source_type, s.matching_filters)} />
          <DataTable caption={t("byDisease")} head={[t("disease"), t("sources")]}
            rows={rows(s.by_disease, s.matching_filters)} />
        </div>
      </Section>

      <Section title={t("governance")} description={t("governanceText")}>
        <DataTable caption={t("governanceCaption")} head={[t("area"), t("status")]} rows={[
          [t("guidelineVersions"), t("guidelineLine", { versions: x.guidelines.versions, families: x.guidelines.families, active: x.guidelines.active,
            states: Object.entries(x.guidelines.by_state).map(([k, v]) => `${human(k)} ${v}`).join(", ") })],
          [t("conflicts"), t("conflictsLine", { unresolved: x.conflicts.unresolved, total: x.conflicts.total })],
          [t("retraction"), x.retractions.last_run ? t("retractionLine", { when: x.retractions.last_run, targets: String(x.retractions.targets),
            findings: x.retractions.findings, services: x.retractions.services_failed.join(", ") || t("none") }) : t("neverRun")],
          [t("scheduler"), x.retractions.scheduler.configured ? t("configured") : t("notConfigured")],
          [t("quarantined"), String(x.retractions.quarantined_active)],
          [t("manifest"), t("manifestLine", { files: x.integrity.manifest_files, created: x.integrity.manifest_created ?? t("notRecorded") })],
          [t("duplicates"), t("duplicatesLine", { exact: x.duplicates.exact, identifier: x.duplicates.identifier, near: x.duplicates.near, documents: x.duplicates.documents })],
          [t("terminology"), t("terminologyLine", { terms: x.terminology.terms, reviewed: x.terminology.reviewed, active: x.terminology.active,
            mesh: Object.entries(x.terminology.mesh).map(([k, v]) => `${human(k)} ${v}`).join(", ") })],
          [t("regional"), t("regionalLine", { forms: x.terminology.regional_forms, active: x.terminology.regional_active,
            languages: Object.entries(x.terminology.regional_by_language).map(([k, v]) => `${k} ${v}`).join(", ") })],
          [t("illustrations"), t("illustrationsLine", { exact: x.illustrations.illustrations_with_exact_concept, total: x.illustrations.illustrations,
            share: pct(x.illustrations.conditions_with_exact_illustration, x.illustrations.conditions), servier: x.illustrations.servier_assets })],
          [t("production"), Object.entries(x.illustrations.production_status).map(([k, v]) => `${human(k)} ${v}`).join(", ")],
        ]} />
        <DataTable caption={t("conflicts")} head={[t("conflict"), t("concept"), t("state"), t("sourcePairs"), t("explanations")]}
          rows={x.conflicts.items.map((c) => [c.conflict_id, human(c.concept), human(c.state), String(c.source_pairs),
            Object.entries(c.explanations).map(([k, v]) => `${human(k)} ${v}`).join(", ")])} />
        <DataTable caption={t("applicability")} head={[t("field"), t("stating")]}
          rows={rows(x.applicability.stated, x.applicability.sources)} />
      </Section>

      <Section title={t("clinicalReview")} description={x.review_queue?.note ?? t("queueUnavailable")}>
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption={t("tasksCaption")} head={[t("taskType"), t("tasks")]} rows={rows(x.review_tasks)} />
          <DataTable caption={t("queueCaption")} head={[t("state"), t("items")]} rows={x.review_queue ? [
            ...rows(x.review_queue.by_state, x.review_queue.items),
            [t("verifiedReviewers"), String(x.review_queue.verified_reviewers)]] : []} />
        </div>
      </Section>

      <Section title={t("gaps")} description={x.unanswered.live?.note ?? t("aggregateOnly")}>
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption={t("bankByCategory")} head={[t("category"), t("items"), t("target")]}
            rows={Object.entries(x.question_bank.by_category).map(([k, v]) => [human(k), String(v), String(x.question_bank.targets[k] ?? "–")])} />
          <DataTable caption={t("bankBySplit")} head={[t("split"), t("items")]} rows={rows(x.question_bank.by_split, x.question_bank.total)} />
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption={t("liveCaption")} head={[t("liveCause"), t("count")]}
            rows={orNone(Object.entries(x.unanswered.live?.real ?? {}).map(([k, v]) => [human(k), conf(v)]),
              t("noneSince", { since: x.unanswered.live?.since ?? t("processStart") }))} />
          <DataTable caption={t("syntheticCaption")} head={[t("syntheticCause"), t("count")]}
            rows={orNone(Object.entries(x.unanswered.synthetic_evaluation ?? {}).map(([k, v]) => [human(k), conf(v)]),
              t("noEvaluation"))} />
        </div>
        <DataTable caption={t("backlog")} head={[t("questionCategory"), t("cause"), t("count"), t("priority"), t("status")]}
          rows={x.unanswered.gap_backlog.map((b) => [human(b.question_category), human(b.cause), String(b.count), String(b.priority), human(b.status)])} />
      </Section>

      <Section title={t("evaluation")} description={x.evaluation?.relevance_note ?? t("noFile")}>
        {x.evaluation && <DataTable caption={t("frozenCaption")} head={[t("metric"), t("phaseA"), t("phaseB")]} rows={[
          ...Object.keys(x.evaluation.phase18b.retrieval).map((m) => [m, fmt(x.evaluation!.phase18a.retrieval[m]), fmt(x.evaluation!.phase18b.retrieval[m])]),
          ...Object.keys(x.evaluation.phase18b.end_to_end).map((m) => [human(m), fmt(x.evaluation!.phase18a.end_to_end[m]), fmt(x.evaluation!.phase18b.end_to_end[m])]),
          ...(x.evaluation.phase18b_title_rule_reapplied ? [[t("titleRule"),
            "–", fmt(x.evaluation.phase18b_title_rule_reapplied["Hit@4"])]] : []),
        ]} />}
        {x.evaluation && <DataTable caption={t("holdout")} head={[t("measure"), t("run1"), t("run2")]}
          rows={Object.entries(x.evaluation.locked_holdout).map(([k, v]) => [human(k), fmt(x.evaluation!.locked_holdout_run1?.[k]), fmt(v)])} />}
      </Section>

      <Section title={t("limitations")}>
        <ul className="list-disc pl-5 text-sm">{x.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        <DataTable caption={t("sourceFiles")} head={[t("data"), t("file"), t("fileTime")]} rows={Object.entries(x.provenance).map(([k, p]) =>
          [human(k), <span className="font-mono text-xs">{p.file}</span>, p.present ? (p.modified ?? t("notRecorded")) : t("missing")])} />
      </Section>
    </div>
  )
}
