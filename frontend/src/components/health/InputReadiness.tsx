// Which confirmed results a tool could read (Phase 22, UX-09). Counts and reasons from the Phase 20 readiness service.
// This is about the records, never about health, so it is words and numbers: no gauge, percentage or colour scale.
import { useQuery } from "@tanstack/react-query"
import { ErrorState, Panel } from "@/components/page"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"

export interface DqSummary {
  laboratory: { status: string; confirmed?: number; unconfirmed?: number; needing_correction?: number
    readiness?: Record<string, { considered: number; eligible: number; excluded_by_reason: Record<string, number> }> }
}
export const useDqSummary = (enabled = true) => useQuery({ queryKey: ["dq", "summary"], enabled,
  queryFn: ({ signal }) => api<DqSummary>("GET", "/data-quality/summary", undefined, signal) })

export function InputReadiness({ op, tool }: { op: "vital_score" | "health_risk" | "preventive_programs"; tool: string }) {
  const q = useDqSummary()
  if (q.isLoading) return <Skeleton className="h-28" />
  if (q.isError) return <ErrorState error={q.error} what="Your data readiness" />
  const lab = q.data!.laboratory
  const r = lab.readiness?.[op]
  return (
    <Panel className="flex flex-col gap-2 text-sm">
      <h2 className="font-semibold">Your information for {tool}</h2>
      {!r ? <p className="text-muted-foreground">Laboratory results are not available to check.</p> : <>
        <p><strong className="tabular-nums">{r.eligible} of {r.considered}</strong> confirmed results are complete enough to be read by
          an approved method.{lab.unconfirmed ? ` ${lab.unconfirmed} more still need your confirmation.` : ""}</p>
        {Object.keys(r.excluded_by_reason).length > 0 && (
          <ul className="list-disc pl-5 text-muted-foreground">{Object.entries(r.excluded_by_reason).map(([k, n]) =>
            <li key={k}>{n}: {k.replace(/_/g, " ")}</li>)}</ul>)}
      </>}
      <p className="text-xs text-muted-foreground">This describes your records, not your health. Having enough information does not
        make {tool} available: a clinician must approve the method first. <a className="underline" href="/data-quality">Check
        or correct your records</a></p>
    </Panel>
  )
}
