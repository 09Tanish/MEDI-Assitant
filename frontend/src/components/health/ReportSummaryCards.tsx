// Headline counts of one confirmed report (Phase 12, §12). Every number is a count from the server summary.
import { AlertOctagon, CircleHelp, FlaskConical, ListChecks, Scale } from "lucide-react"
import { useTexts } from "@/i18n/page"
import { healthCharts } from "@/i18n/pages/healthCharts"
import type { ReportSummary } from "@/lib/health"
import { cn } from "@/lib/utils"

function Tile({ label, value, sub, icon: Icon, tone }: {
  label: string; value: number | string; sub: string; icon: typeof FlaskConical; tone?: string
}) {
  return (
    <div className="flex min-w-0 flex-col gap-1 rounded-xl border bg-card p-4">
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <span className={cn("flex size-8 items-center justify-center rounded-lg bg-brand-lavender text-primary", tone)}>
          <Icon className="size-4" aria-hidden="true" /></span>{label}
      </div>
      <p className="text-3xl font-bold tracking-tight tabular-nums">{value}</p>
      <p className="text-xs text-muted-foreground">{sub}</p>
    </div>
  )
}

export function ReportSummaryCards({ s }: { s: ReportSummary }) {
  const { t } = useTexts(healthCharts)
  const n = s.totals
  const outside = n.above + n.below + n.outside_expected
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" role="list" aria-label={t("reportCounts")}>
      <div role="listitem"><Tile label={t("confirmedTile")} value={n.observations} icon={FlaskConical}
        sub={s.repeated_tests.length ? t("repeated", { tests: s.repeated_tests.join(", ") }) : t("countedOnce")} />
      </div>
      <div role="listitem"><Tile label={t("comparedTile")} value={t("comparedValue", { compared: n.compared, total: n.observations })}
        icon={Scale} sub={t("comparedSub", { within: n.within, outside })} /></div>
      <div role="listitem"><Tile label={t("outsideTile")} value={outside} icon={ListChecks}
        sub={t(n.outside_expected ? "outsideSubDiffer" : "outsideSub", { above: n.above, below: n.below, differ: n.outside_expected })} />
      </div>
      <div role="listitem">{s.lab_critical.length > 0
        ? <Tile label={t("criticalTile")} value={s.lab_critical.length} icon={AlertOctagon}
          tone="bg-status-critical-soft text-status-critical" sub={t("criticalSub")} />
        : <Tile label={t("unavailableTile")} value={n.unavailable} icon={CircleHelp}
          sub={n.unavailable ? t("seeMissing") : t("allUsable")} />}
      </div>
    </div>
  )
}
