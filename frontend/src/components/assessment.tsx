// Shared pieces for the configuration-governed assessment pages (Vital Score, Risk Insights, Programs).
// They only display what the server returns: no thresholds, no ranking and no clinical wording are computed here.
import { AlertOctagon, FlaskConical, ShieldQuestion } from "lucide-react"
import { fmtDate } from "@/components/health/status"
import { useTexts } from "@/i18n/page"
import { assessment } from "@/i18n/pages/assessment"
import { cn } from "@/lib/utils"

export interface Reference { title: string; organization: string; section?: string | null; version?: string | null
  publication_date?: string | null; url?: string | null }
export interface CriticalNotice { test_id: string; test_name?: string | null; value: string; unit?: string | null
  sample_date: string; message: string; source?: string }
export interface SupportingObservation { label: string; comparator?: string | null; value_as_reported?: string | null
  unit_as_reported?: string | null; sample_date?: string | null; usable: boolean }
export interface MissingInfo { label: string; required: boolean; explanation: string }

/** Synthetic configurations are labelled at the top AND the bottom of a page, as in the legacy pages. */
export function DemoBanner({ label }: { label?: string | null }) {
  if (!label) return null
  return (
    <div role="note" className="flex items-start gap-2 rounded-xl border-2 border-dashed border-status-outside/60
      bg-status-outside-soft p-3 text-sm font-semibold text-status-outside">
      <FlaskConical className="mt-0.5 size-4 shrink-0" aria-hidden="true" />{label}
    </div>
  )
}

/** Laboratory-printed critical flags or approved critical-value rules: always first, never hidden. */
export function CriticalNotices({ notices, text }: { notices?: CriticalNotice[]; text?: string | null }) {
  const { t, rich } = useTexts(assessment)
  if (!notices?.length) return null
  return (
    <section role="alert" className="rounded-2xl border-2 border-status-critical/50 bg-status-critical-soft p-4">
      <h2 className="flex items-center gap-2 text-base font-bold text-status-critical">
        <AlertOctagon className="size-5" aria-hidden="true" />{t("prompt")}</h2>
      {text && <p className="mt-1 text-sm">{text}</p>}
      <ul className="mt-2 flex list-disc flex-col gap-1 pl-5 text-sm">
        {notices.map((n, i) => (
          <li key={i}><span className="font-semibold">{n.test_name || n.test_id}: {n.value} {n.unit ?? ""}</span>{" "}
            ({fmtDate(n.sample_date)}). {n.message}{n.source === "laboratory_printed_flag"
              ? ` ${t("sourceLab")}` : n.source ? ` ${t("sourceRule")}` : ""}</li>
        ))}
      </ul>
      <p className="mt-2 text-sm font-semibold">{rich("unwell", { phone: <a className="underline" href="tel:112">112</a> })}</p>
    </section>
  )
}

export function Unavailable({ title, message, note }: { title: string; message?: string | null; note?: string | null }) {
  return (
    <div role="status" className="flex gap-3 rounded-2xl border bg-status-missing-soft p-5">
      <ShieldQuestion className="mt-0.5 size-6 shrink-0 text-status-missing" aria-hidden="true" />
      <div className="flex flex-col gap-1">
        <h2 className="text-base font-semibold">{title}</h2>
        {message && <p className="text-sm">{message}</p>}
        {note && <p className="text-sm text-muted-foreground">{note}</p>}
      </div>
    </div>
  )
}

export function SubLabel({ children }: { children: React.ReactNode }) {
  return <h4 className="mt-3 text-xs font-semibold tracking-wide text-muted-foreground uppercase">{children}</h4>
}

export function Bullets({ items, muted }: { items?: string[] | null; muted?: boolean }) {
  if (!items?.length) return null
  return <ul className={cn("mt-1 flex list-disc flex-col gap-1 pl-5 text-sm", muted && "text-muted-foreground")}>
    {items.map((t, i) => <li key={i}>{t}</li>)}</ul>
}

export function References({ refs }: { refs?: Reference[] | null }) {
  const { t } = useTexts(assessment)
  if (!refs?.length) return <p className="text-sm text-muted-foreground">{t("noSources")}</p>
  return <Bullets muted items={refs.map((c) => `${c.title} — ${c.organization}${c.section ? ", " + c.section : ""}${
    c.version ? " (" + c.version + ")" : ""}`)} />
}

export function SupportingTable({ rows, caption }: { rows?: SupportingObservation[]; caption: string }) {
  const { t } = useTexts(assessment)
  if (!rows?.length) return null
  return (
    <div className="mt-2 overflow-x-auto rounded-md" tabIndex={0} role="region" aria-label={caption}>
      <table className="w-full min-w-[28rem] text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead><tr className="border-b text-left text-xs text-muted-foreground">
          <th className="py-1.5 pr-3 font-medium">{t("result")}</th><th className="py-1.5 pr-3 font-medium">{t("asReported")}</th>
          <th className="py-1.5 pr-3 font-medium">{t("sampleDate")}</th><th className="py-1.5 font-medium">{t("used")}</th></tr></thead>
        <tbody>{rows.map((o, i) => (
          <tr key={i} className="border-b last:border-0">
            <td className="py-1.5 pr-3">{o.label}</td>
            <td className="py-1.5 pr-3 tabular-nums">{o.comparator ?? ""}{o.value_as_reported ?? ""} {o.unit_as_reported ?? ""}</td>
            <td className="py-1.5 pr-3">{fmtDate(o.sample_date)}</td>
            <td className="py-1.5">{o.usable ? t("wasUsed") : t("notUsable")}</td>
          </tr>))}</tbody>
      </table>
    </div>
  )
}

export function MissingList({ items }: { items?: MissingInfo[] }) {
  const { t } = useTexts(assessment)
  if (!items?.length) return null
  return <><SubLabel>{t("missing")}</SubLabel>
    <Bullets items={items.map((m) => t("missingItem", { label: m.label, need: t(m.required ? "required" : "optional"),
      explanation: m.explanation }))} /></>
}

export function ReviewLine({ demo, by, date }: { demo: boolean; by?: string | null; date?: string | null }) {
  const { t } = useTexts(assessment)
  return <p className="mt-3 text-sm text-muted-foreground">{demo ? t("reviewDemo")
    : t("reviewApproved", { by: by ?? t("anApprover"), date: fmtDate(date) })}</p>
}
