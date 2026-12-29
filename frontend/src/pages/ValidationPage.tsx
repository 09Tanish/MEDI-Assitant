// Validation status (Phase 12 redesign of the 9B page). Public: measured values only, from /assurance/dashboard, with
// the engineering-versus-clinical distinction stated up front. Signed-in users can report a safety concern.
import * as React from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { ClaimsTable, DataTable, EmergencyTable, LabTable, NotProven, StatusLevelsTable, type Dashboard } from "@/components/evidence"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import { useTexts } from "@/i18n/page"
import { validation } from "@/i18n/pages/validation"
import type { SafetyResponse, User } from "@/lib/types"

const sel = "min-h-11 w-full rounded-md border border-input bg-transparent px-3 text-sm"
const CATS = ["missed_emergency", "false_emergency", "incorrect_information", "lab_extraction_error", "privacy_concern",
  "security_concern", "usability", "other"] as const
const SEV = ["unsure", "no_harm", "potential_harm", "harm_occurred"] as const

function IncidentForm() {
  const { t, rich } = useTexts(validation)
  const [cat, setCat] = React.useState("")
  const [sev, setSev] = React.useState("")
  const [desc, setDesc] = React.useState("")
  const send = useMutation({
    mutationFn: () => api<{ note: string; emergency?: SafetyResponse }>("POST", "/assurance/incidents",
      { category: cat, reported_severity: sev, description: desc }),
    onSuccess: () => setDesc(""),
  })
  return (
    <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); send.mutate() }}>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="grid gap-1"><Label htmlFor="inc-cat">{t("kind")}</Label>
          <select id="inc-cat" required className={sel} value={cat} onChange={(e) => setCat(e.target.value)}>
            <option value="" disabled>{t("chooseOne")}</option>{CATS.map((c) => <option key={c} value={c}>{t(`cat_${c}`)}</option>)}</select></div>
        <div className="grid gap-1"><Label htmlFor="inc-sev">{t("harm")}</Label>
          <select id="inc-sev" required className={sel} value={sev} onChange={(e) => setSev(e.target.value)}>
            <option value="" disabled>{t("chooseOne")}</option>{SEV.map((c) => <option key={c} value={c}>{t(`sev_${c}`)}</option>)}</select></div>
      </div>
      <div className="grid gap-1"><Label htmlFor="inc-desc">{t("whatHappened")}</Label>
        <Textarea id="inc-desc" required rows={3} maxLength={4000} value={desc} onChange={(e) => setDesc(e.target.value)} /></div>
      <div><Button type="submit" className="min-h-11" disabled={send.isPending}>{t("send")}</Button></div>
      <div aria-live="polite">
        {send.isError && <p role="alert" className="text-sm text-status-critical">{(send.error as Error).message}</p>}
        {send.data && <p className="text-sm">{send.data.note}</p>}
        {send.data?.emergency && <div role="alert" className="mt-2 rounded-xl border-2 border-emergency-strong bg-emergency-soft p-3">
          <p className="font-bold">{send.data.emergency.title || t("emergency")}</p><p>{rich("callNow", { number: <a className="font-bold underline" href="tel:112">112</a> })}</p></div>}
      </div>
    </form>
  )
}

export function ValidationPage({ user }: { user: User | null }) {
  const { t } = useTexts(validation)
  const q = useQuery({ queryKey: ["assurance-dashboard"], queryFn: () => api<Dashboard>("GET", "/assurance/dashboard") })
  const d = q.data
  return (
    <AppShell current="validation" title={t("title")} user={user}>
      <Page wide>
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("pageText")} />
        {q.isLoading ? <Skeleton className="h-96" /> : q.isError ? <ErrorState error={q.error} what={t("whatDashboard")} /> : d && <>
          <NotProven><p>{t("notProven")}</p><p>{d.disclaimer}</p></NotProven>
          <Section title={t("capability")} description={t("capabilityText")}>
            <StatusLevelsTable d={d} /></Section>
          <Section title={t("detection")} description={t("detectionText")}><EmergencyTable d={d} /></Section>
          <Section title={t("claims")}><ClaimsTable d={d} /></Section>
          <Section title={t("lab")} description={d.lab_extraction.note}><LabTable d={d} /></Section>
          <Section title={t("registers")}><DataTable caption={t("registerCaption")} head={[t("item"), t("count")]} rows={[
            [t("claimsTotal"), String(d.claims.total)], [t("claimsEligible"), String(d.claims.eligible)],
            [t("hazards"), String(d.hazards.total)], [t("openHazards"), String(d.hazards.open)],
            [t("incidents"), String(d.incidents.total)], [t("decisions"), String(d.review.decisions_recorded)],
            [t("pairs"), String(d.review.reviewer_pairs_measured)]]} /></Section>
        </>}
        <Section title={t("concern")} description={t("concernText")}>
          <Panel>{user ? <IncidentForm /> : <p className="text-sm">{t("signInToReport")} <a className="font-medium text-primary
            underline" href="/overview">{t("signIn")}</a></p>}</Panel>
        </Section>
      </Page>
    </AppShell>
  )
}
