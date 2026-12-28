// Phase 20 patient data-quality dashboard (DQ-16). Every number comes from the signed-in user's own records via
// /api/v1/data-quality; nothing is computed or invented here. Data quality is NOT a health score: no colour or word
// on this page says a result is good or bad. Ids travel in request paths only; no value is put in a URL.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CopyCheck, FileWarning, GitCompareArrows, History, PencilLine, ShieldCheck } from "lucide-react"
import { EmptyState, ErrorState, Panel, Section } from "@/components/page"
import { ToneNote, fmtDate } from "@/components/health/status"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { api, ApiError } from "@/lib/api"

type Counts = Record<string, number>
interface Readiness { considered: number; eligible: number; excluded_by_reason: Counts }
interface LabSection {
  status: "ok" | "not_authorized"; missing?: string; total_observations: number; reports: number; confirmed: number
  unconfirmed: number; excluded_at_review: number; needing_correction: number; validation: Counts
  validation_reasons: Counts; by_provenance: Counts; corrected_records: number; amended_after_confirmation: number
  duplicate_groups: number; duplicate_groups_needing_review: number; conflict_groups: number
  conflict_groups_needing_review: number; incompatible_histories: { test_id: string; plot_unit: string | null
    excluded: Counts; plotted: number }[]; readiness: Record<string, Readiness>; categories: Counts
}
interface VitalSection { status: "ok" | "not_authorized"; missing?: string; total?: number; confirmed?: number
  unconfirmed?: number; unconfirmed_device_readings?: number; by_provenance?: Counts }
export interface Summary { notice: string; laboratory: LabSection; vitals: VitalSection; unit_registry_version: string
  readiness_version: string }
interface GroupObs { observation_id: string; report_id: string; value: string; comparator: string | null
  unit: string | null; confirmed_at: string | null; used_in_calculations: boolean; exclusion_reason: string | null }
export interface Group { group_id: string; kind: string; test_id: string; sample_date: string; reasons: string[]
  review_status: string; allowed_decisions: string[]; observations: GroupObs[] }
export interface ObsRow { observation_id: string; report_id: string; test_id: string | null; test_name: string; value: string | null
  comparator: string | null; unit: string | null; sample_date: string | null; confirmation: string; version: number
  validation: { status: string; reasons: string[] }; provenance: { primary: string; verification: string } }

export const LABEL: Record<string, string> = {
  valid: "Complete and consistent", invalid_format: "Value not readable", incomplete: "Something is missing",
  unsupported: "Test or unit not supported", unconfirmed: "Not confirmed by you", conflicting: "Conflicts with another record",
  ambiguous: "Needs a check", lab_originated: "Copied from a laboratory report", ocr_extracted: "Read from a photo or scan",
  patient_corrected: "Corrected by you", patient_confirmed: "Confirmed by you", self_reported: "Entered by you",
  device_imported: "Imported from a device", clinician_recorded: "Recorded as clinician-entered", derived: "Calculated",
  duplicate_upload: "Same file uploaded more than once", duplicate_candidate: "Possible duplicate",
  conflict: "Different values for the same day", vital_score: "Vital Score", health_risk: "Risk Insights",
  preventive_programs: "Preventive Programs", trend_chart: "Trend charts", patient_analytics: "Report statistics",
  duplicate_record: "counted once (duplicate)", conflicting_records: "conflict not reviewed yet",
  excluded_by_user_review: "you chose another record", unverified_unit_conversion: "unit conversion not verified",
  unknown_test_identity: "test not identified", unit_conversion_not_verified: "unit conversion not verified",
  unit_not_comparable: "unit not comparable", unit_unknown: "unit not recognised",
  confirmed_duplicate: "These are the same result", distinct_measurements: "These are different measurements",
  conflict_kept_with_exclusion: "Keep one value, set the others aside", reopened: "Review again",
}
const label = (k: string) => LABEL[k] ?? k.replace(/_/g, " ")
const pct = (n: number, d: number) => (d ? `${Math.round((n / d) * 100)}%` : "–")

function Stat({ title, value, of, note, icon: Icon }: { title: string; value: number; of?: number; note?: string
  icon: typeof ShieldCheck }) {
  return (
    <Panel className="flex flex-col gap-1">
      <p className="flex items-center gap-2 text-sm text-muted-foreground"><Icon className="size-4" aria-hidden="true" />{title}</p>
      <p className="text-2xl font-semibold tabular-nums">{value}{of !== undefined &&
        <span className="text-sm font-normal text-muted-foreground"> of {of}</span>}</p>
      {note && <p className="text-xs text-muted-foreground">{note}</p>}
    </Panel>
  )
}

function CountTable({ caption, counts, total, keyHeader }: { caption: string; counts: Counts; total: number; keyHeader: string }) {
  const rows = Object.entries(counts)
  if (!rows.length) return <p className="text-sm text-muted-foreground">None recorded.</p>
  return (
    <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label={caption}>
      <table className="w-full min-w-max text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-muted/60 text-left text-xs text-muted-foreground"><tr>
          <th scope="col" className="px-3 py-2 font-semibold">{keyHeader}</th>
          <th scope="col" className="px-3 py-2 font-semibold">Records</th>
          <th scope="col" className="px-3 py-2 font-semibold">Share</th></tr></thead>
        <tbody>{rows.map(([k, n]) => (
          <tr key={k} className="border-t"><th scope="row" className="px-3 py-2 text-left font-medium">{label(k)}</th>
            <td className="px-3 py-2 tabular-nums">{n}</td><td className="px-3 py-2 tabular-nums">{pct(n, total)}</td></tr>))}
        </tbody>
      </table>
    </div>
  )
}

export function ReviewGroup({ g }: { g: Group }) {
  const qc = useQueryClient()
  const [decision, setDecision] = React.useState<string | null>(null)   // never preselected
  const [kept, setKept] = React.useState(g.observations[0]?.observation_id ?? "")
  const [reason, setReason] = React.useState("")
  const needsKept = decision === "confirmed_duplicate" || decision === "conflict_kept_with_exclusion"
  const m = useMutation({
    mutationFn: (d: string) => api("POST", `/data-quality/review/${g.group_id}/decision`,
      { decision: d, kept_observation_id: needsKept && d !== "reopened" ? kept : undefined, reason: reason || undefined }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["dq"] }),
  })
  const id = g.group_id.slice(0, 12)
  return (
    <Panel className="flex flex-col gap-3">
      <div>
        <h3 className="font-semibold">{label(g.kind)}: {g.test_id.replace(/_/g, " ")}, {fmtDate(g.sample_date)}</h3>
        <p className="text-sm text-muted-foreground">{g.review_status === "resolved" ? "Reviewed." : "Needs your review."}{" "}
          Nothing has been deleted. {g.kind === "conflict" ? "Until you review it, none of these values is used in calculations or charts."
            : "Until you review it, the result is counted once."}</p>
      </div>
      <ul className="grid gap-1 text-sm">{g.observations.map((o) => (
        <li key={o.observation_id} className="flex flex-wrap gap-x-3">
          <span className="font-medium tabular-nums">{o.comparator ?? ""}{o.value} {o.unit ?? ""}</span>
          <span className="text-muted-foreground">confirmed {fmtDate(o.confirmed_at)}</span>
          <span>{o.used_in_calculations ? "Used in calculations" : `Not used: ${label(o.exclusion_reason ?? "")}`}</span>
        </li>))}</ul>
      {g.review_status === "resolved" ? (
        <Button variant="outline" className="min-h-11 self-start" disabled={m.isPending} onClick={() => m.mutate("reopened")}>Review again</Button>
      ) : (
        <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); if (decision) m.mutate(decision) }}>
          <fieldset className="grid gap-1"><legend className="text-sm font-medium">What are these?</legend>
            {g.allowed_decisions.map((d) => (
              <label key={d} className="flex min-h-11 items-center gap-2 text-sm">
                <input type="radio" name={`d-${id}`} value={d} checked={decision === d} onChange={() => setDecision(d)} />{label(d)}
              </label>))}
          </fieldset>
          {needsKept && <div className="grid gap-1"><Label htmlFor={`k-${id}`}>Value to keep</Label>
            <select id={`k-${id}`} className="min-h-11 rounded-md border border-input bg-transparent px-3 text-sm" value={kept}
              onChange={(e) => setKept(e.target.value)}>{g.observations.map((o) =>
                <option key={o.observation_id} value={o.observation_id}>{o.comparator ?? ""}{o.value} {o.unit ?? ""}</option>)}</select></div>}
          <div className="grid gap-1"><Label htmlFor={`r-${id}`}>Reason (optional)</Label>
            <Textarea id={`r-${id}`} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} /></div>
          <Button type="submit" className="min-h-11 self-start" disabled={m.isPending || !decision}>Save review</Button>
          {m.isError && <p role="alert" className="text-sm text-status-critical">{(m.error as Error).message}</p>}
        </form>
      )}
    </Panel>
  )
}

function AmendForm({ o, onDone }: { o: ObsRow; onDone: () => void }) {
  const qc = useQueryClient()
  const [value, setValue] = React.useState(`${o.comparator ?? ""}${o.value ?? ""}`)
  const [unit, setUnit] = React.useState(o.unit ?? "")
  const [date, setDate] = React.useState(o.sample_date ?? "")
  const [reason, setReason] = React.useState("")
  const m = useMutation({
    mutationFn: () => {
      const body: Record<string, unknown> = { reason, expected_version: o.version }
      if (value !== `${o.comparator ?? ""}${o.value ?? ""}`) body.value = value
      if (unit !== (o.unit ?? "")) body.unit = unit
      if (date !== (o.sample_date ?? "")) body.sample_date = date
      return api("POST", `/data-quality/observations/${o.observation_id}/amendments`, body)
    },
    onSuccess: () => { qc.invalidateQueries(); onDone() },
  })
  const id = o.observation_id.slice(0, 12)
  const conflict = m.error instanceof ApiError && m.error.status === 409
  return (
    <form id={`dq-form-${o.observation_id}`} aria-label={`Correct ${o.test_name ?? "result"}`}
      className="grid gap-3 rounded-xl border p-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); m.mutate() }}>
      <div className="grid gap-1"><Label htmlFor={`v-${id}`}>Value</Label><Input id={`v-${id}`} value={value} onChange={(e) => setValue(e.target.value)} /></div>
      <div className="grid gap-1"><Label htmlFor={`u-${id}`}>Unit</Label><Input id={`u-${id}`} value={unit} onChange={(e) => setUnit(e.target.value)} /></div>
      <div className="grid gap-1"><Label htmlFor={`s-${id}`}>Sample date</Label><Input id={`s-${id}`} type="date" value={date} onChange={(e) => setDate(e.target.value)} /></div>
      <div className="grid gap-1 sm:col-span-3"><Label htmlFor={`why-${id}`}>Why are you correcting it? (required)</Label>
        <Textarea id={`why-${id}`} required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} /></div>
      <p className="text-xs text-muted-foreground sm:col-span-3">The original value from your report is kept, and every earlier version stays in the history.
        Scores, risk insights and programs that used this result are recalculated.</p>
      <div className="flex gap-2 sm:col-span-3">
        <Button type="submit" className="min-h-11" disabled={m.isPending || !reason.trim()}>Save correction</Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onDone}>Cancel</Button>
      </div>
      {m.isError && <p role="alert" className="text-sm text-status-critical sm:col-span-3">{conflict
        ? "This result was changed somewhere else. Reload the page and try again." : (m.error as Error).message}</p>}
    </form>
  )
}

function HistoryView({ id }: { id: string }) {
  const q = useQuery({ queryKey: ["dq", "history", id], queryFn: () => api<{ original: { value: string | null; unit: string | null }
    amendments: { version: number; fields: string[]; reason: string; at: string; changes: Record<string, { from: string | null; to: string | null }> }[]
    pre_confirmation_corrections: { sequence: number; changes: Record<string, { from: unknown; to: unknown }>; created_at: string }[] }>(
    "GET", `/data-quality/observations/${id}/history`) })
  if (q.isLoading) return <Skeleton className="h-16" />
  if (q.isError) return <ErrorState error={q.error} what="The correction history" />
  const d = q.data!
  return (
    <ol className="grid gap-1 rounded-xl border p-3 text-sm" aria-label="Correction history">
      <li>Original on the report: <span className="tabular-nums">{d.original.value ?? "not recorded"} {d.original.unit ?? ""}</span></li>
      {d.pre_confirmation_corrections.map((c) => <li key={`p${c.sequence}`}>Corrected before confirming ({fmtDate(c.created_at)}):{" "}
        {Object.keys(c.changes).join(", ")}</li>)}
      {d.amendments.map((a) => <li key={`a${a.version}`}>Version {a.version} ({fmtDate(a.at)}): {Object.entries(a.changes).map(([f, ch]) =>
        `${f} ${ch.from ?? "–"} → ${ch.to ?? "–"}`).join("; ")}. Reason: {a.reason}</li>)}
    </ol>
  )
}

function ObservationList() {
  const q = useQuery({ queryKey: ["dq", "observations"], queryFn: () => api<{ observations: ObsRow[] }>("GET", "/data-quality/observations") })
  const [open, setOpen] = React.useState<{ id: string; mode: "edit" | "history" } | null>(null)
  // Phase 20B (W20, WCAG 2.4.3): closing the correction form (Cancel or Save) unmounts it; focus returns to the button
  // that opened it instead of falling back to the page body.
  const closeEdit = (id: string) => {
    setOpen(null)
    requestAnimationFrame(() => document.getElementById(`dq-correct-${id}`)?.focus())
  }
  if (q.isLoading) return <Skeleton className="h-40" />
  if (q.isError) return <ErrorState error={q.error} what="Your records" />
  const rows = q.data!.observations.filter((o) => o.confirmation === "confirmed")
  if (!rows.length) return <p className="text-sm text-muted-foreground">No confirmed results yet.</p>
  return (
    <ul className="grid gap-2">{rows.map((o) => (
      <li key={o.observation_id} className="rounded-xl border p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="font-medium">{o.test_name} <span className="tabular-nums">{o.comparator ?? ""}{o.value ?? "not recorded"} {o.unit ?? ""}</span></p>
            <p className="text-xs text-muted-foreground">{fmtDate(o.sample_date)} · {label(o.provenance.primary)} · {label(o.validation.status)}
              {o.validation.reasons.length ? ` (${o.validation.reasons.map(label).join(", ")})` : ""}{o.version ? ` · version ${o.version}` : ""}</p>
          </div>
          <div className="flex gap-2">
            <Button id={`dq-correct-${o.observation_id}`} variant="outline" className="min-h-11"
              aria-expanded={open?.id === o.observation_id && open.mode === "edit"}
              aria-controls={open?.id === o.observation_id && open.mode === "edit" ? `dq-form-${o.observation_id}` : undefined}
              onClick={() => setOpen(open?.id === o.observation_id && open.mode === "edit" ? null : { id: o.observation_id, mode: "edit" })}>
              <PencilLine aria-hidden="true" />Correct{" "}<span className="sr-only">{o.test_name}</span></Button>
            <Button variant="ghost" className="min-h-11" aria-expanded={open?.id === o.observation_id && open.mode === "history"}
              onClick={() => setOpen(open?.id === o.observation_id && open.mode === "history" ? null : { id: o.observation_id, mode: "history" })}>
              <History aria-hidden="true" />History{" "}<span className="sr-only">of {o.test_name}</span></Button>
          </div>
        </div>
        {open?.id === o.observation_id && <div className="mt-3">{open.mode === "edit"
          ? <AmendForm o={o} onDone={() => closeEdit(o.observation_id)} /> : <HistoryView id={o.observation_id} />}</div>}
      </li>))}</ul>
  )
}

export function DataQualityDashboard() {
  const sq = useQuery({ queryKey: ["dq", "summary"], queryFn: () => api<Summary>("GET", "/data-quality/summary") })
  const gq = useQuery({ queryKey: ["dq", "review"], enabled: sq.data?.laboratory.status === "ok",
    queryFn: () => api<{ groups: Group[] }>("GET", "/data-quality/review") })
  if (sq.isLoading) return <Skeleton className="h-72" />
  if (sq.isError) return <ErrorState error={sq.error} what="Your data-quality summary" />
  const s = sq.data!
  const lab = s.laboratory
  return (
    <div className="flex flex-col gap-6">
      <ToneNote tone="info" title="This is not a health score">{s.notice}</ToneNote>
      {lab.status !== "ok" ? (
        <EmptyState icon={FileWarning} title="Laboratory records are not available">{lab.missing}</EmptyState>
      ) : lab.total_observations === 0 ? (
        <EmptyState icon={FileWarning} title="No laboratory results yet"
          action={<a className="text-sm font-medium text-primary underline" href="/labs">Upload a report</a>}>
          Data quality is shown once you have uploaded a report.</EmptyState>
      ) : (<>
        <section aria-label="Laboratory record counts" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat icon={ShieldCheck} title="Confirmed results" value={lab.confirmed} of={lab.total_observations}
            note={`${lab.unconfirmed} awaiting your review, ${lab.excluded_at_review} set aside at review`} />
          <Stat icon={PencilLine} title="Need a check" value={lab.needing_correction} of={lab.confirmed}
            note={`${lab.corrected_records} corrected by you, ${lab.amended_after_confirmation} after confirming`} />
          <Stat icon={CopyCheck} title="Possible duplicates" value={lab.duplicate_groups}
            note={`${lab.duplicate_groups_needing_review} need your review`} />
          <Stat icon={GitCompareArrows} title="Conflicting records" value={lab.conflict_groups}
            note={`${lab.conflict_groups_needing_review} need your review`} />
        </section>
        <Section id="dq-review" title="Review possible duplicates and conflicts"
          description="Same test, same sample date, from different uploads. Nothing is deleted or averaged.">
          {gq.isLoading ? <Skeleton className="h-32" /> : gq.isError ? <ErrorState error={gq.error} what="The review list" />
            : !gq.data!.groups.length ? <p className="text-sm text-muted-foreground">Nothing to review.</p>
              : <div className="grid gap-3">{gq.data!.groups.map((g) => <ReviewGroup key={g.group_id} g={g} />)}</div>}
        </Section>
        <Section id="dq-ready" title="Which results calculations can rely on"
          description="Results set aside here are kept and shown everywhere else; they are only not used by the feature named.">
          <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label="Readiness by feature">
            <table className="w-full min-w-max text-sm"><caption className="sr-only">Readiness by feature</caption>
              <thead className="bg-muted/60 text-left text-xs text-muted-foreground"><tr>{["Feature", "Results considered", "Usable",
                "Set aside (reason)"].map((h) => <th key={h} scope="col" className="px-3 py-2 font-semibold">{h}</th>)}</tr></thead>
              <tbody>{Object.entries(lab.readiness).map(([op, r]) => (
                <tr key={op} className="border-t"><th scope="row" className="px-3 py-2 text-left font-medium">{label(op)}</th>
                  <td className="px-3 py-2 tabular-nums">{r.considered}</td>
                  <td className="px-3 py-2 tabular-nums">{r.eligible} ({pct(r.eligible, r.considered)})</td>
                  <td className="px-3 py-2">{Object.entries(r.excluded_by_reason).map(([k, n]) => `${n} ${label(k)}`).join("; ") || "none"}</td>
                </tr>))}</tbody></table>
          </div>
        </Section>
        {lab.incompatible_histories.length > 0 && (
          <Section id="dq-compat" title="Histories with values that cannot be compared"
            description="These values are listed on My Trends but not joined into one line, because their units cannot be converted with a verified method.">
            <ul className="grid gap-1 text-sm">{lab.incompatible_histories.map((h) => (
              <li key={h.test_id}>{h.test_id.replace(/_/g, " ")}: {h.plotted} plotted in {h.plot_unit ?? "–"};{" "}
                {Object.entries(h.excluded).map(([k, n]) => `${n} not plotted (${label(k)})`).join(", ")}</li>))}</ul>
          </Section>)}
        <div className="grid gap-6 lg:grid-cols-2">
          <Section id="dq-status" title="Record status"><CountTable caption="Record status" keyHeader="Status"
            counts={lab.validation} total={lab.total_observations} /></Section>
          <Section id="dq-prov" title="Where your records came from"><CountTable caption="Record sources" keyHeader="Source"
            counts={lab.by_provenance} total={lab.total_observations} /></Section>
        </div>
        <Section id="dq-records" title="Correct a confirmed result" description="Use this when a confirmed value, unit or date is wrong.">
          <ObservationList />
        </Section>
      </>)}
      <Section id="dq-vitals" title="Vital signs">
        {s.vitals.status !== "ok" ? <p className="text-sm text-muted-foreground">{s.vitals.missing}</p> : (
          <p className="text-sm">{s.vitals.confirmed} of {s.vitals.total} readings confirmed; {s.vitals.unconfirmed_device_readings} device
            readings wait for your confirmation and are not used until you confirm them.</p>)}
      </Section>
      <p className="text-xs text-muted-foreground">Unit registry {s.unit_registry_version} · readiness {s.readiness_version}.
        Converted values are used only when the conversion is exact by definition (for example g/dL to g/L).</p>
    </div>
  )
}
