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
import { useTexts } from "@/i18n/page"
import { dataQuality } from "@/i18n/pages/dataQuality"

function Questions({ all }: { all: boolean }) {
  const { t } = useTexts(dataQuality)
  const sq = useQuery({ queryKey: ["dq", "summary"], queryFn: () => api<Summary>("GET", "/data-quality/summary") })
  const lab = sq.data?.laboratory
  const gq = useQuery({ queryKey: ["dq", "review"], enabled: lab?.status === "ok",
    queryFn: () => api<{ groups: Group[] }>("GET", "/data-quality/review") })
  if (sq.isLoading || gq.isLoading) return <Skeleton className="h-40" />
  if (sq.isError) return <ErrorState error={sq.error} what={t("summaryWhat")} />
  if (gq.isError) return <ErrorState error={gq.error} what={t("reviewWhat")} />
  const s = sq.data!
  const open = (gq.data?.groups ?? []).filter((g) => g.review_status !== "resolved")
  const { unconfirmed = 0, needing_correction = 0 } = s.laboratory
  const devices = s.vitals.unconfirmed_device_readings ?? 0
  const link = "font-medium text-primary underline"
  return (
    <div className="flex flex-col gap-3">
      {s.laboratory.status !== "ok" ? <Locked name={t("checkingName")} as="h2" reason={t("noPermission")}
        action={<a className={link} href="/my-data">{t("seeAllowed")}</a>} /> : <>
        <h2 className="text-lg font-semibold">{open.length === 0 ? t("noQuestion") : t(open.length > 1 ? "openMany" : "openOne", { count: open.length })}</h2>
        {!all && open.length > 0 && <ReviewGroup g={open[0]} />}
      </>}
      {(unconfirmed > 0 || needing_correction > 0 || devices > 0) && <Panel className="text-sm"><ul className="flex flex-col gap-2">
        {unconfirmed > 0 && <li>{t(unconfirmed > 1 ? "waitsMany" : "waitsOne", { count: unconfirmed })} <a className={link} href="/labs">{t("openReports")}</a></li>}
        {devices > 0 && <li>{t(devices > 1 ? "deviceMany" : "deviceOne", { count: devices })} <a className={link} href="/health-profile">{t("openProfile")}</a></li>}
        {needing_correction > 0 && <li>{t(needing_correction > 1 ? "checkMany" : "checkOne", { count: needing_correction })}</li>}
      </ul></Panel>}
      <p className="text-sm text-muted-foreground">{t("notScore")}</p>
    </div>
  )
}

export function DataQualityPage({ user }: { user: User }) {
  const { t } = useTexts(dataQuality)
  const [all, setAll] = React.useState(false)
  return (
    <AppShell current="data-quality" title={t("title")} user={user}>
      <Page wide>
        <PageHeader title={t("title")} description={t("intro")} />
        <Questions all={all} />
        <div><Button variant="outline" className="min-h-11 whitespace-normal" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? t("hideAll") : t("showAll")}</Button></div>
        {all && <DataQualityDashboard />}
      </Page>
    </AppShell>
  )
}
