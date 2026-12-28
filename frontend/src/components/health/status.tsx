// The ONE place where a server-computed comparison bucket becomes words, an icon and a colour (Phase 12, §20).
// Colour is never the only cue: every status renders an icon AND words. No severity is inferred from how far a
// value is outside a range; "outside" has a single style. Critical styling is reserved for the laboratory's own
// critical flag or approved urgent guidance.
import { AlertOctagon, ArrowDown, ArrowUp, CircleDot, CircleHelp, Info, type LucideIcon, Shuffle } from "lucide-react"
import type { Bucket } from "@/lib/health"
import { medical } from "@/i18n/en"
import { useI18n } from "@/lib/i18n"
import { cn } from "@/lib/utils"

export type Tone = "within" | "outside" | "critical" | "info" | "missing"

export const TONE_CLASS: Record<Tone, string> = {
  within: "bg-status-within-soft text-status-within border-status-within/30",
  outside: "bg-status-outside-soft text-status-outside border-status-outside/30",
  critical: "bg-status-critical-soft text-status-critical border-status-critical/40",
  info: "bg-status-info-soft text-status-info border-status-info/30",
  missing: "bg-status-missing-soft text-status-missing border-status-missing/30",
}
export const TONE_FILL: Record<Tone, string> = {
  within: "var(--status-within-fill)", outside: "var(--status-outside-fill)", critical: "var(--status-critical)",
  info: "var(--status-info-fill)", missing: "var(--status-missing-fill)",
}

export const BUCKET: Record<Bucket, { tone: Tone; label: string; short: string; icon: LucideIcon }> = {
  within: { tone: "within", label: medical["health.bucket.within"], short: medical["health.bucket.within.short"], icon: CircleDot },
  above: { tone: "outside", label: medical["health.bucket.above"], short: medical["health.bucket.above.short"], icon: ArrowUp },
  below: { tone: "outside", label: medical["health.bucket.below"], short: medical["health.bucket.below.short"], icon: ArrowDown },
  outside_expected: { tone: "outside", label: medical["health.bucket.outside_expected"], short: medical["health.bucket.outside_expected.short"], icon: Shuffle },
  unavailable: { tone: "missing", label: medical["health.bucket.unavailable"], short: medical["health.bucket.unavailable.short"], icon: CircleHelp },
}

// The interpretation engine's result_state values (cards) mapped onto the same vocabulary.
export function stateToBucket(state: string): Bucket {
  return state === "within_reference_range" ? "within" : state === "above_reference_range" ? "above"
    : state === "below_reference_range" ? "below" : state === "outside_reference_range" ? "outside_expected"
    : "unavailable"
}

export function StatusBadge({ bucket, critical, short, className }: {
  bucket: Bucket; critical?: boolean; short?: boolean; className?: string
}) {
  const { t } = useI18n()
  if (critical) {
    return (
      <span className={cn("inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-semibold",
        TONE_CLASS.critical, className)}>
        <AlertOctagon className="size-3.5" aria-hidden="true" />{t("health.bucket.critical")}
      </span>
    )
  }
  const b = BUCKET[bucket]
  const Icon = b.icon
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-semibold",
      TONE_CLASS[b.tone], className)}>
      <Icon className="size-3.5" aria-hidden="true" />{t(short ? `health.bucket.${bucket}.short` : `health.bucket.${bucket}`)}
    </span>
  )
}

export function ToneNote({ tone, title, children, className, role }: {
  tone: Tone; title?: string; children: React.ReactNode; className?: string; role?: string
}) {
  const Icon = tone === "critical" ? AlertOctagon : tone === "within" ? CircleDot : tone === "missing" ? CircleHelp
    : Info
  return (
    <div role={role} className={cn("flex gap-3 rounded-xl border p-3 text-sm", TONE_CLASS[tone], className)}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <div className="min-w-0 text-foreground">{title && <p className="font-semibold">{title}</p>}{children}</div>
    </div>
  )
}

export const EXCLUDED_REASON: Record<string, string> = {
  censored_value: "Reported as a limit (for example \"<0.5\"), so it is not a single point",
  unit_not_comparable: "Different unit; never mixed with the other values",
  unit_unknown: "Unit not recognised",
  missing_sample_date: "No sample date",
  // Phase 20 data quality
  unit_conversion_not_verified: "Different unit whose conversion has not been verified; never mixed with the other values",
  duplicate_record: "Same result as another record; counted once",
  conflicting_records: "Conflicts with another record for the same day; review it on the Data quality page",
  excluded_by_user_review: "You chose another record for this day",
  not_a_quantitative_value: "Not a number (for example \"Positive\")",
}

const METHOD_FIELD: Record<string, string> = { assay: "test method", specimen: "type of sample", fasting_status: "fasting status" }
/** Plain words for any exclusion code the server sends. An unknown code is never shown to the reader as a code. */
export function excludedText(code: string | null | undefined): string {
  if (!code) return "Not comparable"
  if (EXCLUDED_REASON[code]) return EXCLUDED_REASON[code]
  const [kind, field] = code.split(":")
  const what = METHOD_FIELD[field] ?? "method"
  if (kind === "method_not_recorded") return `The report does not say which ${what} was used, so it is not compared with other results`
  if (kind === "method_differs") return `Different ${what} from the other results`
  if (kind === "method_differs_no_majority") return `The reports used different ${what}s, so none are compared`
  return "Not comparable"
}

export const COMPARISON_REASON: Record<string, string> = {
  reference_range_missing: "No range printed",
  reference_range_context_specific: "Range depends on age, sex or other context",
  reference_range_ambiguous: "Range could not be read reliably",
  reference_range_unit_mismatch: "Range is in a different unit",
  result_unit_missing: "Result has no unit",
  censored_value_straddles_limit: "Result is a limit on both sides of the range",
  qualitative_comparison_unsupported: "Word result not supported",
  numeric_qualitative_mismatch: "Number and word cannot be compared",
}

export function fmtDate(iso: string | null | undefined, withTime = false): string {
  if (!iso) return "Date not recorded"
  // Sample dates are calendar dates (no time zone): format them without shifting the day.
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    const [y, m, d] = iso.split("-").map(Number)
    return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString(undefined, { day: "numeric", month: "short",
      year: "numeric", timeZone: "UTC" })
  }
  const dt = new Date(iso)
  if (Number.isNaN(dt.getTime())) return iso
  return withTime ? dt.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "2-digit",
    minute: "2-digit" }) : dt.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })
}

export function fmtValue(value: string | null | undefined, comparator?: string | null, unit?: string | null): string {
  if (value == null || value === "") return "Not recorded"
  const cmp = comparator === "<=" ? "≤" : comparator === ">=" ? "≥" : comparator ?? ""
  return `${cmp}${value}${unit ? " " + unit : ""}`
}

export function fmtDelta(delta: string, unit?: string | null): string {
  const n = Number(delta)
  const sign = n > 0 ? "+" : n < 0 ? "−" : "±"
  return `${sign}${delta.replace(/^-/, "")}${unit ? " " + unit : ""}`
}

export function rangeText(r: { low: string | null; high: string | null; low_inclusive: boolean
  high_inclusive: boolean } | null | undefined): string {
  if (!r) return "No usable range"
  if (r.low != null && r.high != null) return `${r.low} to ${r.high}`
  if (r.high != null) return `${r.high_inclusive ? "at most" : "below"} ${r.high}`
  if (r.low != null) return `${r.low_inclusive ? "at least" : "above"} ${r.low}`
  return "No usable range"
}
