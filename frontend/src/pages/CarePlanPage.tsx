// Care Plan (Phase 22, UX-15): the person's own appointments, reminders and questions, next to goals they set and
// programs they joined. PreventVital suggests no check-up, target, exercise or date, and sends no alerts.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CalendarDays, CircleHelp, ListChecks, BellRing, Target, Trash2 } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, EmptyState, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { HealthCategoryCard } from "@/components/health/HealthCategoryCard"
import { ToneNote, fmtDate } from "@/components/health/status"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"

export interface CareItem { id: string; kind: "appointment" | "reminder" | "question"; status: "planned" | "done" | "cancelled"; due_at: string | null
  title: string; place: string | null; notes: string | null; past_due: boolean }
type Emergency = { title?: string; message?: string } | null | undefined
const KIND = { appointment: { label: "Appointment", icon: CalendarDays }, reminder: { label: "Reminder", icon: BellRing },
  question: { label: "Question for my doctor", icon: CircleHelp } }

export function CareList({ items, onStatus, onDelete, busy }: { items: CareItem[]; onStatus: (i: CareItem, s: CareItem["status"]) => void
  onDelete: (i: CareItem) => void; busy: boolean }) {
  const [ask, setAsk] = React.useState<string | null>(null)
  if (!items.length) return <EmptyState icon={CalendarDays} title="Nothing here yet">Add an appointment, a reminder or a question above.</EmptyState>
  return (
    <ul className="flex flex-col gap-3">{items.map((i) => {
      const k = KIND[i.kind]
      return (
        <li key={i.id} className="rounded-xl border bg-card p-4">
          <div className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-3 sm:grid-cols-[auto_minmax(0,1fr)_auto]">
            <k.icon className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <p className="text-xs text-muted-foreground">{k.label}{i.status !== "planned" ? ` · ${i.status}` : i.past_due ? " · date has passed" : ""}</p>
              <h3 className="font-semibold break-words">{i.title}</h3>
              {i.due_at && <p className="text-sm">{fmtDate(i.due_at, true)}</p>}
              {i.place && <p className="text-sm text-muted-foreground">{i.place}</p>}
              {i.notes && <p className="mt-1 text-sm whitespace-pre-wrap break-words">{i.notes}</p>}
            </div>
            <div className="col-start-2 flex flex-wrap gap-2 sm:col-start-3">
              {i.status === "planned" ? <>
                <Button variant="outline" className="min-h-11" disabled={busy} onClick={() => onStatus(i, "done")} aria-label={`Mark done: ${i.title}`}>Done</Button>
                {i.kind === "appointment" && <Button variant="outline" className="min-h-11" disabled={busy} onClick={() => onStatus(i, "cancelled")}
                  aria-label={`Mark cancelled: ${i.title}`}>Cancelled</Button>}
              </> : <Button variant="outline" className="min-h-11" disabled={busy} onClick={() => onStatus(i, "planned")} aria-label={`Reopen: ${i.title}`}>Reopen</Button>}
              {ask === i.id ? <Button variant="destructive" className="min-h-11" disabled={busy} onClick={() => onDelete(i)} aria-label={`Delete for good: ${i.title}`}>Delete for good</Button>
                : <Button variant="ghost" size="icon" className="size-11" onClick={() => setAsk(i.id)} aria-label={`Delete: ${i.title}`}><Trash2 aria-hidden="true" /></Button>}
            </div>
          </div>
        </li>)
    })}</ul>
  )
}

function Notebook() {
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ["care"], queryFn: () => api<{ items: CareItem[]; note: string }>("GET", "/experience/care") })
  const [kind, setKind] = React.useState<CareItem["kind"]>(() =>
    new URLSearchParams(window.location.search).get("add") === "question" ? "question" : "appointment")   // link from VITA
  const [emergency, setEmergency] = React.useState<Emergency>(null)
  const [said, setSaid] = React.useState("")
  const run = useMutation({ mutationFn: (f: () => Promise<unknown>) => f(),
    onSuccess: (r) => { setEmergency((r as { emergency?: Emergency })?.emergency ?? null); qc.invalidateQueries({ queryKey: ["care"] }) } })
  const add = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget, f = new FormData(form)
    const due = String(f.get("due") || "")
    const body = { kind, title: String(f.get("title")), place: String(f.get("place") ?? "") || null, notes: String(f.get("notes") || "") || null,
      due_at: due ? new Date(due).toISOString() : null }
    setSaid("")
    run.mutate(async () => { const r = await api("POST", "/experience/care", body); form.reset(); setSaid("Added."); return r })
  }
  const items = q.data?.items ?? []
  const planned = items.filter((i) => i.status === "planned"), other = items.filter((i) => i.status !== "planned")
  const status = (i: CareItem, s: CareItem["status"]) => run.mutate(async () => {
    const r = await api("PATCH", `/experience/care/${i.id}`, { status: s }); setSaid("Saved."); return r })
  const del = (i: CareItem) => run.mutate(async () => { const r = await api("DELETE", `/experience/care/${i.id}`); setSaid("Deleted."); return r })
  return (
    <div className="flex flex-col gap-6">
      {emergency && <ToneNote tone="critical" role="alert" title={emergency.title ?? "This may be an emergency"}>{emergency.message ?? "Get help now."} Call{" "}
        <a className="font-bold underline" href="tel:112">112</a>.</ToneNote>}
      <Panel>
        <form onSubmit={add} className="grid gap-3 sm:grid-cols-2" aria-label="Add an entry">
          <div className="grid gap-1"><Label htmlFor="c-kind">What is it?</Label>
            <select id="c-kind" value={kind} onChange={(e) => setKind(e.target.value as CareItem["kind"])} className="min-h-11 rounded-md border
              border-input bg-transparent px-3 text-sm">{Object.entries(KIND).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select></div>
          <div className="grid gap-1"><Label htmlFor="c-title">{kind === "question" ? "Your question" : "Title"}</Label>
            <Input id="c-title" name="title" required maxLength={160} className="min-h-11" /></div>
          <div className="grid gap-1"><Label htmlFor="c-due">Date and time{kind === "question" ? " (optional)" : ""}</Label>
            <Input id="c-due" name="due" type="datetime-local" required={kind !== "question"} className="min-h-11" /></div>
          {kind === "appointment" && <div className="grid gap-1"><Label htmlFor="c-place">Place (optional)</Label>
            <Input id="c-place" name="place" maxLength={160} className="min-h-11" /></div>}
          <div className="grid gap-1 sm:col-span-2"><Label htmlFor="c-notes">Notes (optional)</Label><Textarea id="c-notes" name="notes" maxLength={1000} /></div>
          <div className="flex flex-wrap items-center gap-3 sm:col-span-2"><Button type="submit" className="min-h-11" disabled={run.isPending}>Add</Button>
            <span role="status" className="text-sm">{said}</span></div>
        </form>
        {run.isError && <p role="alert" className="mt-2 text-sm text-status-critical">{(run.error as Error).message}</p>}
        <p className="mt-3 text-sm text-muted-foreground">{q.data?.note}</p>
      </Panel>
      <Section title="Planned" id="planned">{q.isLoading ? <Skeleton className="h-40" /> : q.isError ? <ErrorState error={q.error} what="Your entries" />
        : <CareList items={planned} onStatus={status} onDelete={del} busy={run.isPending} />}</Section>
      {other.length > 0 && <Section title="Done or cancelled" id="done"><CareList items={other} onStatus={status} onDelete={del} busy={run.isPending} /></Section>}
    </div>
  )
}

export function CarePlanPage({ user }: { user: User }) {
  return (
    <AppShell current="care-plan" title="Care Plan" user={user}>
      <Page>
        <PageHeader title="Care Plan" description="Keep your appointments, reminders and questions in one place. You decide what goes here:
          PreventVital does not prescribe check-ups, targets or exercise." />
        <ConsentGate need={["health_data_storage", "care_planning"]} what="your care plan"><Notebook /></ConsentGate>
        <Section title="Goals and programs" id="more"><div className="grid gap-4 sm:grid-cols-2">
          <HealthCategoryCard title="Goals you set" icon={Target} href="/health-profile" detail="Set a goal and compare your readings with it." />
          <HealthCategoryCard title="Preventive programs" icon={ListChecks} href="/programs" detail="Programs appear only after a clinician approves them." />
        </div></Section>
      </Page>
    </AppShell>
  )
}
