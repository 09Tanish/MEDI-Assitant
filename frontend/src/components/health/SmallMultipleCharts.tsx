// One small dot plot per test with confirmed results (Phase 12, "My Trends"). Each series is the server's trend
// for that test; nothing is combined across tests or units.
import { useQueries } from "@tanstack/react-query"
import { ArrowRight } from "lucide-react"
import { Skeleton } from "@/components/ui/skeleton"
import { useTexts } from "@/i18n/page"
import { healthCharts } from "@/i18n/pages/healthCharts"
import { api } from "@/lib/api"
import type { Trend } from "@/lib/health"
import { BiomarkerSparkline } from "./BiomarkerSparkline"
import { fmtDate, fmtDelta } from "./status"

export function SmallMultipleCharts({ tests, onSelect }: { tests: { test_id: string; test_name: string; results: number }[]
  onSelect?: (testId: string) => void }) {
  const { t } = useTexts(healthCharts)
  const qs = useQueries({ queries: tests.map((x) => ({ queryKey: ["lab-trend", x.test_id],
    queryFn: () => api<Trend>("GET", `/labs/trends/${encodeURIComponent(x.test_id)}`) })) })
  return (
    <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label={t("testsLabel")}>
      {tests.map((x, i) => {
        const tr = qs[i].data
        const plotted = tr?.points.filter((p) => p.plotted) ?? []
        const last = plotted[plotted.length - 1]
        return (
          <li key={x.test_id}>
            <button type="button" onClick={() => onSelect?.(x.test_id)}
              className="flex w-full min-w-0 flex-col gap-2 rounded-xl border bg-card p-4 text-left transition-colors
                hover:border-primary/50 focus-visible:border-primary">
              <span className="flex items-start justify-between gap-2">
                <span className="font-semibold">{x.test_name}</span>
                <ArrowRight className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
              </span>
              {!tr ? <Skeleton className="h-8" /> : (
                <span className="flex items-end justify-between gap-3">
                  <BiomarkerSparkline points={tr.points} unit={tr.plot_unit} label={x.test_name} />
                  <span className="text-right">
                    <span className="block text-lg font-semibold tabular-nums">{last ? `${last.plot_value}` : "—"}
                      <span className="ml-1 text-xs font-normal text-muted-foreground">{tr.plot_unit}</span></span>
                    <span className="block text-xs text-muted-foreground">{last ? fmtDate(last.sample_date) : t("notPlottable")}</span>
                  </span>
                </span>
              )}
              <span className="text-xs text-muted-foreground">{t(x.results > 1 ? "confirmedMany" : "confirmedOne", { count: x.results })}
                {last?.change_from_previous ? ` ${t("lastChange", { change: fmtDelta(last.change_from_previous.delta, last.change_from_previous.unit) })}` : ""}
                {tr && tr.excluded_count ? ` ${t("notPlottedCount", { count: tr.excluded_count })}` : ""}</span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
