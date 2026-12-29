// Where a confirmed value sits relative to the range PRINTED BY THE LABORATORY (Phase 12, §13/§15).
// Drawn only from the server's parsed range (range_used) and the confirmed value. Supports two-sided and one-sided
// ranges and inclusive (filled end) or exclusive (hollow end) bounds. A censored value ("<0.5") is drawn as the
// interval it stands for, never as a point. The scale is arithmetic placement only: distance outside the range
// carries no severity, and the marker has the same style wherever it falls.
import { useTexts } from "@/i18n/page"
import { healthStatus } from "@/i18n/pages/healthStatus"
import { resultCard } from "@/i18n/pages/resultCard"
import type { RangeUsed } from "@/lib/health"
import { rangeText } from "./status"

const W = 320, H = 46, PAD = 14, Y = 22

export function BiomarkerRangeIndicator({ value, comparator, unit, range, label }: {
  value: string | null; comparator: string | null; unit: string | null; range: RangeUsed | null; label: string
}) {
  const { t } = useTexts(resultCard)
  const { t: st } = useTexts(healthStatus)
  const v = value != null && value !== "" && !Number.isNaN(Number(value)) ? Number(value) : null
  if (!range || (range.low == null && range.high == null) || v == null) {
    return <p className="text-sm text-muted-foreground">{t(!range ? "noPictureNoRange" : "noPictureNotNumber")}</p>
  }
  const lo = range.low != null ? Number(range.low) : null
  const hi = range.high != null ? Number(range.high) : null
  const anchors = [lo, hi, v].filter((x): x is number => x != null)
  let min = Math.min(...anchors), max = Math.max(...anchors)
  const span = (hi != null && lo != null ? hi - lo : Math.abs(lo ?? hi ?? 1)) || 1
  min -= span * 0.35
  max += span * 0.35
  if (lo == null) min = Math.min(min, (hi ?? v) - span) // one-sided upper bound: open to the left
  if (hi == null) max = Math.max(max, (lo ?? v) + span) // one-sided lower bound: open to the right
  const x = (n: number) => PAD + ((n - min) / (max - min)) * (W - 2 * PAD)
  const bandL = lo != null ? x(lo) : PAD
  const bandR = hi != null ? x(hi) : W - PAD
  const censored = !!comparator
  const vx = x(v)
  const desc = t("pictureLabel", { label, value: `${comparator ?? ""}${value}${unit ? " " + unit : ""}`,
    range: `${rangeText(range, st)}${unit ? " " + unit : ""}` }) + (censored ? ` ${t("pictureCensored")}` : "")
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full max-w-sm" role="img" aria-label={desc}>
      <rect x={PAD} y={Y - 4} width={W - 2 * PAD} height={8} rx={4} fill="var(--muted)" />
      <rect x={bandL} y={Y - 4} width={Math.max(2, bandR - bandL)} height={8}
        rx={lo == null || hi == null ? 0 : 4} fill="var(--status-within-fill)" opacity={0.85} />
      {lo != null && <circle cx={bandL} cy={Y} r={4.5} fill={range.low_inclusive ? "var(--status-within-fill)" : "var(--card)"}
        stroke="var(--status-within-fill)" strokeWidth={2} />}
      {hi != null && <circle cx={bandR} cy={Y} r={4.5} fill={range.high_inclusive ? "var(--status-within-fill)" : "var(--card)"}
        stroke="var(--status-within-fill)" strokeWidth={2} />}
      {lo == null && <text x={PAD} y={Y + 18} fontSize="10" fill="var(--muted-foreground)">{t("noLower")}</text>}
      {hi == null && <text x={W - PAD} y={Y + 18} fontSize="10" textAnchor="end" fill="var(--muted-foreground)">
        {t("noUpper")}</text>}
      {lo != null && <text x={bandL} y={Y + 18} fontSize="10" textAnchor="middle" fill="var(--muted-foreground)">{range.low}</text>}
      {hi != null && <text x={bandR} y={Y + 18} fontSize="10" textAnchor="middle" fill="var(--muted-foreground)">{range.high}</text>}
      {censored ? (
        <g>
          <line x1={vx} x2={comparator!.startsWith("<") ? PAD : W - PAD} y1={Y - 12} y2={Y - 12} stroke="var(--foreground)"
            strokeWidth={2} strokeDasharray="3 3" />
          <path d={`M${vx - 5} ${Y - 18} L${vx + 5} ${Y - 18} L${vx} ${Y - 9} Z`} fill="var(--card)"
            stroke="var(--foreground)" strokeWidth={1.5} />
        </g>
      ) : (
        <path d={`M${vx - 6} ${Y - 18} L${vx + 6} ${Y - 18} L${vx} ${Y - 8} Z`} fill="var(--foreground)" />
      )}
    </svg>
  )
}
