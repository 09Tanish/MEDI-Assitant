// One value against the range PRINTED ON ITS OWN REPORT (UX-01): the range as a neutral band, the value as a marker, and
// words. No grades, no colour that says good or bad, the same marker wherever it falls. No range, no line. Above, below
// or within is the SERVER's comparison (`comparison`); this part never works it out. Geometry: lib/rangeBand.
import type { RangeUsed, Bucket } from "@/lib/health"
import { useI18n, MedicalText } from "@/lib/i18n"
import { rangeBand } from "@/lib/rangeBand"
import { cn } from "@/lib/utils"
import { rangeText } from "./status"

const W = 320, H = 28, PAD = 8, Y = 14

export interface RangeLineProps {
  /** Accessible name of the picture, usually the name of the test. */
  label: string
  value: string | null
  comparator?: string | null
  unit?: string | null
  /** The parsed range of this report, or null. */
  range: RangeUsed | null
  /** The range exactly as the report prints it, for example "<200" or "≥40". */
  reportedRange?: string | null
  comparison?: Bucket | null
  /** The caller already shows the words (ValueCard): they stay in the picture's accessible name only. */
  wordsShownElsewhere?: boolean
  className?: string
}

export function RangeLine({ label, value, comparator, unit, range, reportedRange, comparison, wordsShownElsewhere, className }: RangeLineProps) {
  const { t } = useI18n()
  const printed = reportedRange || (range && (range.low != null || range.high != null) ? rangeText(range) : null)
  const v = value != null && value !== "" && Number.isFinite(Number(value)) ? Number(value) : null
  const band = v != null && range && (range.low != null || range.high != null) ? rangeBand([v], range) : null
  const words = comparison ? t(`health.bucket.${comparison}`) : null
  const x = (n: number) => PAD + ((n - band!.domain[0]) / (band!.domain[1] - band!.domain[0])) * (W - 2 * PAD)
  const edge = (at: number, inclusive: boolean) => <line x1={x(at)} x2={x(at)} y1={Y - 9} y2={Y + 9} stroke="var(--status-within-fill)"
    strokeWidth={2} strokeDasharray={inclusive ? undefined : "4 3"} />
  return (
    <div className={cn("flex min-w-0 flex-col gap-1 text-sm", className)}>
      {words && !wordsShownElsewhere && <p className="font-medium">{words}</p>}
      {band && (
        <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full max-w-sm" role="img"
          aria-label={`${label}: ${comparator ?? ""}${value}${unit ? " " + unit : ""}. ${t("health.range.printed", { range: printed! })}${words ? ". " + words : ""}`}>
          <rect x={PAD} y={Y - 2} width={W - 2 * PAD} height={4} rx={2} fill="var(--muted)" />
          <rect data-part="band" x={x(band.y1)} y={Y - 7} width={Math.max(x(band.y2) - x(band.y1), 2)} height={14} rx={3}
            fill="var(--status-within-fill)" opacity={0.35} />
          {band.low != null && edge(band.low, range!.low_inclusive)}
          {band.high != null && edge(band.high, range!.high_inclusive)}
          {comparator ? (
            // "<0.5" stands for everything on one side of the number: an arrow from a hollow mark, never a single point.
            <g data-part="marker">
              <line x1={x(v!)} x2={comparator.startsWith("<") ? PAD : W - PAD} y1={Y} y2={Y} stroke="var(--foreground)" strokeWidth={2} strokeDasharray="3 3" />
              <circle cx={x(v!)} cy={Y} r={5} fill="var(--card)" stroke="var(--foreground)" strokeWidth={2} />
            </g>
          ) : <circle data-part="marker" cx={x(v!)} cy={Y} r={6} fill="var(--foreground)" stroke="var(--card)" strokeWidth={2} />}
        </svg>
      )}
      <p className="text-muted-foreground">
        {!printed ? <MedicalText k="health.range.none" /> : band ? <MedicalText k="health.range.printed" vars={{ range: printed }} />
          : <><MedicalText k={v == null ? "health.range.printed" : "health.range.unusable"} vars={{ range: printed }} />
            {v == null && <span className="block"><MedicalText k="health.range.notNumber" /></span>}</>}
      </p>
    </div>
  )
}
