// A dashboard tile for one area of the person's record (Phase 12). Shows recorded facts or an explicit
// unavailable/missing state; never a score or an assessment.
import { ArrowRight, type LucideIcon } from "lucide-react"
import { cn } from "@/lib/utils"

export function HealthCategoryCard({ title, icon: Icon, href, value, detail, state = "recorded", footnote, children }: {
  title: string; icon: LucideIcon; href?: string; value?: React.ReactNode; detail?: React.ReactNode
  state?: "recorded" | "missing" | "unavailable" | "locked"; footnote?: React.ReactNode; children?: React.ReactNode
}) {
  const body = (
    <>
      <div className="flex items-center gap-3">
        <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-xl",
          state === "recorded" ? "bg-brand-lavender text-primary" : "bg-status-missing-soft text-status-missing")}>
          <Icon className="size-5" aria-hidden="true" /></span>
        <h3 className="min-w-0 flex-1 font-semibold">{title}</h3>
        {href && <ArrowRight className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />}
      </div>
      {value != null && <div className="text-2xl font-bold tracking-tight tabular-nums">{value}</div>}
      {detail && <div className="text-sm text-muted-foreground">{detail}</div>}
      {children}
      {footnote && <div className="mt-auto text-xs text-muted-foreground">{footnote}</div>}
    </>
  )
  const cls = "flex h-full min-w-0 flex-col gap-2 rounded-2xl border bg-card p-4 transition-colors"
  return href ? <a href={href} className={cn(cls, "hover:border-primary/50")}>{body}</a> : <div className={cls}>{body}</div>
}
