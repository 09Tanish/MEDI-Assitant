// This result next to the previous COMPATIBLE confirmed result (same test, same plotted unit, not a limit).
// The change is arithmetic only; no "improved" or "worse" label exists without an approved methodology (§15).
import { ArrowRight, MoveRight } from "lucide-react"
import { useTexts } from "@/i18n/page"
import { healthStatus } from "@/i18n/pages/healthStatus"
import { resultCard } from "@/i18n/pages/resultCard"
import type { SummaryObservation } from "@/lib/health"
import { excludedText, fmtDate, fmtDelta, fmtValue } from "./status"

export function ReportComparisonCard({ o }: { o: SummaryObservation }) {
  const { t } = useTexts(resultCard)
  const { t: st } = useTexts(healthStatus)
  const pc = o.previous_compatible
  if (!pc || pc.status !== "available" || !pc.previous) {
    return (
      <p className="text-sm text-muted-foreground">
        {!pc ? t("noHistory")
          : pc.status === "no_previous" ? t("first")
          : t("notCompared", { reason: excludedText(pc.reason, st) })}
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
          <p className="truncate text-sm text-muted-foreground">{t("rangeThen", { range: pc.previous.reported_range ?? t("noRange") })}</p>
        </div>
        <ArrowRight className="size-5 text-muted-foreground" aria-label={t("then")} />
        <div className="min-w-0">
          <p className="text-xs text-muted-foreground">{fmtDate(o.sample_date)}</p>
          <p className="text-lg font-semibold tabular-nums">{pc.current_plot_value ?? o.value} <span className="text-sm font-normal">{unit}</span></p>
          <p className="truncate text-sm text-muted-foreground">{t("rangeNow", { range: o.reported_range ?? t("noRange") })}</p>
        </div>
      </div>
      {pc.change && (
        <p className="flex items-center gap-1.5 text-sm"><MoveRight className="size-4 text-muted-foreground" aria-hidden="true" />
          {t("change")} <strong className="tabular-nums">{fmtDelta(pc.change.delta, pc.change.unit)}{pc.change.percent?.value
            ? ` (${fmtDelta(pc.change.percent.value)}%)` : ""}</strong></p>
      )}
      <p className="text-sm text-muted-foreground">{t("arithmetic")}{unit !== o.unit ? ` ${t("shownIn", { unit: String(unit),
        value: fmtValue(o.value, o.comparator, o.unit) })}` : ""}</p>
    </div>
  )
}
