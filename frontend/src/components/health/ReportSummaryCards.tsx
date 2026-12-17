// Headline counts of one confirmed report (Phase 12, §12). Every number is a count from the server summary.
import { AlertOctagon, CircleHelp, FlaskConical, ListChecks, Scale } from "lucide-react"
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
  const t = s.totals
  const outside = t.above + t.below + t.outside_expected
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" role="list" aria-label="Report counts">
      <div role="listitem"><Tile label="Results confirmed" value={t.observations} icon={FlaskConical}
        sub={s.repeated_tests.length ? `Includes repeated tests: ${s.repeated_tests.join(", ")}` : "Each result counted once"} />
      </div>
      <div role="listitem"><Tile label="Compared with a printed range" value={`${t.compared} of ${t.observations}`}
        icon={Scale} sub={`${t.within} within · ${outside} outside`} /></div>
      <div role="listitem"><Tile label="Outside the printed range" value={outside} icon={ListChecks}
        sub={`${t.above} above · ${t.below} below${t.outside_expected ? ` · ${t.outside_expected} differ` : ""}`} />
      </div>
      <div role="listitem">{s.lab_critical.length > 0
        ? <Tile label="Marked critical by the lab" value={s.lab_critical.length} icon={AlertOctagon}
          tone="bg-status-critical-soft text-status-critical" sub="Contact your doctor or the laboratory promptly" />
        : <Tile label="Comparison unavailable" value={t.unavailable} icon={CircleHelp}
          sub={t.unavailable ? "See “What is missing”" : "Every result had a usable printed range"} />}
      </div>
    </div>
  )
}
