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
import { useTexts } from "@/i18n/page"
import { suspension } from "@/i18n/pages/suspension"
import type { User } from "@/lib/types"

type Names = Record<string, string>
export interface Entry { action: string; application: string; reason: string; actor_email: string | null; at: string }
export interface Suspension { suspended: boolean; applications: Record<string, boolean>
  names: Names; by_server_setting: boolean; history: Entry[] }
export interface Functions { environment: string; capabilities: { capability: string; name: string; all_passed: boolean; application?: string | null }[] }
const when = (at: string) => new Date(at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })

/** One change in two steps: what and why, then a confirmation that says what will happen. */
function Change({ action, targets, all }: { action: "suspend" | "resume"; targets: [string, string][]; all: string }) {
  const { t } = useTexts(suspension)
  const qc = useQueryClient()
  const off = action === "suspend"
  const [application, setApplication] = React.useState(off ? "both" : "")
  const [reason, setReason] = React.useState("")
  const [confirm, setConfirm] = React.useState(false)
  const [msg, setMsg] = React.useState<keyof typeof suspension.texts | "">("")
  const send = useMutation({
    mutationFn: () => api<Suspension>("POST", "/admin/service/suspension", { action, reason: reason.trim(), application }),
    onSuccess: (d) => { qc.setQueryData(["suspension"], d); setConfirm(false); setReason(""); setMsg(off ? "switchedOffDone" : "startedDone") },
    onError: () => setConfirm(false),
  })
  const step = React.useRef<HTMLParagraphElement>(null)
  React.useEffect(() => { if (confirm) step.current?.focus() }, [confirm])
  const name = application === "both" ? all : targets.find(([v]) => v === application)?.[1]
  return (
    <form className="flex flex-col gap-3" noValidate onSubmit={(e) => {
      e.preventDefault(); send.reset()
      const missing = !application ? "chooseApp" : reason.trim().length < 3 ? "giveReason" : ""
      setMsg(missing)
      if (!missing) setConfirm(true)
    }}>
      {confirm ? <>
        <p ref={step} tabIndex={-1} className="font-semibold">{t(off ? "confirmOff" : "confirmOn", { name: name ?? "" })}</p>
        <p className="text-sm">{t("reasonIs", { reason: reason.trim() })}</p>
        <p className="text-sm">{off ? t("offEffect") : t("onEffect")}</p>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant={off ? "destructive" : "default"} className="min-h-11" disabled={send.isPending}
            onClick={() => send.mutate()}>{off ? t("offNow") : t("onNow")}</Button>
          <Button type="button" variant="outline" className="min-h-11" onClick={() => setConfirm(false)}>{t("back")}</Button>
        </div>
      </> : <>
        <fieldset className="flex flex-col gap-1"><legend className="text-sm font-medium">{off ? t("whatOff") : t("whatOn")}</legend>
          <RadioGroup value={application} onValueChange={setApplication} className="flex flex-wrap gap-x-4">
            {targets.map(([v, l]) => <div key={v} className="flex min-h-11 items-center gap-2">
              <RadioGroupItem id={`${action}-${v}`} value={v} /><Label htmlFor={`${action}-${v}`} className="font-normal">{l}</Label></div>)}
          </RadioGroup></fieldset>
        <div className="grid gap-1"><Label htmlFor={`${action}-why`}>{t("reason")}</Label>
          <Textarea id={`${action}-why`} rows={2} maxLength={500} required value={reason} onChange={(e) => setReason(e.target.value)} /></div>
        <div><Button type="submit" variant={off ? "destructive" : "default"} className="min-h-11">{t("continue")}</Button></div>
      </>}
      <div aria-live="polite">{send.isError ? <p role="alert" className="text-sm text-status-critical">{(send.error as Error).message}</p>
        : msg && <p className="text-sm font-medium">{t(msg)}</p>}</div>
    </form>
  )
}

export function SuspensionView({ d, functions, admin }: { d: Suspension; functions?: Functions; admin: boolean }) {
  const { t } = useTexts(suspension)
  const apps = Object.keys(d.applications)
  const named = (a?: string | null) => (a && d.names[a]) || t("both")
  const targets = (list: string[]): [string, string][] => [...list.map((a): [string, string] => [a, named(a)]),
    ...(list.length > 1 ? [["both", t("both")] as [string, string]] : [])]
  const all = apps.length ? apps.map(named).reduce((first, second) => t("and", { first, second })) : ""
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
            <p className="mt-1 flex items-center gap-2 text-lg font-bold"><Icon className="size-5" aria-hidden="true" />{off ? t("switchedOff") : t("notSwitchedOff")}</p>
            {last && <p className="mt-1 text-sm break-words">{t(last.action === "suspended" ? "offBy" : "onBy",
              { who: last.actor_email ?? t("goneAccount"), when: when(last.at), reason: last.reason })}</p>}
          </Panel>)
      })}</div>
      {d.by_server_setting && <StatePanel state="locked" as="h2" title={t("byServer")}>{t("byServerText")}</StatePanel>}
      <Section title={t("switchOff")} id="off" description={t("switchOffText")}>
        <Panel><Change action="suspend" targets={targets(apps)} all={all} /></Panel></Section>
      {!!stopped.length && !d.by_server_setting && <Section title={t("startAgain")} id="resume" description={t("startAgainText")}>
        <Panel>{admin ? <Change key={stopped.join()} action="resume" targets={targets(stopped)} all={all} />
          : <p className="text-sm">{t("onlyAdmin")}</p>}</Panel></Section>}
      <Section title={t("functions")} id="functions" description={t("functionsText")}>
        {!functions ? <StatePanel state="loading" /> : <DataTable caption={t("functions")}
          head={[t("function"), t("application"), t("releaseGates"), t("stop")]} rows={functions.capabilities.map((c) => [c.name,
            named(c.application), c.all_passed ? t("allPassed") : t("notAllPassed"),
            paused(c.application) ? t("switchedOff") : t("notSwitchedOff")])} />}
      </Section>
      <Section title={t("history")} id="history" description={t("newest")}>
        {d.history.length ? <DataTable caption={t("historyCaption")} head={[t("when"), t("what"), t("application"), t("who"), t("why")]}
          rows={d.history.map((e) => [when(e.at), e.action === "suspended" ? t("switchedOff") : t("startedAgain"), named(e.application),
            e.actor_email ?? t("removed"), e.reason])} /> : <p className="text-sm">{t("nothingYet")}</p>}
      </Section>
    </div>
  )
}

export function SuspensionPage({ user }: { user: User }) {
  const { t } = useTexts(suspension)
  const staff = user.roles.some((r) => r === "clinician" || r === "admin")
  const q = useQuery({ queryKey: ["suspension"], enabled: staff, refetchInterval: 10_000,
    queryFn: () => api<Suspension>("GET", "/admin/service/suspension") })
  const functions = useQuery({ queryKey: ["release-status"], enabled: staff,
    queryFn: () => api<Functions>("GET", "/assurance/release-status") })
  return (
    <AppShell current="suspension" title={t("title")} user={user}>
      <Page>
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("pageText")} />
        <p role="note" className="rounded-xl border-2 border-emergency-strong bg-emergency-soft p-3 text-sm font-medium">{t("staysOn")}</p>
        {!staff ? <StatePanel state="locked" as="h2" title={t("forStaff")}>{t("noAccess")}</StatePanel>
          : q.isLoading ? <StatePanel state="loading" /> : q.isError ? <ErrorState error={q.error} what={t("whatState")} />
          : <SuspensionView d={q.data!} functions={functions.data} admin={user.roles.includes("admin")} />}
      </Page>
    </AppShell>
  )
}
