// My Data (UX-02): what you have allowed, a copy of everything, and deleting the account, usable without help. The rules
// are the server's: the same consent, export and deletion routes as before; this page decides nothing. Nothing is
// preselected, and withdrawing and deleting each take a second step.
import * as React from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { CircleCheck, CircleDashed, Download } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section, type Purpose as BasePurpose } from "@/components/page"
import { fmtDate } from "@/components/health/status"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { api, resetCsrf } from "@/lib/api"
import type { User } from "@/lib/types"

export const DELETE_WORDS = "DELETE MY ACCOUNT"
export interface Purpose extends BasePurpose { requires: string[]; available: boolean }
export interface Records { status: Record<string, { granted: boolean; current_notice_version: string }>
  history: { purpose: string; status: string; granted_at: string; withdrawn_at: string | null }[] }
export interface Deletion { id: string; status: string; scheduled_for: string }
export interface Export { original_files: { report_id: string; file_name: string | null; address: string }[] }

// Offered here; any other purpose is listed only when it was allowed before, so that it can be withdrawn.
const OFFERED = ["health_data_storage", "lab_report_processing", "health_tracking", "medical_history_storage", "personalized_ai",
  "conversation_memory", "care_planning"]
const said = (e: unknown) => (e instanceof Error ? e.message : "Request failed")

function Consent({ p, all, mine, withdraw, done }: { p: Purpose; all: Purpose[]; mine: Records; withdraw: (p: Purpose) => void
  done: (text: string) => void }) {
  const qc = useQueryClient()
  const [reading, setReading] = React.useState(false)
  const [agreed, setAgreed] = React.useState(false)   // never preselected
  const [busy, setBusy] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)
  const granted = !!mine.status[p.purpose]?.granted
  const last = mine.history.find((h) => h.purpose === p.purpose)
  const title = (key: string) => all.find((x) => x.purpose === key)?.title ?? key
  const first = p.requires.filter((r) => !mine.status[r]?.granted)
  const id = `mydata-${p.purpose}`
  const allow = async () => {
    setError(null)
    setBusy(true)
    try {
      await api("POST", "/me/consents", { purpose: p.purpose, notice_version: p.notice_version, granted: true })
      setReading(false)
      setAgreed(false)
      done(`Allowed: ${p.title}.`)
      await qc.invalidateQueries()
    } catch (e) { setError(said(e)) } finally { setBusy(false) }
  }
  const Mark = granted ? CircleCheck : CircleDashed
  return (
    <li className="flex min-w-0 flex-col gap-2 py-4 text-sm first:pt-0 last:pb-0" data-purpose={p.purpose}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <h3 className="font-semibold break-words">{p.title}</h3>
          <p className="flex items-center gap-1.5 text-muted-foreground"><Mark className="size-4 shrink-0" aria-hidden="true" />
            {granted ? `Allowed${last ? ` since ${fmtDate(last.granted_at)}` : ""}` : last?.withdrawn_at ? `Not allowed, withdrawn ${fmtDate(last.withdrawn_at)}`
              : p.available ? "Not allowed" : "Not available"}</p>
        </div>
        {granted ? <Button variant="outline" className="min-h-11" onClick={() => withdraw(p)}>Withdraw{" "}<span className="sr-only">{p.title}</span></Button>
          : p.available && <Button variant="outline" className="min-h-11" aria-expanded={reading} onClick={() => { setReading(!reading); setAgreed(false) }}>
            Read and allow{" "}<span className="sr-only">{p.title}</span></Button>}
      </div>
      {granted && <details><summary className="min-h-11 cursor-pointer py-3 font-medium text-primary">What you agreed to</summary><p>{p.notice}</p></details>}
      {reading && !granted && <div className="flex flex-col gap-2 rounded-xl border p-3">
        <p>{p.notice}</p>
        <p className="text-muted-foreground">Notice version {p.notice_version}. The wording is a draft pending legal review.</p>
        {first.length > 0 ? <p className="font-medium">First allow: {first.map(title).join(", ")}.</p> : <>
          <div className="flex items-center gap-3"><Checkbox id={id} className="size-5" checked={agreed} onCheckedChange={(v) => setAgreed(v === true)} />
            <Label htmlFor={id} className="min-h-11 leading-snug">I have read this and I allow it</Label></div>
          <div><Button className="min-h-11" disabled={!agreed || busy} onClick={allow}>{busy ? "Saving…" : "Allow"}</Button></div></>}
      </div>}
      {error && <p role="alert" className="text-status-critical">{error}</p>}
    </li>
  )
}

function Consents() {
  const qc = useQueryClient()
  const purposes = useQuery({ queryKey: ["consent-purposes"], queryFn: () => api<{ purposes: Purpose[] }>("GET", "/consents/purposes") })
  const mine = useQuery({ queryKey: ["my-consents"], queryFn: () => api<Records>("GET", "/me/consents") })
  const [ask, setAsk] = React.useState<Purpose | null>(null)
  const [busy, setBusy] = React.useState(false)
  const [note, setNote] = React.useState<{ ok: boolean; text: string } | null>(null)
  if (purposes.isLoading || mine.isLoading) return <Skeleton className="h-64" />
  if (purposes.isError || mine.isError) return <ErrorState error={purposes.error ?? mine.error} what="What you have allowed" />
  const all = purposes.data!.purposes
  const shown = all.filter((p) => OFFERED.includes(p.purpose) || mine.data!.status[p.purpose]?.granted)
  const also = ask ? all.filter((p) => p.requires.includes(ask.purpose) && mine.data!.status[p.purpose]?.granted) : []
  const withdraw = async () => {
    const p = ask!
    setNote(null)
    setBusy(true)
    try {
      await api("POST", `/me/consents/${p.purpose}/withdraw`)
      setNote({ ok: true, text: `Withdrawn: ${p.title}. The information it covered has been deleted.` })
      await qc.invalidateQueries()
    } catch (e) { setNote({ ok: false, text: said(e) }) } finally { setBusy(false); setAsk(null) }
  }
  return (
    <>
      <p role={note && !note.ok ? "alert" : "status"} className={note ? "rounded-lg bg-info p-3 text-sm text-info-foreground" : "sr-only"}>{note?.text}</p>
      <Panel><ul className="divide-y">{shown.map((p) => <Consent key={p.purpose} p={p} all={all} mine={mine.data!} withdraw={setAsk}
        done={(text) => setNote({ ok: true, text })} />)}</ul></Panel>
      <Dialog open={!!ask} onOpenChange={(o) => !o && !busy && setAsk(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Withdraw “{ask?.title}”?</DialogTitle>
            <DialogDescription>The information this permission covers will be deleted. This cannot be undone. Download your data
              first if you want a copy.{also.length > 0 && ` This also withdraws: ${also.map((p) => p.title).join(", ")}.`}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose asChild><Button variant="outline" className="min-h-11" disabled={busy}>Keep</Button></DialogClose>
            <Button variant="destructive" className="min-h-11" disabled={busy} onClick={withdraw}>Withdraw and delete</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}

function save(data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }))
  const a = Object.assign(document.createElement("a"), { href: url, download: "preventvital-my-data.json" })
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}

function DownloadAll() {
  const [password, setPassword] = React.useState("")
  const [busy, setBusy] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)
  const [files, setFiles] = React.useState<Export["original_files"] | null>(null)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setFiles(null)
    setBusy(true)
    try {
      const out = await api<Export>("POST", "/me/export", { password })
      save(out)
      setFiles(out.original_files)
      setPassword("")
    } catch (x) { setError(said(x)) } finally { setBusy(false) }
  }
  return (
    <Panel className="flex flex-col gap-3 text-sm">
      <p>One file with your account, your records and what you allowed. Results worked out by the service are listed without
        their text. Your uploaded report files are downloaded one by one, below, after you have made the file.</p>
      <form onSubmit={submit} className="flex flex-col gap-2 sm:max-w-sm">
        <Label htmlFor="export-password">Your password</Label>
        <Input id="export-password" type="password" autoComplete="current-password" required value={password} className="min-h-11"
          onChange={(e) => setPassword(e.target.value)} />
        <Button type="submit" className="min-h-11" disabled={busy}><Download aria-hidden="true" />{busy ? "Preparing…" : "Download my data"}</Button>
      </form>
      {error && <p role="alert" className="text-status-critical">{error}</p>}
      {files && <div role="status">
        <p className="font-medium">The file was handed to your browser. Look in your downloads.</p>
        {files.length > 0 && <ul aria-label="Your uploaded report files">{files.map((f) => <li key={f.report_id}>
          <a className="inline-flex min-h-11 items-center font-medium break-all text-primary underline" href={f.address} download>
            {f.file_name ?? "Report file"}</a></li>)}</ul>}
      </div>}
    </Panel>
  )
}

function DeleteAccount({ gone }: { gone: () => void }) {
  const qc = useQueryClient()
  const list = useQuery({ queryKey: ["my-deletions"], queryFn: () => api<{ deletion_requests: Deletion[] }>("GET", "/me/deletion-requests") })
  const [open, setOpen] = React.useState(false)
  const [password, setPassword] = React.useState("")
  const [words, setWords] = React.useState("")
  const [busy, setBusy] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)
  const [cancelled, setCancelled] = React.useState(false)
  const close = () => { setOpen(false); setPassword(""); setWords(""); setError(null) }
  if (list.isLoading) return <Skeleton className="h-32" />
  if (list.isError) return <ErrorState error={list.error} what="Your deletion requests" />
  const waiting = list.data!.deletion_requests.find((r) => r.status === "scheduled")
  const run = async (fn: () => Promise<void>) => {
    setError(null)
    setBusy(true)
    try { await fn() } catch (x) { setError(said(x)) } finally { setBusy(false) }
  }
  const remove = (e: React.FormEvent) => {
    e.preventDefault()
    setCancelled(false)
    run(async () => {
      const r = await api<{ deletion_request: Deletion }>("POST", "/me/deletion-requests", { password, confirm: words })
      close()
      if (r.deletion_request.status === "completed") gone()
      else await qc.invalidateQueries({ queryKey: ["my-deletions"] })
    })
  }
  const cancel = () => run(async () => {
    await api("POST", `/me/deletion-requests/${waiting!.id}/cancel`)
    setCancelled(true)
    await qc.invalidateQueries({ queryKey: ["my-deletions"] })
  })
  return (
    <Panel className="flex flex-col gap-3 text-sm">
      {cancelled && <p role="status" className="font-medium">The deletion was cancelled. Your account stays.</p>}
      {waiting ? <>
        <p role="status" className="font-semibold">Your account will be deleted after {fmtDate(waiting.scheduled_for, true)}.</p>
        <p>Until it is deleted you can cancel.</p>
        <div><Button variant="outline" className="min-h-11" disabled={busy} onClick={cancel}>Keep my account</Button></div>
      </> : !open ? <>
        <p>Deletes your account and the health information in it. It cannot be undone once done. Download your data first if
          you want a copy.</p>
        <div><Button variant="outline" className="min-h-11" onClick={() => { setOpen(true); setCancelled(false) }}>Delete my account…</Button></div>
      </> : <form onSubmit={remove} className="flex flex-col gap-2 sm:max-w-sm">
        <p className="font-semibold">Second step: confirm that the account is to be deleted.</p>
        <Label htmlFor="delete-password">Your password</Label>
        <Input id="delete-password" type="password" autoComplete="current-password" required value={password} className="min-h-11"
          onChange={(e) => setPassword(e.target.value)} autoFocus />
        <Label htmlFor="delete-words">Type {DELETE_WORDS}</Label>
        <Input id="delete-words" autoComplete="off" required value={words} className="min-h-11" onChange={(e) => setWords(e.target.value)} />
        <Button type="submit" variant="destructive" className="min-h-11" disabled={busy || words !== DELETE_WORDS || !password}>
          Delete my account</Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={close}>Keep my account</Button>
      </form>}
      {error && <p role="alert" className="text-status-critical">{error}</p>}
    </Panel>
  )
}

export function MyDataPage({ user }: { user: User }) {
  const qc = useQueryClient()
  const [deleted, setDeleted] = React.useState(false)
  const gone = () => {
    resetCsrf()
    setDeleted(true)
    // Nothing of the erased account stays in the page's memory; "me" is kept, so that this message is not replaced.
    setTimeout(() => qc.removeQueries({ predicate: (q) => q.queryKey[0] !== "me" }), 0)
  }
  return (
    <AppShell current="my-data" title="My Data" user={deleted ? null : user}>
      <Page>
        <PageHeader title="My Data" description={deleted ? undefined : "What you have allowed, a copy of everything, and deleting your account."} />
        {deleted ? <Panel><p role="status" className="font-semibold">Your account has been deleted. You are signed out.</p>
          <p className="mt-2 text-sm"><a className="font-medium text-primary underline" href="/overview">Go to the start page</a></p></Panel> : <>
          <Section title="What you have allowed" id="allowed" description="Nothing is switched on for you."><Consents /></Section>
          <Section title="Download your data" id="download"><DownloadAll /></Section>
          <Section title="Delete your account" id="delete"><DeleteAccount gone={gone} /></Section>
        </>}
      </Page>
    </AppShell>
  )
}
