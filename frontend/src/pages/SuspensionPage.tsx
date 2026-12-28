// The emergency stop (UX-10): the state per application, switching off and starting again, each in two steps with a
// reason, and who did what, when and why. Every rule (roles, the second administrator, release gates) is the server's.
// A staff page of the common server, so it names both applications, with the names the server sends.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CirclePause, CirclePlay } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { DataTable } from "@/components/evidence"
import { StatePanel } from "@/components/health"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"

type Names = Record<string, string>
export interface Entry { action: string; application: string; reason: string; actor_email: string | null; at: string }
export interface Suspension { suspended: boolean; applications: Record<string, boolean>
  names: Names; by_server_setting: boolean; history: Entry[] }
export interface Functions { environment: string; capabilities: { capability: string; name: string; all_passed: boolean; application?: string | null }[] }
const when = (at: string) => new Date(at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })

/** One change in two steps: what and why, then a confirmation that says what will happen. */
function Change({ action, targets, all }: { action: "suspend" | "resume"; targets: [string, string][]; all: string }) {
  const qc = useQueryClient()
  const off = action === "suspend"
  const [application, setApplication] = React.useState(off ? "both" : "")
  const [reason, setReason] = React.useState("")
  const [confirm, setConfirm] = React.useState(false)
  const [msg, setMsg] = React.useState("")
  const send = useMutation({
    mutationFn: () => api<Suspension>("POST", "/admin/service/suspension", { action, reason: reason.trim(), application }),
    onSuccess: (d) => { qc.setQueryData(["suspension"], d); setConfirm(false); setReason(""); setMsg(off ? "Switched off." : "Started again.") },
    onError: () => setConfirm(false),
  })
  const step = React.useRef<HTMLParagraphElement>(null)
  React.useEffect(() => { if (confirm) step.current?.focus() }, [confirm])
  const name = application === "both" ? all : targets.find(([v]) => v === application)?.[1]
  return (
    <form className="flex flex-col gap-3" noValidate onSubmit={(e) => {
      e.preventDefault(); send.reset()
      const missing = !application ? "Choose an application." : reason.trim().length < 3 ? "Give a reason." : ""
      setMsg(missing)
      if (!missing) setConfirm(true)
    }}>
      {confirm ? <>
        <p ref={step} tabIndex={-1} className="font-semibold">{off ? `Switch off ${name} now?` : `Start ${name} again now?`}</p>
        <p className="text-sm">Reason: {reason.trim()}</p>
        <p className="text-sm">{off ? "Reading reports, tracking, scores, conversations and medical texts stop for everybody. Emergency help stays on, and people keep their records."
          : "The release gates stay as they are. Starting again releases nothing."}</p>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant={off ? "destructive" : "default"} className="min-h-11" disabled={send.isPending}
            onClick={() => send.mutate()}>{off ? "Switch off now" : "Start again now"}</Button>
          <Button type="button" variant="outline" className="min-h-11" onClick={() => setConfirm(false)}>Back</Button>
        </div>
      </> : <>
        <fieldset className="flex flex-col gap-1"><legend className="text-sm font-medium">{off ? "What to switch off" : "What to start again"}</legend>
          <RadioGroup value={application} onValueChange={setApplication} className="flex flex-wrap gap-x-4">
            {targets.map(([v, l]) => <div key={v} className="flex min-h-11 items-center gap-2">
              <RadioGroupItem id={`${action}-${v}`} value={v} /><Label htmlFor={`${action}-${v}`} className="font-normal">{l}</Label></div>)}
          </RadioGroup></fieldset>
        <div className="grid gap-1"><Label htmlFor={`${action}-why`}>Reason</Label>
          <Textarea id={`${action}-why`} rows={2} maxLength={500} required value={reason} onChange={(e) => setReason(e.target.value)} /></div>
        <div><Button type="submit" variant={off ? "destructive" : "default"} className="min-h-11">Continue</Button></div>
      </>}
      <div aria-live="polite">{send.isError ? <p role="alert" className="text-sm text-status-critical">{(send.error as Error).message}</p>
        : msg && <p className="text-sm font-medium">{msg}</p>}</div>
    </form>
  )
}

export function SuspensionView({ d, functions, admin }: { d: Suspension; functions?: Functions; admin: boolean }) {
  const apps = Object.keys(d.applications)
  const named = (a?: string | null) => (a && d.names[a]) || "Both"
  const targets = (list: string[]): [string, string][] => [...list.map((a): [string, string] => [a, named(a)]),
    ...(list.length > 1 ? [["both", "Both"] as [string, string]] : [])]
  const all = apps.map(named).join(" and ")
  const stopped = apps.filter((a) => d.applications[a])
  const paused = (a?: string | null) => (a && a in d.applications ? d.applications[a] : d.suspended)
  return (
    <div className="flex flex-col gap-8">
      <div className="grid gap-3 sm:grid-cols-2">{apps.map((a) => {
        const off = d.applications[a], Icon = off ? CirclePause : CirclePlay
        const last = d.history.find((e) => e.application === a || e.application === "both")
        return (
          <Panel key={a} className={off ? "border-2 border-border-strong" : ""}>
            <h2 className="font-semibold">{named(a)}</h2>
            <p className="mt-1 flex items-center gap-2 text-lg font-bold"><Icon className="size-5" aria-hidden="true" />{off ? "Switched off" : "Not switched off"}</p>
            {last && <p className="mt-1 text-sm break-words">{last.action === "suspended" ? "Switched off" : "Started again"} by {
              last.actor_email ?? "an account that no longer exists"}, {when(last.at)}. Reason: {last.reason}</p>}
          </Panel>)
      })}</div>
      {d.by_server_setting && <StatePanel state="locked" as="h2" title="Stopped by the server setting">This page cannot start the
        service: whoever runs the server has to remove the setting.</StatePanel>}
      <Section title="Switch off" id="off" description="Any administrator or clinician can do this, at once.">
        <Panel><Change action="suspend" targets={targets(apps)} all={all} /></Panel></Section>
      {!!stopped.length && !d.by_server_setting && <Section title="Start again" id="resume" description="An administrator who did
        not switch it off has to start it. The release gates stay as they are.">
        <Panel>{admin ? <Change key={stopped.join()} action="resume" targets={targets(stopped)} all={all} />
          : <p className="text-sm">Only an administrator can start the service again.</p>}</Panel></Section>}
      <Section title="Functions and their release" id="functions" description="A release is recorded at the release gates, never here.">
        {!functions ? <StatePanel state="loading" /> : <DataTable caption="Functions and their release"
          head={["Function", "Application", "Release gates", "Stop"]} rows={functions.capabilities.map((c) => [c.name,
            named(c.application), c.all_passed ? "All passed" : "Not all passed: closed in production",
            paused(c.application) ? "Switched off" : "Not switched off"])} />}
      </Section>
      <Section title="History" id="history" description="The newest entries.">
        {d.history.length ? <DataTable caption="History of switching off and starting again" head={["When", "What", "Application", "Who", "Why"]}
          rows={d.history.map((e) => [when(e.at), e.action === "suspended" ? "Switched off" : "Started again", named(e.application),
            e.actor_email ?? "Account removed", e.reason])} /> : <p className="text-sm">Nothing has been switched off so far.</p>}
      </Section>
    </div>
  )
}

export function SuspensionPage({ user }: { user: User }) {
  const staff = user.roles.some((r) => r === "clinician" || r === "admin")
  const q = useQuery({ queryKey: ["suspension"], enabled: staff, refetchInterval: 10_000,
    queryFn: () => api<Suspension>("GET", "/admin/service/suspension") })
  const functions = useQuery({ queryKey: ["release-status"], enabled: staff,
    queryFn: () => api<Functions>("GET", "/assurance/release-status") })
  return (
    <AppShell current="suspension" title="Emergency stop" user={user}>
      <Page>
        <PageHeader eyebrow="Clinical assurance" title="Emergency stop" description="Switch the service off for safety, and start it again." />
        <p role="note" className="rounded-xl border-2 border-emergency-strong bg-emergency-soft p-3 text-sm font-medium">Emergency help
          stays on when the service is switched off: emergencies are still recognised, and 112 and Tele-MANAS 14416 stay visible.</p>
        {!staff ? <StatePanel state="locked" as="h2" title="For clinicians and administrators">Your account does not have access to this page.</StatePanel>
          : q.isLoading ? <StatePanel state="loading" /> : q.isError ? <ErrorState error={q.error} what="The state of the service" />
          : <SuspensionView d={q.data!} functions={functions.data} admin={user.roles.includes("admin")} />}
      </Page>
    </AppShell>
  )
}
