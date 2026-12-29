// Which confirmed results a tool could read (Phase 22, UX-09). Counts and reasons from the Phase 20 readiness service.
// This is about the records, never about health, so it is words and numbers: no gauge, percentage or colour scale.
import { useQuery } from "@tanstack/react-query"
import { ErrorState, Panel } from "@/components/page"
import { Skeleton } from "@/components/ui/skeleton"
import { useTexts } from "@/i18n/page"
import { readiness } from "@/i18n/pages/readiness"
import { api } from "@/lib/api"

export interface DqSummary {
  laboratory: { status: string; confirmed?: number; unconfirmed?: number; needing_correction?: number
    readiness?: Record<string, { considered: number; eligible: number; excluded_by_reason: Record<string, number> }> }
}
export const useDqSummary = (enabled = true) => useQuery({ queryKey: ["dq", "summary"], enabled,
  queryFn: ({ signal }) => api<DqSummary>("GET", "/data-quality/summary", undefined, signal) })

export function InputReadiness({ op, tool }: { op: "vital_score" | "health_risk" | "preventive_programs"; tool: string }) {
  const { t, rich } = useTexts(readiness)
  const q = useDqSummary()
  if (q.isLoading) return <Skeleton className="h-28" />
  if (q.isError) return <ErrorState error={q.error} what={t("errorWhat")} />
  const lab = q.data!.laboratory
  const r = lab.readiness?.[op]
  return (
    <Panel className="flex flex-col gap-2 text-sm">
      <h2 className="font-semibold">{t("heading", { tool })}</h2>
      {!r ? <p className="text-muted-foreground">{t("unavailable")}</p> : <>
        <p>{rich("complete", { count: <strong className="tabular-nums">{t("ofCount", { eligible: r.eligible, considered: r.considered })}</strong> })}
          {lab.unconfirmed ? ` ${t("unconfirmed", { count: lab.unconfirmed })}` : ""}</p>
        {Object.keys(r.excluded_by_reason).length > 0 && (
          <ul className="list-disc pl-5 text-muted-foreground">{Object.entries(r.excluded_by_reason).map(([k, n]) =>
            <li key={k}>{n}: {k.replace(/_/g, " ")}</li>)}</ul>)}
      </>}
      <p className="text-sm text-muted-foreground">{rich("describes", { tool, link: <a className="underline" href="/data-quality">{t("link")}</a> })}</p>
    </Panel>
  )
}
