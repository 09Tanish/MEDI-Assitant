// Health Profile (Phase 12): every function of the classic page (/classic/health-profile) on the same API.
// Values are saved as reported by the person; entry limits catch typing errors only. No targets for blood pressure,
// heart rate or oxygen are offered (those are for a clinician), and medicines are listed for the person's own record
// only: PreventVital never advises starting, stopping or changing them.
import * as React from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { Activity, ClipboardList, HeartPulse, Ruler, Target, Trash2, UsersRound } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { HealthCategoryCard } from "@/components/health/HealthCategoryCard"
import { human, readSpec, SpecField, type Spec } from "@/components/health/SpecForm"
import { ToneNote, fmtDate } from "@/components/health/status"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { api } from "@/lib/api"
import type { Completeness } from "@/lib/health"
import type { User } from "@/lib/types"

interface Kind { kind: string; label: string; methods: string[]; context?: Record<string, string[]>
  context_ints?: Record<string, [number, number]>
  components: { key: string; label: string; units: string[]; canonical_unit: string; entry_limits: [string, string] }[] }
interface Catalogue { kinds: Kind[]; lifestyle: Record<string, Record<string, Spec>>; lifestyle_notice: string
  history: Record<string, Record<string, Spec>>; history_label: string; family: Record<string, Spec>
  premature_cvd_question: string; premature_cvd_answers: string[]; goal_categories: string[]
  goal_metrics: Record<string, string>; emergency_reminder: string; entry_limits_note: string }
interface Vital { id: string; kind: string; label: string; measured_at: string; method: string | null
  context: Record<string, unknown>; values: Record<string, { value: string; unit: string }>
  provenance: { status: string; confirmation: string; source_kind: string; verification: string } }
interface Emergency { title?: string; message?: string; blocks?: { title?: string; text?: string; items?: string[] }[] }

const nowLocal = () => { const d = new Date(); d.setSeconds(0, 0)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16) }
const valueText = (v: Vital["values"]) => v.systolic ? `${v.systolic.value}/${v.diastolic.value} ${v.systolic.unit}`
  : v.value ? `${v.value.value} ${v.value.unit}` : "—"
const sel = "min-h-11 w-full rounded-md border border-input bg-transparent px-3 text-sm"

function useCatalogue() {
  return useQuery({ queryKey: ["health-catalogue"], queryFn: () => api<Catalogue>("GET", "/health/catalogue"),
    staleTime: Infinity })
}

function Notice({ msg }: { msg: { tone: "ok" | "error"; text: string } | null }) {
  if (!msg) return null
  return <p role={msg.tone === "error" ? "alert" : "status"} className={msg.tone === "error" ? "text-sm text-status-critical"
    : "text-sm text-primary"}>{msg.text}</p>
}

function useSubmit() {
  const qc = useQueryClient()
  const [msg, setMsg] = React.useState<{ tone: "ok" | "error"; text: string } | null>(null)
  const [emergency, setEmergency] = React.useState<Emergency | null>(null)
  const run = async (fn: () => Promise<unknown>, ok?: string) => {
    try {
      const res = await fn() as { emergency?: Emergency } | undefined
      if (res?.emergency) setEmergency(res.emergency)
      setMsg(ok ? { tone: "ok", text: ok } : null)
      await qc.invalidateQueries()
      return true
    } catch (e) {
      const err = e as Error & { fields?: string[] }
      setMsg({ tone: "error", text: err.message + (err.fields ? ` (${err.fields.join(", ")})` : "") })
      return false
    }
  }
  return { msg, run, emergency }
}

function EmergencyAlert({ e }: { e: Emergency | null }) {
  if (!e) return null
  return (
    <div role="alert" className="rounded-2xl border-2 border-emergency bg-emergency-soft p-4 text-sm" data-testid="emergency-panel">
      <p className="text-base font-bold text-emergency-strong">{e.title ?? "This may be an emergency. Call 112 now."}</p>
      {e.message && <p className="mt-1">{e.message}</p>}
      {(e.blocks ?? []).map((b, i) => <div key={i} className="mt-2">{b.title && <p className="font-semibold">{b.title}</p>}
        {b.text && <p>{b.text}</p>}{(b.items ?? []).map((t, j) => <p key={j}>{typeof t === "string" ? t : ""}</p>)}</div>)}
      <a href="tel:112" className="mt-3 inline-flex min-h-11 items-center rounded-full bg-emergency px-4 font-semibold
        text-emergency-foreground">Call 112</a>
    </div>
  )
}

function ContextFields({ k, prefix }: { k: Kind; prefix: string }) {
  return <>
    {Object.entries(k.context ?? {}).map(([f, opts]) => (
      <div key={f} className="grid gap-1"><Label htmlFor={`${prefix}-ctx-${f}`}>{human(f)}</Label>
        <select id={`${prefix}-ctx-${f}`} name={`ctx:${f}`} defaultValue="" className={sel}>
          <option value="">Not recorded</option>{opts.map((o) => <option key={o} value={o}>{human(o)}</option>)}</select></div>))}
    {Object.entries(k.context_ints ?? {}).map(([f, [a, b]]) => (
      <div key={f} className="grid gap-1"><Label htmlFor={`${prefix}-ctxi-${f}`}>{human(f)}</Label>
        <Input id={`${prefix}-ctxi-${f}`} name={`ctxi:${f}`} type="number" min={a} max={b} step={1} className="min-h-11" /></div>))}
  </>
}
function readContext(form: HTMLFormElement) {
  const out: Record<string, unknown> = {}
  for (const el of Array.from(form.elements) as HTMLInputElement[]) {
    if (!el.name || el.value === "") continue
    if (el.name.startsWith("ctx:")) out[el.name.slice(4)] = el.value
    if (el.name.startsWith("ctxi:")) out[el.name.slice(5)] = parseInt(el.value, 10)
  }
  return out
}

function VitalEntry({ cat }: { cat: Catalogue }) {
  const { msg, run, emergency } = useSubmit()
  const [kind, setKind] = React.useState("blood_pressure")
  const k = cat.kinds.find((x) => x.kind === kind)!
  const bp = kind === "blood_pressure"
  const submit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = e.currentTarget
    const g = (n: string) => (f.elements.namedItem(n) as HTMLInputElement | null)?.value ?? ""
    const at = new Date(g("measured_at")).toISOString()
    const values = bp ? { systolic: g("systolic"), diastolic: g("diastolic") } : { value: g("value") }
    const body: Record<string, unknown> = { kind, values, unit: g("unit"), measured_at: at, method: g("method"),
      context: readContext(f) }
    if (g("note")) body.note = g("note")
    const pulse = bp ? g("pulse") : ""
    run(async () => {
      const r = await api("POST", "/health/vitals", body)
      if (pulse) await api("POST", "/health/vitals", { kind: "heart_rate", values: { value: pulse }, unit: "/min",
        measured_at: at, method: "blood_pressure_monitor" })
      f.reset()
      return r
    }, bp ? (pulse ? "Blood pressure and pulse saved." : "Blood pressure saved.") : `${k.label} saved.`)
  }
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="font-semibold">Add a measurement</h3>
      <p className="text-xs text-muted-foreground">Type the numbers as your device shows them. {cat.entry_limits_note}</p>
      <div className="grid gap-1 sm:max-w-xs"><Label htmlFor="v-kind">Measurement</Label>
        <select id="v-kind" className={sel} value={kind} onChange={(e) => setKind(e.target.value)}>
          {cat.kinds.map((x) => <option key={x.kind} value={x.kind}>{x.label}</option>)}</select></div>
      <form key={kind} onSubmit={submit} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {bp ? <>
          <div className="grid gap-1"><Label htmlFor="v-sys">Systolic (upper)</Label><Input id="v-sys" name="systolic" type="number" required min={1} className="min-h-11" /></div>
          <div className="grid gap-1"><Label htmlFor="v-dia">Diastolic (lower)</Label><Input id="v-dia" name="diastolic" type="number" required min={1} className="min-h-11" /></div>
          <div className="grid gap-1"><Label htmlFor="v-pulse">Pulse (optional, /min)</Label><Input id="v-pulse" name="pulse" type="number" min={1} className="min-h-11" /></div>
        </> : (
          <div className="grid gap-1"><Label htmlFor="v-value">{k.components[0].label}</Label><Input id="v-value" name="value" type="number" step="any" required min={0} className="min-h-11" /></div>
        )}
        <div className="grid gap-1"><Label htmlFor="v-unit">Unit</Label><select id="v-unit" name="unit" className={sel}>
          {k.components[0].units.map((u) => <option key={u}>{u}</option>)}</select></div>
        <div className="grid gap-1"><Label htmlFor="v-at">Measured at</Label><Input id="v-at" name="measured_at" type="datetime-local" required defaultValue={nowLocal()} className="min-h-11" /></div>
        <div className="grid gap-1"><Label htmlFor="v-method">Method</Label><select id="v-method" name="method" className={sel}>
          {k.methods.map((m) => <option key={m} value={m}>{human(m)}</option>)}</select></div>
        <ContextFields k={k} prefix="v" />
        <div className="grid gap-1 sm:col-span-2 lg:col-span-3"><Label htmlFor="v-note">Note (optional)</Label><Input id="v-note" name="note" maxLength={200} className="min-h-11" /></div>
        <div className="sm:col-span-2 lg:col-span-3"><Button type="submit" className="min-h-11">Save {k.label.toLowerCase()}</Button></div>
      </form>
      <Notice msg={msg} />
      <EmergencyAlert e={emergency} />
      <p className="text-xs text-muted-foreground">{cat.emergency_reminder}</p>
    </Panel>
  )
}

function CorrectVital({ v, onClose }: { v: Vital | null; onClose: () => void }) {
  const { msg, run } = useSubmit()
  if (!v) return null
  const comps = Object.keys(v.values)
  return (
    <Dialog open onOpenChange={(o) => { if (!o) onClose() }}>
      <DialogContent>
        <DialogHeader><DialogTitle>Correct {v.label.toLowerCase()}</DialogTitle>
          <DialogDescription>The original is kept as an earlier version.</DialogDescription></DialogHeader>
        <form id="correct-vital" className="grid gap-3" onSubmit={(e) => {
          e.preventDefault()
          const f = e.currentTarget
          const values = Object.fromEntries(comps.map((c) => [c, (f.elements.namedItem(c) as HTMLInputElement).value]))
          const reason = (f.elements.namedItem("reason") as HTMLInputElement).value || undefined
          run(() => api("POST", `/health/vitals/${v.id}/corrections`, { values, unit: v.values[comps[0]].unit,
            measured_at: v.measured_at, method: v.method, context: v.context, reason }),
            "Corrected. The original is kept.").then((ok) => ok && onClose())
        }}>
          {comps.map((c) => <div key={c} className="grid gap-1"><Label htmlFor={`cv-${c}`}>{human(c)} ({v.values[c].unit})</Label>
            <Input id={`cv-${c}`} name={c} defaultValue={v.values[c].value} required className="min-h-11" /></div>)}
          <div className="grid gap-1"><Label htmlFor="cv-reason">Reason (optional)</Label><Input id="cv-reason" name="reason" className="min-h-11" /></div>
        </form>
        <Notice msg={msg} />
        <DialogFooter><Button variant="outline" className="min-h-11" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="correct-vital" className="min-h-11">Save correction</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function VitalHistory() {
  const q = useQuery({ queryKey: ["vitals-all"], queryFn: () => api<{ observations: Vital[] }>("GET", "/health/vitals?include_superseded=1") })
  const { msg, run } = useSubmit()
  const [fix, setFix] = React.useState<Vital | null>(null)
  if (q.isLoading) return <Skeleton className="h-40" />
  if (q.isError) return <ErrorState error={q.error} what="Your measurements" />
  const rows = q.data!.observations
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="font-semibold">Measurement history</h3>
      {rows.length === 0 ? <p className="text-sm text-muted-foreground">Nothing recorded yet.</p> : (
        <div className="overflow-x-auto rounded-xl border" role="region" aria-label="Measurement history" tabIndex={0}>
          <table className="w-full min-w-max text-sm" id="measurementTable">
            <thead className="bg-muted/60 text-left text-xs text-muted-foreground"><tr>{["When", "What", "Value", "Source", "Method", "Actions"].map((h) =>
              <th key={h} scope="col" className="px-3 py-2 font-semibold">{h}</th>)}</tr></thead>
            <tbody>{rows.map((o) => {
              const p = o.provenance
              const cur = p.status === "current"
              return (
                <tr key={o.id} className={cur ? "border-t" : "border-t text-muted-foreground"}>
                  <td className="px-3 py-2">{fmtDate(o.measured_at, true)}</td>
                  <th scope="row" className="px-3 py-2 text-left font-medium">{o.label}</th>
                  <td className={cur ? "px-3 py-2 tabular-nums" : "px-3 py-2 tabular-nums line-through"}>{valueText(o.values)}</td>
                  <td className="px-3 py-2"><span className="flex flex-wrap gap-1"><Badge variant="outline">{human(p.source_kind)}</Badge>
                    {p.confirmation === "pending_confirmation" && <Badge variant="outline">Waiting for confirmation</Badge>}
                    {!cur && <Badge variant="outline">Corrected (earlier version)</Badge>}</span>
                    <span className="block text-xs text-muted-foreground">{p.verification}</span></td>
                  <td className="px-3 py-2">{human(o.method ?? "unknown")}</td>
                  <td className="px-3 py-2"><span className="flex gap-1">
                    {cur && p.confirmation === "pending_confirmation" && <Button size="sm" variant="outline" className="min-h-11"
                      onClick={() => run(() => api("POST", `/health/vitals/${o.id}/confirm`, {}), "Confirmed.")}>Confirm</Button>}
                    {cur && <Button size="sm" variant="outline" className="min-h-11" onClick={() => setFix(o)}>Correct</Button>}
                    {cur && <Button size="sm" variant="outline" className="min-h-11 text-status-critical" aria-label={`Delete ${o.label} from ${fmtDate(o.measured_at)}`}
                      onClick={() => window.confirm("Delete this measurement and all its earlier versions?") &&
                        run(() => api("DELETE", `/health/vitals/${o.id}`), "Deleted.")}><Trash2 aria-hidden="true" /></Button>}
                  </span></td>
                </tr>
              )
            })}</tbody>
          </table>
        </div>
      )}
      <Notice msg={msg} />
      <CorrectVital v={fix} onClose={() => setFix(null)} />
    </Panel>
  )
}

function Lifestyle({ cat }: { cat: Catalogue }) {
  const domains = Object.keys(cat.lifestyle)
  const [domain, setDomain] = React.useState(domains.includes("sleep") ? "sleep" : domains[0])
  const q = useQuery({ queryKey: ["lifestyle", domain], queryFn: () =>
    api<{ entries: { id: string; recorded_for: string; answers: Record<string, unknown> }[] }>("GET", `/health/lifestyle?domain=${domain}`) })
  const { msg, run } = useSubmit()
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="font-semibold">Lifestyle questionnaire</h3>
      <p className="text-xs text-muted-foreground">{cat.lifestyle_notice}</p>
      <div className="grid gap-1 sm:max-w-xs"><Label htmlFor="ls-domain">Topic</Label>
        <select id="ls-domain" className={sel} value={domain} onChange={(e) => setDomain(e.target.value)}>
          {domains.map((d) => <option key={d} value={d}>{human(d)}</option>)}</select></div>
      <form key={domain} className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => {
        e.preventDefault()
        const f = e.currentTarget
        const answers = readSpec(f, cat.lifestyle[domain])
        const recorded_for = (f.elements.namedItem("recorded_for") as HTMLInputElement).value
        run(() => api("POST", "/health/lifestyle", { domain, recorded_for, answers }), "Answers saved.")
      }}>
        {Object.entries(cat.lifestyle[domain]).map(([n, s]) => <SpecField key={n} name={n} spec={s} idPrefix={`ls-${domain}`} />)}
        <div className="grid gap-1"><Label htmlFor="ls-date">For date</Label><Input id="ls-date" name="recorded_for" type="date"
          defaultValue={nowLocal().slice(0, 10)} className="min-h-11" /></div>
        <div className="sm:col-span-2"><Button type="submit" className="min-h-11">Save answers</Button></div>
      </form>
      <Notice msg={msg} />
      <div><h4 className="text-sm font-semibold">History</h4>
        {(q.data?.entries ?? []).length === 0 ? <p className="text-sm text-muted-foreground">No answers recorded for this topic yet.</p> : (
          <ul className="flex flex-col gap-1 text-sm">{q.data!.entries.slice(0, 10).map((e) => (
            <li key={e.id} className="flex flex-wrap items-center gap-2"><span>{fmtDate(e.recorded_for)}: {Object.entries(e.answers).map(([k, v]) =>
              `${human(k)} ${Array.isArray(v) ? v.map(String).map(human).join(", ") : human(String(v))}`).join("; ")}</span>
              <Button variant="link" size="sm" className="h-auto min-h-11 p-0" onClick={() => run(() => api("DELETE", `/health/lifestyle/${e.id}`), "Deleted.")}>Delete</Button></li>))}</ul>
        )}</div>
    </Panel>
  )
}

interface Goal { id: string; title: string; category: string; status: string
  progress?: { latest_value: string | null; unit: string; direction: string; target_value: string; status: string
    remaining: string; missing: string; note: string } | null
  checkins?: { self_assessment: string; at: string }[] }

function Goals({ cat }: { cat: Catalogue }) {
  const q = useQuery({ queryKey: ["goals"], queryFn: () => api<{ goals: Goal[] }>("GET", "/health/goals") })
  const { msg, run } = useSubmit()
  const [assess, setAssess] = React.useState<Record<string, string>>({})
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="font-semibold">Your goals</h3>
      <p className="text-xs text-muted-foreground">Goals are yours to set. Blood pressure, heart rate and oxygen targets are
        not offered: those are for your clinician to decide.</p>
      <form id="goalForm" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" onSubmit={(e) => {
        e.preventDefault()
        const f = e.currentTarget
        const g = (n: string) => (f.elements.namedItem(n) as HTMLInputElement).value
        const body: Record<string, string> = { title: g("title"), category: g("category") }
        if (g("metric")) Object.assign(body, { metric: g("metric"), direction: g("direction"), target_value: g("target_value") })
        run(async () => { const r = await api("POST", "/health/goals", body); f.reset(); return r }, "Goal added.")
      }}>
        <div className="grid gap-1 lg:col-span-2"><Label htmlFor="g-title">Goal</Label><Input id="g-title" name="title" maxLength={80} required className="min-h-11" /></div>
        <div className="grid gap-1"><Label htmlFor="g-cat">Category</Label><select id="g-cat" name="category" className={sel}>
          {cat.goal_categories.map((c) => <option key={c} value={c}>{human(c)}</option>)}</select></div>
        <div className="grid gap-1"><Label htmlFor="g-metric">Track (optional)</Label><select id="g-metric" name="metric" defaultValue="" className={sel}>
          <option value="">Nothing to track</option>{Object.entries(cat.goal_metrics).map(([m, u]) => <option key={m} value={m}>{human(m)} ({u})</option>)}</select></div>
        <div className="grid gap-1"><Label htmlFor="g-dir">Direction</Label><select id="g-dir" name="direction" defaultValue="" className={sel}>
          <option value="">Not set</option><option value="at_least">At least</option><option value="at_most">At most</option></select></div>
        <div className="grid gap-1"><Label htmlFor="g-target">Your target</Label><Input id="g-target" name="target_value" type="number" step="any" className="min-h-11" /></div>
        <div className="sm:col-span-2 lg:col-span-3"><Button type="submit" className="min-h-11">Add goal</Button></div>
      </form>
      <Notice msg={msg} />
      <ul className="flex flex-col gap-2" id="goalList">{(q.data?.goals ?? []).map((g) => (
        <li key={g.id} data-goal={g.id} className="flex flex-col gap-2 rounded-xl border p-3">
          <div className="flex flex-wrap items-center gap-2"><span className="font-semibold">{g.title}</span>
            <Badge variant="outline">{human(g.category)}</Badge><Badge variant="outline">{human(g.status)}</Badge></div>
          {g.progress && <p className="text-sm">{g.progress.latest_value === null ? g.progress.missing :
            `Latest: ${g.progress.latest_value} ${g.progress.unit} · your target: ${human(g.progress.direction)} ${g.progress.target_value} ${g.progress.unit}` +
            (g.progress.status === "target_reached" ? " · the target you set is reached" : ` · ${g.progress.remaining} ${g.progress.unit} to go`)}
            <span className="block text-xs text-muted-foreground">{g.progress.note}</span></p>}
          <div className="flex flex-wrap items-center gap-2">
            <Label htmlFor={`sa-${g.id}`} className="sr-only">How it is going</Label>
            <select id={`sa-${g.id}`} className={sel + " w-auto"} value={assess[g.id] ?? "on_track"}
              onChange={(e) => setAssess({ ...assess, [g.id]: e.target.value })}>
              {["on_track", "partly", "not_this_time"].map((s) => <option key={s} value={s}>{human(s)}</option>)}</select>
            <Button size="sm" variant="outline" className="min-h-11" onClick={() => run(() => api("POST", `/health/goals/${g.id}/checkins`,
              { self_assessment: assess[g.id] ?? "on_track" }), "Check-in saved.")}>Check in</Button>
            <Button size="sm" variant="outline" className="min-h-11" onClick={() => run(() => api("PATCH", `/health/goals/${g.id}`,
              { status: g.status === "active" ? "completed" : "active" }))}>{g.status === "active" ? "Mark completed" : "Reopen"}</Button>
            <Button size="sm" variant="outline" className="min-h-11 text-status-critical" onClick={() => run(() => api("DELETE", `/health/goals/${g.id}`), "Goal deleted.")}>Delete</Button>
          </div>
          {g.checkins && g.checkins.length > 0 && <p className="text-xs text-muted-foreground">{g.checkins.length} check-in(s); last:{" "}
            {human(g.checkins[0].self_assessment)} on {fmtDate(g.checkins[0].at)}</p>}
        </li>))}</ul>
    </Panel>
  )
}

function MedicalHistory({ cat }: { cat: Catalogue }) {
  const cats = Object.keys(cat.history)
  const [c, setC] = React.useState(cats[0])
  const q = useQuery({ queryKey: ["history"], queryFn: () => api<{ entries: { id: string; category: string; none_reported: boolean
    details: Record<string, unknown>; label: string }[] }>("GET", "/health/history") })
  const { msg, run } = useSubmit()
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="font-semibold">Medical history</h3>
      <p className="text-xs text-muted-foreground">{cat.history_label} Record only what you want to keep here. Medicines are
        listed for your own record; PreventVital never advises starting, stopping or changing them.</p>
      <div className="grid gap-1 sm:max-w-xs"><Label htmlFor="h-cat">Category</Label>
        <select id="h-cat" className={sel} value={c} onChange={(e) => setC(e.target.value)}>
          {cats.map((x) => <option key={x} value={x}>{human(x)}</option>)}</select></div>
      <form key={c} id="historyForm" className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => {
        e.preventDefault()
        run(() => api("POST", "/health/history", { category: c, details: readSpec(e.currentTarget, cat.history[c]) }), "Saved.")
      }}>
        {Object.entries(cat.history[c]).map(([n, s]) => <SpecField key={n} name={n} spec={s} idPrefix={`h-${c}`} />)}
        <div className="flex flex-wrap gap-2 sm:col-span-2"><Button type="submit" className="min-h-11">Add entry</Button>
          <Button type="button" variant="outline" className="min-h-11" onClick={() => run(() => api("POST", "/health/history",
            { category: c, none_reported: true }), "Saved.")}>Nothing to report for this category</Button></div>
      </form>
      <Notice msg={msg} />
      <ul className="flex flex-col gap-1 text-sm" id="historyList">{(q.data?.entries ?? []).map((e) => (
        <li key={e.id} className="flex flex-wrap items-center gap-2"><Badge variant="outline">{human(e.category)}</Badge>
          <span>{e.none_reported ? "Nothing to report (your answer)" : Object.entries(e.details).map(([k, v]) => `${human(k)}: ${human(String(v))}`).join("; ")}</span>
          <span className="text-xs text-muted-foreground">Reported by you</span>
          <Button variant="link" size="sm" className="h-auto min-h-11 p-0" onClick={() => run(() => api("DELETE", `/health/history/${e.id}`), "Deleted.")}>Delete</Button></li>))}</ul>
    </Panel>
  )
}

function FamilyHistory({ cat }: { cat: Catalogue }) {
  const q = useQuery({ queryKey: ["family"], queryFn: () => api<{ entries: { id: string; entry_type: string; answer?: string
    details: Record<string, string | number> }[] }>("GET", "/health/family-history") })
  const { msg, run } = useSubmit()
  const current = q.data?.entries.find((e) => e.entry_type === "premature_cvd_answer")?.answer ?? ""
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="font-semibold">Family history</h3>
      <p className="text-xs text-muted-foreground">This is information about other people. Record only the relationship and the
        condition, never names.</p>
      <form id="familyForm" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" onSubmit={(e) => {
        e.preventDefault()
        const f = e.currentTarget
        run(async () => { const r = await api("POST", "/health/family-history", { details: readSpec(f, cat.family) }); f.reset(); return r }, "Saved.")
      }}>
        {Object.entries(cat.family).map(([n, s]) => <SpecField key={n} name={n} spec={s} idPrefix="fam" />)}
        <div className="sm:col-span-2 lg:col-span-3"><Button type="submit" className="min-h-11">Add family history entry</Button></div>
      </form>
      <div className="grid gap-1 sm:max-w-md"><Label htmlFor="prematureAnswer">{cat.premature_cvd_question}</Label>
        <select id="prematureAnswer" key={current} defaultValue={current} className={sel} onChange={(e) => e.target.value &&
          run(() => api("POST", "/health/family-history", { entry_type: "premature_cvd_answer", answer: e.target.value }), "Answer saved.")}>
          <option value="">Not answered</option>{cat.premature_cvd_answers.map((a) => <option key={a} value={a}>{human(a)}</option>)}</select>
        <p className="text-xs text-muted-foreground">Your own answer. PreventVital does not decide what counts as “young”.</p></div>
      <Notice msg={msg} />
      <ul className="flex flex-col gap-1 text-sm" id="familyList">{(q.data?.entries ?? []).filter((e) => e.entry_type === "relative_condition").map((e) => (
        <li key={e.id} className="flex flex-wrap items-center gap-2"><span>{human(String(e.details.relative))}: {human(String(e.details.condition_other ?? e.details.condition))}
          {e.details.age_at_onset !== undefined ? ` (age ${e.details.age_at_onset})` : ""}</span>
          <span className="text-xs text-muted-foreground">Reported by you</span>
          <Button variant="link" size="sm" className="h-auto min-h-11 p-0" onClick={() => run(() => api("DELETE", `/health/family-history/${e.id}`), "Deleted.")}>Delete</Button></li>))}</ul>
    </Panel>
  )
}

function Overview() {
  const comp = useQuery({ queryKey: ["completeness"], queryFn: () => api<Completeness>("GET", "/health/completeness") })
  const calc = useQuery({ queryKey: ["calculations"], queryFn: () => api<{ calculations: { value: string; unit: string; formula: string
    formula_version: string; calculated_at: string; limitations: string[]; inputs: { value: string; measured_at: string }[] }[] }>("GET", "/health/calculations") })
  const ready = useQuery({ queryKey: ["cvd-readiness"], queryFn: () => api<{ model_status_text: string; notes: string[]
    non_laboratory_model_inputs_recorded: string[]; non_laboratory_model_inputs_missing: string[] }>("GET", "/health/cvd-input-readiness") })
  if (comp.isLoading) return <Skeleton className="h-64" />
  if (comp.isError) return <ErrorState error={comp.error} what="Your profile" />
  const groups: Record<string, Completeness["items"]> = {}
  comp.data!.items.forEach((i) => (groups[i.section] ??= []).push(i))
  const bmi = calc.data?.calculations[0]
  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <HealthCategoryCard title="Recorded" icon={ClipboardList} value={`${comp.data!.recorded_count} of ${comp.data!.item_count}`}
          detail="items in your profile" footnote={comp.data!.note} />
        <HealthCategoryCard title="Body mass index (calculated)" icon={Ruler} state={bmi ? "recorded" : "missing"}
          value={bmi ? `${bmi.value} ${bmi.unit}` : "Not available"} detail={bmi ? `${bmi.formula} (${bmi.formula_version}), from weight ` +
            `${bmi.inputs[0].value} kg and height ${bmi.inputs[1].value} cm` : "Record a height and a weight to see the calculated BMI."}
          footnote={bmi?.limitations.join(" ")} />
        <HealthCategoryCard title="Heart-risk assessment inputs" icon={HeartPulse} state="unavailable"
          value={ready.data ? `${ready.data.non_laboratory_model_inputs_recorded.length} recorded` : "…"}
          detail={ready.data?.model_status_text} footnote={ready.data ? `Not recorded: ${ready.data.non_laboratory_model_inputs_missing.map(human).join(", ") || "none"}` : null} />
      </div>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{Object.entries(groups).map(([s, items]) => (
        <Panel key={s}><h3 className="mb-2 font-semibold">{human(s)}</h3>
          <ul className="flex flex-col gap-1 text-sm">{items.map((i) => (
            <li key={i.item} className="flex justify-between gap-2"><span>{i.label}</span>
              <span className={i.state === "recorded" ? "font-medium text-foreground" : "text-muted-foreground"}>{human(i.state)}
                {i.last_recorded ? ` (${fmtDate(i.last_recorded)})` : ""}{i.pending_confirmation ? ` · ${i.pending_confirmation} waiting` : ""}</span></li>))}</ul>
        </Panel>))}</div>
    </div>
  )
}

function Profile() {
  const cat = useCatalogue()
  if (cat.isLoading) return <Skeleton className="h-96" />
  if (cat.isError) return <ErrorState error={cat.error} what="The health catalogue" />
  const c = cat.data!
  const tracking = ["health_data_storage", "health_tracking"]
  return (
    <Tabs defaultValue="overview" className="min-w-0">
      <TabsList className="grid h-auto w-full grid-cols-2 gap-1 p-1 group-data-[orientation=horizontal]/tabs:h-auto sm:grid-cols-4">
        <TabsTrigger value="overview" className="min-h-11"><ClipboardList aria-hidden="true" />Overview</TabsTrigger>
        <TabsTrigger value="measurements" className="min-h-11"><Activity aria-hidden="true" />Measurements</TabsTrigger>
        <TabsTrigger value="lifestyle" className="min-h-11"><Target aria-hidden="true" />Lifestyle & goals</TabsTrigger>
        <TabsTrigger value="history" className="min-h-11"><UsersRound aria-hidden="true" />Medical & family</TabsTrigger>
      </TabsList>
      <TabsContent value="overview" className="pt-3"><ConsentGate need={tracking} what="your health profile"><Overview /></ConsentGate></TabsContent>
      <TabsContent value="measurements" className="flex flex-col gap-4 pt-3"><ConsentGate need={tracking} what="measurements">
        <div className="flex flex-col gap-4"><VitalEntry cat={c} /><VitalHistory />
          <p className="text-sm">Charts of your readings are on <a className="font-medium text-primary underline" href="/trends">My Trends</a>.</p></div>
      </ConsentGate></TabsContent>
      <TabsContent value="lifestyle" className="pt-3"><ConsentGate need={tracking} what="lifestyle answers and goals">
        <div className="grid gap-4 xl:grid-cols-2"><Lifestyle cat={c} /><Goals cat={c} /></div></ConsentGate></TabsContent>
      <TabsContent value="history" className="pt-3"><ConsentGate need={["health_data_storage", "medical_history_storage"]} what="medical and family history">
        <div className="grid gap-4 xl:grid-cols-2"><MedicalHistory cat={c} /><FamilyHistory cat={c} /></div></ConsentGate></TabsContent>
    </Tabs>
  )
}

export function HealthProfilePage({ user }: { user: User }) {
  return (
    <AppShell current="health-profile" title="Health Profile" user={user}>
      <Page wide>
        <PageHeader title="Health Profile" description="Measurements, lifestyle, goals and history you choose to record.
          Everything is saved as reported by you and is not checked by a clinician." />
        <ToneNote tone="info">Entering numbers here does not check for an emergency. If you feel unwell, call{" "}
          <a className="font-semibold underline" href="tel:112">112</a>.</ToneNote>
        <Section title="Your profile"><Profile /></Section>
      </Page>
    </AppShell>
  )
}
