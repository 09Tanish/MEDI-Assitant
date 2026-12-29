// Shared display for measured engineering evidence (Validation and Research pages). Every rate is shown with its
// numerator, denominator and 95% interval; a missing measurement says "not measured". Nothing is computed here.
import * as React from "react"
import { CheckCircle2, MinusCircle } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useTexts } from "@/i18n/page"
import { evidence } from "@/i18n/pages/evidence"
import { cn } from "@/lib/utils"

export interface Metric { value: number | null; k: number; n: number; ci95: [number, number] | null }
export const human = (s: string) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase())

type Say = ReturnType<typeof useTexts<keyof typeof evidence.texts>>["t"]
export function pct(m: Metric | null | undefined, t: Say): string {
  if (!m || m.value === null || m.value === undefined) return t("notMeasured")
  const value = (m.value * 100).toFixed(1), k = m.k, n = m.n
  return m.ci95 ? t("withCi", { value, k, n, low: (m.ci95[0] * 100).toFixed(1), high: (m.ci95[1] * 100).toFixed(1) })
    : t("withoutCi", { value, k, n })
}

/** A small horizontal bar for a proportion, with its interval as a whisker. Decorative: the text carries the value. */
export function MetricBar({ m }: { m?: Metric | null }) {
  if (!m || m.value === null || m.value === undefined) return null
  return (
    <span aria-hidden="true" className="relative mt-1 block h-1.5 w-full max-w-40 rounded-full bg-muted">
      <span className="absolute inset-y-0 left-0 rounded-full bg-chart-1" style={{ width: `${m.value * 100}%` }} />
      {m.ci95 && <span className="absolute top-1/2 h-3 -translate-y-1/2 border-x border-foreground/50"
        style={{ left: `${m.ci95[0] * 100}%`, width: `${(m.ci95[1] - m.ci95[0]) * 100}%` }} />}
    </span>
  )
}

export function MetricCell({ m }: { m?: Metric | null }) {
  const { t } = useTexts(evidence)
  return <span className="tabular-nums">{pct(m, t)}<MetricBar m={m} /></span>
}

export function YesNo({ v }: { v: boolean }) {
  const { t } = useTexts(evidence)
  return v ? <span className="inline-flex items-center gap-1 font-medium text-primary"><CheckCircle2 className="size-4" aria-hidden="true" />{t("yes")}</span>
    : <span className="inline-flex items-center gap-1 text-muted-foreground"><MinusCircle className="size-4" aria-hidden="true" />{t("no")}</span>
}

export const PAGE_SIZE = 25

/** Previous and next for a long list; nothing when it fits on one page. */
export function Pager({ page, size, total, onPage, what }: { page: number; size: number; total: number
  onPage: (p: number) => void; what?: string }) {
  const { t, rich } = useTexts(evidence)
  const hidden = <span className="sr-only"> {what ?? t("rows")}</span>
  if (total <= size) return null
  const last = Math.ceil(total / size)
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <Button variant="outline" className="min-h-11" disabled={page <= 1} onClick={() => onPage(page - 1)}>{rich("previous", { what: hidden })}</Button>
      <Button variant="outline" className="min-h-11" disabled={page >= last} onClick={() => onPage(page + 1)}>{rich("next", { what: hidden })}</Button>
      <p aria-live="polite" className="text-muted-foreground">{t("range", { from: (page - 1) * size + 1, to: Math.min(page * size, total), total })}</p>
    </div>
  )
}

export function DataTable({ head, rows, caption, className }: { head: string[]; rows: React.ReactNode[][]; caption: string
  className?: string }) {
  const { t } = useTexts(evidence)
  const [asked, setPage] = React.useState(1)
  const page = Math.min(asked, Math.max(1, Math.ceil(rows.length / PAGE_SIZE)))
  const shown = rows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
  return (
    <div className="flex min-w-0 flex-col gap-2">
      {/* Focusable so keyboard users can scroll a wide table (WCAG 2.1.1); named by the table caption. */}
      <div className={cn("overflow-x-auto rounded-xl border", className)} tabIndex={0} role="region" aria-label={caption}>
        {/* PO-05: a table with a name and a number fits every width; only wider tables scroll sideways. */}
        <table className={cn("w-full text-left text-sm", head.length > 2 && "min-w-[36rem]")}>
          <caption className="sr-only">{caption}</caption>
          <thead className="bg-muted/50"><tr>{head.map((h, i) => <th key={i} scope="col" className="px-3 py-2 text-xs font-semibold text-muted-foreground">{h || <span className="sr-only">{t("action")}</span>}</th>)}</tr></thead>
          <tbody>{shown.map((r, i) => <tr key={(page - 1) * PAGE_SIZE + i} className="border-t align-top">{r.map((c, j) => <td key={j} className="px-3 py-2">{c}</td>)}</tr>)}</tbody>
        </table>
      </div>
      <Pager page={page} size={PAGE_SIZE} total={rows.length} onPage={setPage} what={caption} />
    </div>
  )
}

/** Said before any figure on a staff or assurance page: what the figures do not show. */
export function NotProven({ children }: { children: React.ReactNode }) {
  const { t } = useTexts(evidence)
  return (
    <div role="note" className="rounded-xl border-2 border-border-strong bg-muted p-4 text-sm">
      <h2 className="font-semibold">{t("notProven")}</h2>
      <div className="mt-1 flex flex-col gap-1">{children}</div>
    </div>
  )
}

export interface StatusLevel { capability: string; name: string; enforcement: string; implemented: boolean
  technically_verified: boolean; clinically_reviewed: boolean; clinically_validated: boolean; authorized: boolean
  gates_passed: number; gates_required: number }
export interface EmergencyRun { status?: string; source?: string; independence_note?: string | null
  paths?: Record<string, { sensitivity: Metric; specificity: Metric; false_negatives: number }> }
export interface Dashboard { status_levels: StatusLevel[]; emergency: Record<string, EmergencyRun>
  claim_verification: Record<string, { status?: string; source?: string; detection_rate?: Metric; false_rejection_rate?: Metric }>
  lab_extraction: { overall?: Record<string, Metric>; note?: string; source?: string }
  claims: { total: number; eligible: number }; hazards: { total: number; open: number }
  incidents: { total: number }; review: { decisions_recorded: number; reviewer_pairs_measured: number }; disclaimer: string }

export function StatusLevelsTable({ d }: { d: Dashboard }) {
  const { t } = useTexts(evidence)
  return <DataTable caption={t("statusCaption")} head={[t("capability"), t("use"), t("implemented"), t("technical"),
    t("clinicalReview"), t("clinicalValidation"), t("authorised"), t("gates")]} rows={d.status_levels.map((c) => [c.name, human(c.enforcement),
    <YesNo v={c.implemented} />, <YesNo v={c.technically_verified} />, <YesNo v={c.clinically_reviewed} />,
    <YesNo v={c.clinically_validated} />, <YesNo v={c.authorized} />, t("gatesOf", { passed: c.gates_passed, required: c.gates_required })])} />
}

export function EmergencyTable({ d }: { d: Dashboard }) {
  const { t } = useTexts(evidence)
  const rows: React.ReactNode[][] = []
  Object.entries(d.emergency).forEach(([label, r]) => {
    if (!r.paths) { rows.push([human(label), "–", t("notMeasured"), "–", "–"]); return }
    Object.entries(r.paths).forEach(([p, m]) => rows.push([human(label), human(p), <MetricCell m={m.sensitivity} />,
      <MetricCell m={m.specificity} />, String(m.false_negatives)]))
  })
  return <DataTable caption={t("emergencyCaption")} head={[t("run"), t("path"), t("sensitivity"), t("specificity"), t("missed")]} rows={rows} />
}

export function ClaimsTable({ d }: { d: Dashboard }) {
  const { t } = useTexts(evidence)
  return <DataTable caption={t("claimCaption")} head={[t("claimSet"), t("rejected"), t("wronglyRejected")]}
    rows={Object.entries(d.claim_verification).map(([k, r]) => [human(k), <MetricCell m={r.detection_rate} />,
      <MetricCell m={r.false_rejection_rate} />])} />
}

export function LabTable({ d }: { d: Dashboard }) {
  const { t } = useTexts(evidence)
  const l = d.lab_extraction
  if (!l.overall) return <p className="text-sm text-muted-foreground">{t("labNotMeasured")}</p>
  return <DataTable caption={t("labCaption")} head={[t("metric"), t("result")]}
    rows={Object.entries(l.overall).map(([k, m]) => [human(k), <MetricCell m={m} />])} />
}
