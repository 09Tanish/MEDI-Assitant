// This result next to the previous COMPATIBLE confirmed result (same test, same plotted unit, not a limit).
// The change is arithmetic only; no "improved" or "worse" label exists without an approved methodology (§15).
import { ArrowRight, MoveRight } from "lucide-react"
import type { SummaryObservation } from "@/lib/health"
import { excludedText, fmtDate, fmtDelta, fmtValue } from "./status"

export function ReportComparisonCard({ o }: { o: SummaryObservation }) {
  const pc = o.previous_compatible
  if (!pc || pc.status !== "available" || !pc.previous) {
    return (
      <p className="text-sm text-muted-foreground">
        {!pc ? "History is not available for tests that are not in the catalogue."
          : pc.status === "no_previous" ? "This is the first compatible result of this test in your records."
          : `Not compared with earlier results: ${excludedText(pc.reason)}.`}
      </p>
    )
  }
  const unit = pc.previous.unit
  return (
    <div className="flex flex-col gap-2">
      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2 rounded-xl border bg-muted/40 p-3">
        <div className="min-w-0">
          <p className="text-xs text-muted-foreground">{fmtDate(pc.previous.sample_date)}</p>
          <p className="text-lg font-semibold tabular-nums">{pc.previous.value} <span className="text-sm font-normal">{unit}</span></p>
          <p className="truncate text-xs text-muted-foreground">Printed range then: {pc.previous.reported_range ?? "none"}</p>
        </div>
        <ArrowRight className="size-5 text-muted-foreground" aria-label="then" />
        <div className="min-w-0">
          <p className="text-xs text-muted-foreground">{fmtDate(o.sample_date)}</p>
          <p className="text-lg font-semibold tabular-nums">{pc.current_plot_value ?? o.value} <span className="text-sm font-normal">{unit}</span></p>
          <p className="truncate text-xs text-muted-foreground">Printed range now: {o.reported_range ?? "none"}</p>
        </div>
      </div>
      {pc.change && (
        <p className="flex items-center gap-1.5 text-sm"><MoveRight className="size-4 text-muted-foreground" aria-hidden="true" />
          Numerical change: <strong className="tabular-nums">{fmtDelta(pc.change.delta, pc.change.unit)}{pc.change.percent?.value
            ? ` (${fmtDelta(pc.change.percent.value)}%)` : ""}</strong></p>
      )}
      <p className="text-xs text-muted-foreground">Simple subtraction between two confirmed values in the same unit. It is
        not an assessment of improvement or worsening.{unit !== o.unit ? ` Shown in ${unit}; the report printed ` +
        `${fmtValue(o.value, o.comparator, o.unit)}.` : ""}</p>
    </div>
  )
}
