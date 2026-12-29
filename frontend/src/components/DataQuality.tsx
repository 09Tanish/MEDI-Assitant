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
import { useTexts } from "@/i18n/page"
import { dataQuality } from "@/i18n/pages/dataQuality"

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

type Key = keyof typeof dataQuality.texts
const has = (key: string): key is Key => Object.hasOwn(dataQuality.texts, key)
/** The words for a code from the server; a code without words is shown with spaces. */
function useLabel() {
  const { t } = useTexts(dataQuality)
  return (k: string) => { const key = `label.${k}`; return has(key) ? t(key) : k.replace(/_/g, " ") }
}
const pct = (n: number, d: number) => (d ? `${Math.round((n / d) * 100)}%` : "–")

function Stat({ title, value, of, note, icon: Icon }: { title: string; value: number; of?: number; note?: string
  icon: typeof ShieldCheck }) {
  const { t } = useTexts(dataQuality)
  return (
    <Panel className="flex flex-col gap-1">
      <p className="flex items-center gap-2 text-sm text-muted-foreground"><Icon className="size-4" aria-hidden="true" />{title}</p>
      <p className="text-2xl font-semibold tabular-nums">{value}{of !== undefined &&
        <span className="text-sm font-normal text-muted-foreground"> {t("ofTotal", { total: of })}</span>}</p>
      {note && <p className="text-xs text-muted-foreground">{note}</p>}
    </Panel>
  )
}

function CountTable({ caption, counts, total, keyHeader }: { caption: string; counts: Counts; total: number; keyHeader: string }) {
  const { t } = useTexts(dataQuality)
  const label = useLabel()
  const rows = Object.entries(counts)
  if (!rows.length) return <p className="text-sm text-muted-foreground">{t("noneRecorded")}</p>
  return (
    <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label={caption}>
      <table className="w-full min-w-max text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-muted/60 text-left text-xs text-muted-foreground"><tr>
          <th scope="col" className="px-3 py-2 font-semibold">{keyHeader}</th>
          <th scope="col" className="px-3 py-2 font-semibold">{t("records")}</th>
          <th scope="col" className="px-3 py-2 font-semibold">{t("share")}</th></tr></thead>
        <tbody>{rows.map(([k, n]) => (
          <tr key={k} className="border-t"><th scope="row" className="px-3 py-2 text-left font-medium">{label(k)}</th>
            <td className="px-3 py-2 tabular-nums">{n}</td><td className="px-3 py-2 tabular-nums">{pct(n, total)}</td></tr>))}
        </tbody>
      </table>
    </div>
  )
}

export function ReviewGroup({ g }: { g: Group }) {
  const { t } = useTexts(dataQuality)
  const label = useLabel()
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
        <p className="text-sm text-muted-foreground">{g.review_status === "resolved" ? t("reviewed") : t("needsReview")}{" "}
          {t("nothingDeleted")} {g.kind === "conflict" ? t("conflictUnused") : t("countedOnce")}</p>
      </div>
      <ul className="grid gap-1 text-sm">{g.observations.map((o) => (
        <li key={o.observation_id} className="flex flex-wrap gap-x-3">
          <span className="font-medium tabular-nums">{o.comparator ?? ""}{o.value} {o.unit ?? ""}</span>
          <span className="text-muted-foreground">{t("confirmedOn", { date: fmtDate(o.confirmed_at) })}</span>
          <span>{o.used_in_calculations ? t("used") : t("notUsed", { reason: label(o.exclusion_reason ?? "") })}</span>
        </li>))}</ul>
      {g.review_status === "resolved" ? (
        <Button variant="outline" className="min-h-11 self-start" disabled={m.isPending} onClick={() => m.mutate("reopened")}>{t("reviewAgain")}</Button>
      ) : (
        <form className="grid gap-3" onSubmit={(e) => { e.preventDefault(); if (decision) m.mutate(decision) }}>
          <fieldset className="grid gap-1"><legend className="text-sm font-medium">{t("whatAreThese")}</legend>
            {g.allowed_decisions.map((d) => (
              <label key={d} className="flex min-h-11 items-center gap-2 text-sm">
                <input type="radio" name={`d-${id}`} value={d} checked={decision === d} onChange={() => setDecision(d)} />{label(d)}
              </label>))}
          </fieldset>
          {needsKept && <div className="grid gap-1"><Label htmlFor={`k-${id}`}>{t("valueToKeep")}</Label>
            <select id={`k-${id}`} className="min-h-11 rounded-md border border-input bg-transparent px-3 text-sm" value={kept}
              onChange={(e) => setKept(e.target.value)}>{g.observations.map((o) =>
                <option key={o.observation_id} value={o.observation_id}>{o.comparator ?? ""}{o.value} {o.unit ?? ""}</option>)}</select></div>}
          <div className="grid gap-1"><Label htmlFor={`r-${id}`}>{t("reasonOptional")}</Label>
            <Textarea id={`r-${id}`} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} /></div>
          <Button type="submit" className="min-h-11 self-start" disabled={m.isPending || !decision}>{t("saveReview")}</Button>
          {m.isError && <p role="alert" className="text-sm text-status-critical">{(m.error as Error).message}</p>}
        </form>
      )}
    </Panel>
  )
}

function AmendForm({ o, onDone }: { o: ObsRow; onDone: () => void }) {
  const { t } = useTexts(dataQuality)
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
    <form id={`dq-form-${o.observation_id}`} aria-label={t("correctName", { name: o.test_name ?? t("result") })}
      className="grid gap-3 rounded-xl border p-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); m.mutate() }}>
      <div className="grid gap-1"><Label htmlFor={`v-${id}`}>{t("value")}</Label><Input id={`v-${id}`} value={value} onChange={(e) => setValue(e.target.value)} /></div>
      <div className="grid gap-1"><Label htmlFor={`u-${id}`}>{t("unit")}</Label><Input id={`u-${id}`} value={unit} onChange={(e) => setUnit(e.target.value)} /></div>
      <div className="grid gap-1"><Label htmlFor={`s-${id}`}>{t("sampleDate")}</Label><Input id={`s-${id}`} type="date" value={date} onChange={(e) => setDate(e.target.value)} /></div>
      <div className="grid gap-1 sm:col-span-3"><Label htmlFor={`why-${id}`}>{t("why")}</Label>
        <Textarea id={`why-${id}`} required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} /></div>
      <p className="text-xs text-muted-foreground sm:col-span-3">{t("originalKept")}</p>
      <div className="flex gap-2 sm:col-span-3">
        <Button type="submit" className="min-h-11" disabled={m.isPending || !reason.trim()}>{t("saveCorrection")}</Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onDone}>{t("cancel")}</Button>
      </div>
      {m.isError && <p role="alert" className="text-sm text-status-critical sm:col-span-3">{conflict
        ? t("changedElsewhere") : (m.error as Error).message}</p>}
    </form>
  )
}

function HistoryView({ id }: { id: string }) {
  const { t, rich } = useTexts(dataQuality)
  const q = useQuery({ queryKey: ["dq", "history", id], queryFn: () => api<{ original: { value: string | null; unit: string | null }
    amendments: { version: number; fields: string[]; reason: string; at: string; changes: Record<string, { from: string | null; to: string | null }> }[]
    pre_confirmation_corrections: { sequence: number; changes: Record<string, { from: unknown; to: unknown }>; created_at: string }[] }>(
    "GET", `/data-quality/observations/${id}/history`) })
  if (q.isLoading) return <Skeleton className="h-16" />
  if (q.isError) return <ErrorState error={q.error} what={t("historyWhat")} />
  const d = q.data!
  return (
    <ol className="grid gap-1 rounded-xl border p-3 text-sm" aria-label={t("historyLabel")}>
      <li>{rich("original", { value: <span className="tabular-nums">{d.original.value ?? t("notRecorded")} {d.original.unit ?? ""}</span> })}</li>
      {d.pre_confirmation_corrections.map((c) => <li key={`p${c.sequence}`}>{t("correctedBefore", { date: fmtDate(c.created_at),
        fields: Object.keys(c.changes).join(", ") })}</li>)}
      {d.amendments.map((a) => <li key={`a${a.version}`}>{t("version", { version: a.version, date: fmtDate(a.at), changes: Object.entries(a.changes).map(([f, ch]) =>
        `${f} ${ch.from ?? "–"} → ${ch.to ?? "–"}`).join("; "), reason: a.reason })}</li>)}
    </ol>
  )
}

function ObservationList() {
  const { t } = useTexts(dataQuality)
  const label = useLabel()
  const q = useQuery({ queryKey: ["dq", "observations"], queryFn: () => api<{ observations: ObsRow[] }>("GET", "/data-quality/observations") })
  const [open, setOpen] = React.useState<{ id: string; mode: "edit" | "history" } | null>(null)
  // Phase 20B (W20, WCAG 2.4.3): closing the correction form (Cancel or Save) unmounts it; focus returns to the button
  // that opened it instead of falling back to the page body.
  const closeEdit = (id: string) => {
    setOpen(null)
    requestAnimationFrame(() => document.getElementById(`dq-correct-${id}`)?.focus())
  }
  if (q.isLoading) return <Skeleton className="h-40" />
  if (q.isError) return <ErrorState error={q.error} what={t("recordsWhat")} />
  const rows = q.data!.observations.filter((o) => o.confirmation === "confirmed")
  if (!rows.length) return <p className="text-sm text-muted-foreground">{t("noConfirmed")}</p>
  return (
    <ul className="grid gap-2">{rows.map((o) => (
      <li key={o.observation_id} className="rounded-xl border p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="font-medium">{o.test_name} <span className="tabular-nums">{o.comparator ?? ""}{o.value ?? t("notRecorded")} {o.unit ?? ""}</span></p>
            <p className="text-xs text-muted-foreground">{fmtDate(o.sample_date)} · {label(o.provenance.primary)} · {label(o.validation.status)}
              {o.validation.reasons.length ? ` (${o.validation.reasons.map(label).join(", ")})` : ""}{o.version ? ` ${t("versionShort", { version: o.version })}` : ""}</p>
          </div>
          <div className="flex gap-2">
            <Button id={`dq-correct-${o.observation_id}`} variant="outline" className="min-h-11"
              aria-expanded={open?.id === o.observation_id && open.mode === "edit"}
              aria-controls={open?.id === o.observation_id && open.mode === "edit" ? `dq-form-${o.observation_id}` : undefined}
              onClick={() => setOpen(open?.id === o.observation_id && open.mode === "edit" ? null : { id: o.observation_id, mode: "edit" })}>
              <PencilLine aria-hidden="true" />{t("correct")}{" "}<span className="sr-only">{o.test_name}</span></Button>
            <Button variant="ghost" className="min-h-11" aria-expanded={open?.id === o.observation_id && open.mode === "history"}
              onClick={() => setOpen(open?.id === o.observation_id && open.mode === "history" ? null : { id: o.observation_id, mode: "history" })}>
              <History aria-hidden="true" />{t("history")}{" "}<span className="sr-only">{t("historyOf", { name: o.test_name })}</span></Button>
          </div>
        </div>
        {open?.id === o.observation_id && <div className="mt-3">{open.mode === "edit"
          ? <AmendForm o={o} onDone={() => closeEdit(o.observation_id)} /> : <HistoryView id={o.observation_id} />}</div>}
      </li>))}</ul>
  )
}

export function DataQualityDashboard() {
  const { t } = useTexts(dataQuality)
  const label = useLabel()
  const sq = useQuery({ queryKey: ["dq", "summary"], queryFn: () => api<Summary>("GET", "/data-quality/summary") })
  const gq = useQuery({ queryKey: ["dq", "review"], enabled: sq.data?.laboratory.status === "ok",
    queryFn: () => api<{ groups: Group[] }>("GET", "/data-quality/review") })
  if (sq.isLoading) return <Skeleton className="h-72" />
  if (sq.isError) return <ErrorState error={sq.error} what={t("summaryWhat")} />
  const s = sq.data!
  const lab = s.laboratory
  return (
    <div className="flex flex-col gap-6">
      <ToneNote tone="info" title={t("notScoreTitle")}>{s.notice}</ToneNote>
      {lab.status !== "ok" ? (
        <EmptyState icon={FileWarning} title={t("labUnavailable")}>{lab.missing}</EmptyState>
      ) : lab.total_observations === 0 ? (
        <EmptyState icon={FileWarning} title={t("noLab")}
          action={<a className="text-sm font-medium text-primary underline" href="/labs">{t("upload")}</a>}>
          {t("shownOnce")}</EmptyState>
      ) : (<>
        <section aria-label={t("counts")} className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat icon={ShieldCheck} title={t("confirmedResults")} value={lab.confirmed} of={lab.total_observations}
            note={t("confirmedNote", { unconfirmed: lab.unconfirmed, excluded: lab.excluded_at_review })} />
          <Stat icon={PencilLine} title={t("needCheck")} value={lab.needing_correction} of={lab.confirmed}
            note={t("needCheckNote", { corrected: lab.corrected_records, amended: lab.amended_after_confirmation })} />
          <Stat icon={CopyCheck} title={t("duplicates")} value={lab.duplicate_groups}
            note={t("needYourReview", { count: lab.duplicate_groups_needing_review })} />
          <Stat icon={GitCompareArrows} title={t("conflicts")} value={lab.conflict_groups}
            note={t("needYourReview", { count: lab.conflict_groups_needing_review })} />
        </section>
        <Section id="dq-review" title={t("reviewTitle")} description={t("reviewNote")}>
          {gq.isLoading ? <Skeleton className="h-32" /> : gq.isError ? <ErrorState error={gq.error} what={t("reviewWhat")} />
            : !gq.data!.groups.length ? <p className="text-sm text-muted-foreground">{t("nothingToReview")}</p>
              : <div className="grid gap-3">{gq.data!.groups.map((g) => <ReviewGroup key={g.group_id} g={g} />)}</div>}
        </Section>
        <Section id="dq-ready" title={t("readyTitle")} description={t("readyNote")}>
          <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label={t("readyLabel")}>
            <table className="w-full min-w-max text-sm"><caption className="sr-only">{t("readyLabel")}</caption>
              <thead className="bg-muted/60 text-left text-xs text-muted-foreground"><tr>{[t("feature"), t("considered"), t("usable"),
                t("setAside")].map((h) => <th key={h} scope="col" className="px-3 py-2 font-semibold">{h}</th>)}</tr></thead>
              <tbody>{Object.entries(lab.readiness).map(([op, r]) => (
                <tr key={op} className="border-t"><th scope="row" className="px-3 py-2 text-left font-medium">{label(op)}</th>
                  <td className="px-3 py-2 tabular-nums">{r.considered}</td>
                  <td className="px-3 py-2 tabular-nums">{r.eligible} ({pct(r.eligible, r.considered)})</td>
                  <td className="px-3 py-2">{Object.entries(r.excluded_by_reason).map(([k, n]) => `${n} ${label(k)}`).join("; ") || t("none")}</td>
                </tr>))}</tbody></table>
          </div>
        </Section>
        {lab.incompatible_histories.length > 0 && (
          <Section id="dq-compat" title={t("incompatibleTitle")} description={t("incompatibleNote")}>
            <ul className="grid gap-1 text-sm">{lab.incompatible_histories.map((h) => (
              <li key={h.test_id}>{h.test_id.replace(/_/g, " ")}: {t("plottedIn", { count: h.plotted, unit: h.plot_unit ?? "–" })}{" "}
                {Object.entries(h.excluded).map(([k, n]) => t("notPlotted", { count: n, reason: label(k) })).join(", ")}</li>))}</ul>
          </Section>)}
        <div className="grid gap-6 lg:grid-cols-2">
          <Section id="dq-status" title={t("recordStatus")}><CountTable caption={t("recordStatus")} keyHeader={t("status")}
            counts={lab.validation} total={lab.total_observations} /></Section>
          <Section id="dq-prov" title={t("sourcesTitle")}><CountTable caption={t("recordSources")} keyHeader={t("source")}
            counts={lab.by_provenance} total={lab.total_observations} /></Section>
        </div>
        <Section id="dq-records" title={t("correctTitle")} description={t("correctNote")}>
          <ObservationList />
        </Section>
      </>)}
      <Section id="dq-vitals" title={t("vitals")}>
        {s.vitals.status !== "ok" ? <p className="text-sm text-muted-foreground">{s.vitals.missing}</p> : (
          <p className="text-sm">{t("vitalsSummary", { confirmed: s.vitals.confirmed ?? "", total: s.vitals.total ?? "",
            unconfirmed: s.vitals.unconfirmed_device_readings ?? "" })}</p>)}
      </Section>
      <p className="text-xs text-muted-foreground">{t("registry", { units: s.unit_registry_version, readiness: s.readiness_version })}</p>
    </div>
  )
}
