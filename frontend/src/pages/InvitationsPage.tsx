// Pilot invitations (UX-10): how many codes are used, open and revoked, without names; a code can be made (shown once)
// or revoked. The server decides who may do what and whether a pilot runs at all.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { PAGE_SIZE, Pager } from "@/components/evidence"
import { StatePanel } from "@/components/health"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"

export interface Pilot { mode: string; invitations: { open: number; used: number; revoked: number }
  participants: { enrolled: number; withdrawn: number; excluded: number } }
export interface Invitation { id: string; study_number: string; state: string; created_at: string; expires_at: string }
const day = (at: string) => new Date(at).toLocaleDateString("en-IN", { dateStyle: "medium" })
const human = (s: string) => s.replace(/^./, (c) => c.toUpperCase())

function MakeCode({ onDone }: { onDone: () => void }) {
  const [email, setEmail] = React.useState("")
  const [screened, setScreened] = React.useState(false)
  const make = useMutation({
    mutationFn: () => api<{ invitation: { code: string; study_number: string; expires_at: string } }>("POST", "/admin/pilot/invitations",
      { email, screened }),
    onSuccess: () => { setEmail(""); setScreened(false); onDone() },
    gcTime: 0,          // the code is not kept after the page is left
  })
  if (make.data) return (
    <div className="flex flex-col gap-2" role="status">
      <p className="font-semibold">Copy the code now. It is not shown again.</p>
      <p className="rounded-lg border bg-muted p-3 font-mono text-base break-all select-all">{make.data.invitation.code}</p>
      <p className="text-sm">Study number {make.data.invitation.study_number}, valid until {day(make.data.invitation.expires_at)}.</p>
      <div><Button variant="outline" className="min-h-11" onClick={() => make.reset()}>I have copied it</Button></div>
    </div>
  )
  return (
    <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); make.mutate() }}>
      <div className="grid gap-1"><Label htmlFor="inv-email">Test address of the invented person</Label>
        <Input id="inv-email" type="email" required autoComplete="off" className="min-h-11 max-w-md" value={email}
          onChange={(e) => setEmail(e.target.value)} /></div>
      <div className="flex items-start gap-2"><Checkbox id="inv-screened" className="mt-0.5 size-5" checked={screened}
        onCheckedChange={(v) => setScreened(v === true)} /><Label htmlFor="inv-screened" className="font-normal">Trained study staff
        asked the clinical screening questions in person, and the person can take part.</Label></div>
      {make.isError && <p role="alert" className="text-sm text-status-critical">{(make.error as Error).message}</p>}
      <div><Button type="submit" className="min-h-11" disabled={make.isPending}>Make a code</Button></div>
    </form>
  )
}

function Codes({ rows, onDone }: { rows: Invitation[]; onDone: () => void }) {
  const [asked, setAsked] = React.useState<string | null>(null)
  const revoke = useMutation({
    mutationFn: (id: string) => api("POST", `/admin/pilot/invitations/${encodeURIComponent(id)}/revoke`),
    onSuccess: () => { setAsked(null); onDone() },
  })
  if (!rows.length) return <p className="text-sm">No code has been made.</p>
  return (
    <div className="flex flex-col gap-2">
      {revoke.isError && <p role="alert" className="text-sm text-status-critical">{(revoke.error as Error).message}</p>}
      <ul className="flex flex-col divide-y rounded-xl border">{rows.map((r) => (
        <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
          <div className="min-w-0"><p className="font-medium break-all">{r.study_number} · {human(r.state)}</p>
            <p className="text-muted-foreground">Made {day(r.created_at)}, valid until {day(r.expires_at)}</p></div>
          {r.state === "open" && (asked === r.id ? <div className="flex flex-wrap gap-2">
            <Button variant="destructive" className="min-h-11" disabled={revoke.isPending} onClick={() => revoke.mutate(r.id)}>Revoke for good: {r.study_number}</Button>
            <Button variant="outline" className="min-h-11" onClick={() => setAsked(null)}>Keep</Button></div>
            : <Button variant="outline" className="min-h-11" onClick={() => setAsked(r.id)}>Revoke<span className="sr-only">: {r.study_number}</span></Button>)}
        </li>))}</ul>
    </div>
  )
}

function Invitations({ clinician }: { clinician: boolean }) {
  const qc = useQueryClient()
  const [page, setPage] = React.useState(1)
  const pilot = useQuery({ queryKey: ["pilot", "overview"], queryFn: () => api<Pilot>("GET", "/admin/pilot") })
  const list = useQuery({ queryKey: ["pilot", "codes", page], queryFn: () =>
    api<{ invitations: Invitation[]; total?: number }>("GET", `/admin/pilot/invitations?page=${page}&per_page=${PAGE_SIZE}`) })
  const again = () => qc.invalidateQueries({ queryKey: ["pilot"] })
  if (pilot.isError) return <ErrorState error={pilot.error} what="The invitations" />
  if (!pilot.data) return <StatePanel state="loading" />
  const { mode, invitations: n, participants: p } = pilot.data
  return (
    <div className="flex flex-col gap-6">
      <dl className="grid grid-cols-3 gap-3">{([["Open", n.open], ["Used", n.used], ["Revoked", n.revoked]] as const).map(([k, v]) => (
        <Panel key={k}><dt className="text-sm text-muted-foreground">{k}</dt><dd className="text-2xl font-bold tabular-nums">{v}</dd></Panel>))}</dl>
      <p className="text-sm">Participants: {p.enrolled} enrolled, {p.withdrawn} withdrawn, {p.excluded} excluded.</p>
      <Section title="Make a code" id="make">
        {mode === "off" ? <StatePanel state="locked" title="No pilot is running">Codes can be made only while a pilot with invented people runs.</StatePanel>
          : !clinician ? <p className="text-sm">Only a clinician can make a code.</p> : <Panel><MakeCode onDone={again} /></Panel>}
      </Section>
      <Section title="Codes" id="codes" description="By study number. No name or address is shown.">
        {list.isError ? <ErrorState error={list.error} what="The codes" /> : !list.data ? <StatePanel state="loading" /> : <>
          <Codes rows={list.data.invitations} onDone={again} />
          <Pager page={page} size={PAGE_SIZE} total={list.data.total ?? 0} onPage={setPage} what="codes" /></>}
      </Section>
    </div>
  )
}

export function InvitationsPage({ user }: { user: User }) {
  const staff = user.roles.some((r) => r === "clinician" || r === "admin")
  return (
    <AppShell current="invitations" title="Invitations" user={user}>
      <Page>
        <PageHeader eyebrow="Clinical assurance" title="Pilot invitations" description="Codes for a pilot with invented people.
          No pilot with real people can be run." />
        {!staff ? <StatePanel state="locked" as="h2" title="For clinicians and administrators">Your account does not have access to this page.</StatePanel>
          : <Invitations clinician={user.roles.includes("clinician")} />}
      </Page>
    </AppShell>
  )
}
