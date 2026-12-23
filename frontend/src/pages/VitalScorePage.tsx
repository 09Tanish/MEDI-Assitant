// Vital Score (Phase 12 redesign of the PR 5 page). Displays the server's result as is: overall and domain values on the
// configured scale, coverage, inputs used and excluded, history and limitations. A score is never coloured good or
// bad, and the page has no formula of its own: without an approved configuration it explains why nothing is shown.
import { useQuery } from "@tanstack/react-query"
import { Gauge } from "lucide-react"
import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts"
import { AppShell } from "@/components/shell/AppShell"
import { Bullets, DemoBanner, References, ReviewLine, SubLabel, Unavailable, type Reference } from "@/components/assessment"
import { InputReadiness } from "@/components/health/InputReadiness"
import { ConsentGate, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { AccessibleChartTable } from "@/components/health/AccessibleChartTable"
import { fmtDate } from "@/components/health/status"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"

interface Scale { min: string; max: string }
interface Domain { domain_id: string; label: string; score: string | null; parameters_used: number
  parameters_configured: number; coverage: string; weight_share_in_overall?: string | null }
interface Param { parameter_id: string; label: string; domain: string; used: boolean; value_used?: string | null
  unit?: string | null; parameter_score?: string | null; contribution_to_overall?: string | null
  excluded_reason?: string | null; excluded_explanation?: string | null; input?: { sample_date?: string | null } | null }
interface Score {
  status: string; message?: string; note?: string; overall_score: string | null; scale?: Scale
  demonstration?: boolean; demonstration_label?: string | null; calculated_at?: string; as_of?: string
  coverage?: { parameters_used: number; parameters_configured: number; domains_scored: number
    domains_configured: number; value: string }
  confidence?: { label: string | null; coverage: string }
  formula?: { formula_id: string; version: number; engine_version: string }
  clinical_validation?: { status: string; approved_by?: string | null; approval_date?: string | null }
  domains: Domain[]; parameters?: Param[]; missing_data_note?: string; explanation?: string[]; limitations?: string[]
  references?: Reference[]; population?: string
}
interface Snapshot { as_of: string; calculated_at: string; overall_score: string | null; demonstration?: boolean
  formula: { formula_id: string; version: number }; change_from_previous: { comparable: boolean; delta?: string
    reason?: string } | null }
interface History { snapshots: Snapshot[]; change_note: string }

const REASONS: Record<string, string> = {
  missing: "no confirmed result", outside_recency_window: "result too old for this formula",
  missing_sample_date: "no sample date", future_sample_date: "sample date after calculation date",
  censored_value: "reported as a limit (e.g. <)", unit_incompatible: "unit not usable by this formula",
  value_outside_normalization_range: "value outside the formula's defined range", not_numeric: "not a number",
}
const pct = (x?: string | null) => (x == null ? "–" : `${Math.round(parseFloat(x) * 100)}%`)

/** A neutral bar on the configured scale. One colour regardless of value: the position is not a judgement. */
function ScaleBar({ value, scale, label }: { value: string; scale: Scale; label: string }) {
  const min = parseFloat(scale.min), max = parseFloat(scale.max)
  const frac = Math.max(0, Math.min(1, (parseFloat(value) - min) / (max - min)))
  return (
    <div role="img" aria-label={`${label}: ${value} on a scale of ${scale.min} to ${scale.max}`} className="flex items-center gap-2">
      <span className="text-xs text-muted-foreground tabular-nums">{scale.min}</span>
      <div className="relative h-2.5 flex-1 rounded-full bg-muted">
        <div className="absolute inset-y-0 left-0 rounded-full bg-chart-1" style={{ width: `${(frac * 100).toFixed(1)}%` }} />
      </div>
      <span className="text-xs text-muted-foreground tabular-nums">{scale.max}</span>
    </div>
  )
}

function HistoryPanel() {
  const h = useQuery({ queryKey: ["vs-history"], queryFn: () => api<History>("GET", "/vital-score/history") })
  if (h.isLoading) return <Skeleton className="h-48" />
  if (h.isError) return <ErrorState error={h.error} what="Score history" />
  const pts = h.data!.snapshots.filter((s) => s.overall_score !== null)
  const data = pts.map((s) => ({ t: Date.parse(s.as_of), y: parseFloat(s.overall_score!), f: `${s.formula.formula_id} v${s.formula.version}` }))
  return (
    <AccessibleChartTable caption="Stored Vital Scores" summary={`${pts.length} stored score${pts.length === 1 ? "" : "s"}, oldest first. Dots only: scores from different formula versions are not comparable.`}
      note={h.data!.change_note} columns={["Calculated", "Score", "Change", "Formula"]}
      rows={h.data!.snapshots.slice().reverse().map((s) => [fmtDate(s.calculated_at), s.overall_score ?? "no score",
        !s.change_from_previous ? "–" : s.change_from_previous.comparable ? s.change_from_previous.delta
          : `not comparable (${(s.change_from_previous.reason ?? "").replace(/_/g, " ")})`,
        `${s.formula.formula_id} v${s.formula.version}${s.demonstration ? " (demo)" : ""}`])}>
      {pts.length ? (
        <div className="h-48"><ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
            <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
            <XAxis type="number" dataKey="t" domain={["dataMin - 86400000", "dataMax + 86400000"]} scale="time"
              tickFormatter={(t) => fmtDate(new Date(t).toISOString().slice(0, 10))} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
            <YAxis type="number" dataKey="y" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
            <Tooltip formatter={(v) => String(v)} labelFormatter={() => ""} contentStyle={{ background: "var(--popover)",
              border: "1px solid var(--border)", borderRadius: 8, color: "var(--popover-foreground)" }} />
            <Scatter data={data} fill="var(--chart-1)" isAnimationActive={false} />
          </ScatterChart>
        </ResponsiveContainer></div>
      ) : <p className="text-sm text-muted-foreground">No stored scores yet.</p>}
    </AccessibleChartTable>
  )
}

function ScoreView() {
  const q = useQuery({ queryKey: ["vital-score"], queryFn: () => api<Score>("GET", "/vital-score") })
  if (q.isLoading) return <Skeleton className="h-72" />
  if (q.isError) return <ErrorState error={q.error} what="The Vital Score" />
  const d = q.data!
  if (d.status === "scoring_configuration_unavailable")
    return <Unavailable title="Vital Score unavailable" message={d.message} note={d.note} />
  const used = (d.parameters ?? []).filter((p) => p.used)
  const missing = (d.parameters ?? []).filter((p) => !p.used)
  const v = d.clinical_validation
  return (
    <div className="flex flex-col gap-6">
      <DemoBanner label={d.demonstration ? d.demonstration_label : null} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Panel className="flex flex-col gap-3 lg:col-span-1">
          <h2 className="text-sm font-semibold text-muted-foreground">Overall</h2>
          {d.overall_score === null ? (
            <Unavailable title="No overall score" message={d.status === "not_applicable"
              ? "This formula does not apply to your profile."
              : "Not enough usable confirmed results for this formula. This is a data gap, not a health assessment."} />
          ) : <>
            <p className="flex items-baseline gap-2"><span className="text-5xl font-bold tabular-nums">{d.overall_score}</span>
              <span className="text-sm text-muted-foreground">on a {d.scale!.min}–{d.scale!.max} scale</span></p>
            <ScaleBar value={d.overall_score} scale={d.scale!} label="Overall score" />
          </>}
          {d.coverage && (
            <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
              <dt className="text-muted-foreground">Calculated</dt><dd>{fmtDate(d.calculated_at)} (results up to {fmtDate(d.as_of)})</dd>
              <dt className="text-muted-foreground">Inputs</dt><dd>{d.coverage.parameters_used} of {d.coverage.parameters_configured} parameters · {d.coverage.domains_scored} of {d.coverage.domains_configured} domains</dd>
              <dt className="text-muted-foreground">Coverage</dt><dd>{pct(d.coverage.value)} weighted{d.confidence?.label ? ` · ${d.confidence.label}` : ""}</dd>
              {d.formula && <><dt className="text-muted-foreground">Formula</dt><dd className="break-all">{d.formula.formula_id} v{d.formula.version}</dd></>}
            </dl>
          )}
          <p className="text-xs text-muted-foreground">{v?.status === "synthetic_demonstration"
            ? "Clinical validation: none. This is a synthetic demonstration formula."
            : v?.status === "clinician_approved_configuration"
              ? `Scoring configuration approved by ${v.approved_by} on ${fmtDate(v.approval_date)}. Approval is not a diagnosis or a health assessment.`
              : "No clinically approved scoring methodology is configured."}</p>
        </Panel>
        <Panel className="lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold text-muted-foreground">Domains</h2>
          <ul className="flex flex-col gap-4">
            {d.domains.map((x) => (
              <li key={x.domain_id} className="flex flex-col gap-1.5">
                <div className="flex justify-between gap-2 text-sm"><span className="font-medium">{x.label}</span>
                  <span className="tabular-nums">{x.score ?? "not scored"}</span></div>
                {x.score !== null && d.scale && <ScaleBar value={x.score} scale={d.scale} label={x.label} />}
                <span className="text-xs text-muted-foreground">{x.parameters_used} of {x.parameters_configured} parameters ·
                  coverage {pct(x.coverage)}</span>
              </li>))}
          </ul>
        </Panel>
      </div>
      <Section title="Results used" description="The confirmed laboratory values the formula read.">
        <Panel className="p-0 sm:p-0"><div className="overflow-x-auto rounded-2xl" tabIndex={0} role="region" aria-label="Results used in the score">
          {!used.length ? <p className="p-4 text-sm text-muted-foreground">None.</p> : (
            <table className="w-full min-w-[34rem] text-sm"><caption className="sr-only">Results used in the score</caption>
              <thead><tr className="border-b text-left text-xs text-muted-foreground">{["Test", "Value used", "Sample date",
                "Parameter score", "Points in overall"].map((h) => <th key={h} className="px-4 py-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>{used.map((p) => <tr key={p.parameter_id} className="border-b last:border-0">
                <td className="px-4 py-2">{p.label}</td><td className="px-4 py-2 tabular-nums">{p.value_used} {p.unit}</td>
                <td className="px-4 py-2">{fmtDate(p.input?.sample_date)}</td><td className="px-4 py-2 tabular-nums">{p.parameter_score}</td>
                <td className="px-4 py-2 tabular-nums">{p.contribution_to_overall ?? "–"}</td></tr>)}</tbody></table>)}
        </div></Panel>
        {missing.length > 0 && <Panel>
          <SubLabel>Not used</SubLabel>
          <Bullets items={missing.map((p) => `${p.label} (${p.domain}): ${REASONS[p.excluded_reason ?? ""] ?? p.excluded_reason}`)} />
          {d.missing_data_note && <p className="mt-2 text-xs text-muted-foreground">{d.missing_data_note}</p>}
        </Panel>}
      </Section>
      <Section title="History"><Panel><HistoryPanel /></Panel></Section>
      <Section title="How this was calculated">
        <Panel>
          <Bullets items={d.explanation} />
          <SubLabel>Limitations</SubLabel><Bullets muted items={d.limitations} />
          <SubLabel>Sources</SubLabel><References refs={d.references} />
          <ReviewLine demo={v?.status === "synthetic_demonstration"} by={v?.approved_by} date={v?.approval_date} />
        </Panel>
      </Section>
      <DemoBanner label={d.demonstration ? d.demonstration_label : null} />
    </div>
  )
}

export function VitalScorePage({ user }: { user: User }) {
  return (
    <AppShell current="vital-score" title="Vital Score" user={user}>
      <Page>
        <PageHeader eyebrow="Prevention" title="Vital Score" description="A score appears only when a clinician has approved
          a scoring configuration. It summarises confirmed laboratory results on a fixed scale; it is not a diagnosis and
          a higher or lower number is not labelled better or worse." />
        <ConsentGate need={["health_data_storage", "lab_report_processing"]} what="the Vital Score"><ScoreView />
          <InputReadiness op="vital_score" tool="the Vital Score" /></ConsentGate>
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground"><Gauge className="size-3.5" aria-hidden="true" />
          Prefer the previous layout? <a className="underline" href="/classic/vital-score">Classic Vital Score page</a></p>
      </Page>
    </AppShell>
  )
}
