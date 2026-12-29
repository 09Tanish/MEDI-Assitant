// The ONE place where a server-computed comparison bucket becomes words, an icon and a colour (Phase 12, §20).
// Colour is never the only cue: every status renders an icon AND words. No severity is inferred from how far a
// value is outside a range; "outside" has a single style. Critical styling is reserved for the laboratory's own
// critical flag or approved urgent guidance.
import { AlertOctagon, ArrowDown, ArrowUp, CircleDot, CircleHelp, Info, type LucideIcon, Shuffle } from "lucide-react"
import type { Bucket } from "@/lib/health"
import { medical } from "@/i18n/en"
import { pageText, type Values } from "@/i18n/page"
import { healthStatus } from "@/i18n/pages/healthStatus"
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

type Key = keyof typeof healthStatus.texts
/** `t` of useTexts(healthStatus); without it the words are English. */
export type StatusT = (key: Key, values?: Values) => string
const english: StatusT = (key, values) => pageText(healthStatus, key, "en").text.replace(/\{(\w+)\}/g,
  (m, k: string) => values && k in values ? String(values[k]) : m)
const has = (key: string): key is Key => Object.hasOwn(healthStatus.texts, key)

/** Plain words for any exclusion code the server sends. An unknown code is never shown to the reader as a code. */
export function excludedText(code: string | null | undefined, t: StatusT = english): string {
  if (!code) return t("notComparable")
  const known = `excluded.${code}`
  if (has(known)) return t(known)
  const [kind, field] = code.split(":")
  const named = `field.${field}`
  const what = t(has(named) ? named : "field.other")
  if (kind === "method_not_recorded") return t("methodNotRecorded", { what })
  if (kind === "method_differs") return t("methodDiffers", { what })
  if (kind === "method_differs_no_majority") return t("methodNoMajority", { what })
  return t("notComparable")
}

/** Why a result was not compared with the printed range, or undefined for a code without words. */
export function comparisonReason(code: string | null | undefined, t: StatusT = english): string | undefined {
  const key = `comparison.${code}`
  return has(key) ? t(key) : undefined
}

export function fmtDate(iso: string | null | undefined, withTime = false): string {
  if (!iso) return english("dateNotRecorded")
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
  if (value == null || value === "") return english("notRecorded")
  const cmp = comparator === "<=" ? "≤" : comparator === ">=" ? "≥" : comparator ?? ""
  return `${cmp}${value}${unit ? " " + unit : ""}`
}

export function fmtDelta(delta: string, unit?: string | null): string {
  const n = Number(delta)
  const sign = n > 0 ? "+" : n < 0 ? "−" : "±"
  return `${sign}${delta.replace(/^-/, "")}${unit ? " " + unit : ""}`
}

export function rangeText(r: { low: string | null; high: string | null; low_inclusive: boolean
  high_inclusive: boolean } | null | undefined, t: StatusT = english): string {
  if (!r) return t("noUsableRange")
  if (r.low != null && r.high != null) return t("rangeBoth", { low: r.low, high: r.high })
  if (r.high != null) return t(r.high_inclusive ? "atMost" : "below", { value: r.high })
  if (r.low != null) return t(r.low_inclusive ? "atLeast" : "above", { value: r.low })
  return t("noUsableRange")
}
