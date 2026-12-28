// Data Quality (Phase 20; first view since UX-02): how many questions about your own records are open, the first one
// ready to answer, and all tables on request. It is about the records, never about health.
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel } from "@/components/page"
import { DataQualityDashboard, ReviewGroup, type Group, type Summary } from "@/components/DataQuality"
import { Locked } from "@/components/health/Locked"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"

function Questions({ all }: { all: boolean }) {
  const sq = useQuery({ queryKey: ["dq", "summary"], queryFn: () => api<Summary>("GET", "/data-quality/summary") })
  const lab = sq.data?.laboratory
  const gq = useQuery({ queryKey: ["dq", "review"], enabled: lab?.status === "ok",
    queryFn: () => api<{ groups: Group[] }>("GET", "/data-quality/review") })
  if (sq.isLoading || gq.isLoading) return <Skeleton className="h-40" />
  if (sq.isError) return <ErrorState error={sq.error} what="Your data-quality summary" />
  if (gq.isError) return <ErrorState error={gq.error} what="The review list" />
  const s = sq.data!
  const open = (gq.data?.groups ?? []).filter((g) => g.review_status !== "resolved")
  const { unconfirmed = 0, needing_correction = 0 } = s.laboratory
  const devices = s.vitals.unconfirmed_device_readings ?? 0
  const link = "font-medium text-primary underline"
  return (
    <div className="flex flex-col gap-3">
      {s.laboratory.status !== "ok" ? <Locked name="Checking of lab records" as="h2" reason="You have not given the permission it needs."
        action={<a className={link} href="/my-data">See what you allow</a>} /> : <>
        <h2 className="text-lg font-semibold">{open.length === 0 ? "No open question to answer here" : `${open.length} open question${open.length > 1 ? "s" : ""}`}</h2>
        {!all && open.length > 0 && <ReviewGroup g={open[0]} />}
      </>}
      {(unconfirmed > 0 || needing_correction > 0 || devices > 0) && <Panel className="text-sm"><ul className="flex flex-col gap-2">
        {unconfirmed > 0 && <li>{unconfirmed} result{unconfirmed > 1 ? "s wait" : " waits"} for your confirmation. <a className={link} href="/labs">Open My Reports</a></li>}
        {devices > 0 && <li>{devices} device reading{devices > 1 ? "s wait" : " waits"} for your confirmation. <a className={link} href="/health-profile">Open Health Profile</a></li>}
        {needing_correction > 0 && <li>{needing_correction} confirmed result{needing_correction > 1 ? "s need" : " needs"} a check. You can correct {needing_correction > 1 ? "them" : "it"} under all records.</li>}
      </ul></Panel>}
      <p className="text-sm text-muted-foreground">This is not a health score. It describes your records, not your health.</p>
    </div>
  )
}

export function DataQualityPage({ user }: { user: User }) {
  const [all, setAll] = React.useState(false)
  return (
    <AppShell current="data-quality" title="Data Quality" user={user}>
      <Page wide>
        <PageHeader title="Data Quality" description="Questions about your own records: possible duplicates, conflicting values and results that need a check." />
        <Questions all={all} />
        <div><Button variant="outline" className="min-h-11 whitespace-normal" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? "Hide all records and tables" : "Show all records and tables"}</Button></div>
        {all && <DataQualityDashboard />}
      </Page>
    </AppShell>
  )
}
