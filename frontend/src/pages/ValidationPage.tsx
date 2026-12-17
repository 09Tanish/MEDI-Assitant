// Validation status (Phase 12 redesign of the 9B page). Public: measured values only, from /assurance/dashboard, with
// the engineering-versus-clinical distinction stated up front. Signed-in users can report a safety concern.
import * as React from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { ShieldCheck } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { ClaimsTable, DataTable, EmergencyTable, LabTable, StatusLevelsTable, human, type Dashboard } from "@/components/evidence"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import type { MediBotResponse, User } from "@/lib/types"

const sel = "min-h-11 w-full rounded-md border border-input bg-transparent px-3 text-sm"
const CATS = ["missed_emergency", "false_emergency", "incorrect_information", "lab_extraction_error", "privacy_concern",
  "security_concern", "usability", "other"]
const SEV = ["unsure", "no_harm", "potential_harm", "harm_occurred"]

function IncidentForm() {
  const [cat, setCat] = React.useState("")
  const [sev, setSev] = React.useState("")
  const [desc, setDesc] = React.useState("")
  const send = useMutation({
    mutationFn: () => api<{ note: string; emergency?: MediBotResponse }>("POST", "/assurance/incidents",
      { category: cat, reported_severity: sev, description: desc }),
    onSuccess: () => setDesc(""),
  })
  return (
    <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); send.mutate() }}>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="grid gap-1"><Label htmlFor="inc-cat">What kind of problem?</Label>
          <select id="inc-cat" required className={sel} value={cat} onChange={(e) => setCat(e.target.value)}>
            <option value="" disabled>Choose one</option>{CATS.map((c) => <option key={c} value={c}>{human(c)}</option>)}</select></div>
        <div className="grid gap-1"><Label htmlFor="inc-sev">Did anyone come to harm?</Label>
          <select id="inc-sev" required className={sel} value={sev} onChange={(e) => setSev(e.target.value)}>
            <option value="" disabled>Choose one</option>{SEV.map((c) => <option key={c} value={c}>{human(c)}</option>)}</select></div>
      </div>
      <div className="grid gap-1"><Label htmlFor="inc-desc">What happened? Please do not include names or contact details.</Label>
        <Textarea id="inc-desc" required rows={3} maxLength={4000} value={desc} onChange={(e) => setDesc(e.target.value)} /></div>
      <div><Button type="submit" className="min-h-11" disabled={send.isPending}>Send report</Button></div>
      <div aria-live="polite">
        {send.isError && <p role="alert" className="text-sm text-status-critical">{(send.error as Error).message}</p>}
        {send.data && <p className="text-sm">{send.data.note}</p>}
        {send.data?.emergency && <div role="alert" className="mt-2 rounded-xl border-2 border-emergency-strong bg-emergency-soft p-3">
          <p className="font-bold">{send.data.emergency.title || "Emergency"}</p><p>Call <a className="font-bold underline" href="tel:112">112</a> now.</p></div>}
      </div>
    </form>
  )
}

export function ValidationPage({ user }: { user: User | null }) {
  const q = useQuery({ queryKey: ["assurance-dashboard"], queryFn: () => api<Dashboard>("GET", "/assurance/dashboard") })
  const d = q.data
  return (
    <AppShell current="validation" title="Validation status" user={user}>
      <Page wide>
        <PageHeader eyebrow="Assurance" title="Validation status" description="What has been measured, on which test sets, and
          what has not. Engineering measurements are not clinical validation." />
        {q.isLoading ? <Skeleton className="h-96" /> : q.isError ? <ErrorState error={q.error} what="The validation dashboard" /> : d && <>
          <p role="note" className="rounded-xl border border-status-info/30 bg-status-info-soft p-3 text-sm">{d.disclaimer}</p>
          <Section title="Capability status" description="A capability is authorised only when all its release gates pass.">
            <StatusLevelsTable d={d} /></Section>
          <Section title="Emergency detection" description="Developer-authored and developer-labelled messages; not
            clinician-labelled. Post-fix runs are not independent."><EmergencyTable d={d} /></Section>
          <Section title="Claim verification"><ClaimsTable d={d} /></Section>
          <Section title="Lab extraction (synthetic challenge set)" description={d.lab_extraction.note}><LabTable d={d} /></Section>
          <Section title="Registers and reviews"><DataTable caption="Register counts" head={["Item", "Count"]} rows={[
            ["Claims in the register", String(d.claims.total)], ["Claims eligible for release", String(d.claims.eligible)],
            ["Hazards in the register", String(d.hazards.total)], ["Open hazards", String(d.hazards.open)],
            ["Incident reports", String(d.incidents.total)], ["Review decisions recorded", String(d.review.decisions_recorded)],
            ["Reviewer pairs with agreement measured", String(d.review.reviewer_pairs_measured)]]} /></Section>
        </>}
        <Section title="Report a safety concern" description="Reports are reviewed by the safety team. They are not monitored
          in real time: if anyone is in danger now, call 112.">
          <Panel>{user ? <IncidentForm /> : <p className="text-sm">Sign in to report a concern. <a className="font-medium text-primary
            underline" href="/overview">Sign in</a></p>}</Panel>
        </Section>
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground"><ShieldCheck className="size-3.5" aria-hidden="true" />
          Prefer the previous layout? <a className="underline" href="/classic/validation">Classic validation page</a></p>
      </Page>
    </AppShell>
  )
}
