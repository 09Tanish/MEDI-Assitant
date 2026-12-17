// Clinical review portal (Phase 12 redesign of the 9B page). The API enforces every permission (clinician or
// administrator role, no self-review, checksum match); this page only renders and submits. Nothing is preselected:
// the reviewer must choose a decision and declare a conflict of interest explicitly.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ClipboardCheck } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { EmptyState, ErrorState, Page, PageHeader, Panel } from "@/components/page"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { api, ApiError } from "@/lib/api"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"

const human = (s: string) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase())
interface Consensus { state: string; independent_decisions: number; required_reviewers: number; conflicted_decisions: number }
interface ItemSummary { id: string; title: string; item_type: string; version: number; consensus: Consensus }
interface Decision { reviewer_name: string; qualification: string; decision: string; coi_declared: boolean
  coi_details?: string | null; comments?: string | null }
interface Item extends ItemSummary { content_checksum: string; content: unknown; decisions: Decision[] }

function DecisionForm({ item }: { item: Item }) {
  const qc = useQueryClient()
  const [decision, setDecision] = React.useState("")
  const [coi, setCoi] = React.useState("")
  const [msg, setMsg] = React.useState<string | null>(null)
  const save = useMutation({
    mutationFn: (f: FormData) => api("POST", `/admin/assurance/review-items/${encodeURIComponent(item.id)}/decisions`, {
      decision, reviewer_name: f.get("name"), qualification: f.get("qual"), comments: (f.get("comments") as string) || null,
      coi_declared: coi === "yes", coi_details: coi === "yes" ? f.get("coi_details") : null, content_checksum: item.content_checksum }),
    onSuccess: () => { setMsg("Decision recorded."); qc.invalidateQueries({ queryKey: ["review"] }) },
  })
  return (
    <form className="flex flex-col gap-3 rounded-xl border p-4" onSubmit={(e) => {
      e.preventDefault(); setMsg(null)
      if (!decision) return setMsg("Choose a decision.")
      if (!coi) return setMsg("Declare whether you have a conflict of interest.")
      save.mutate(new FormData(e.currentTarget))
    }}>
      <h3 className="font-semibold">Record your decision</h3>
      <fieldset className="flex flex-col gap-2"><legend className="text-sm font-medium">Your decision</legend>
        <RadioGroup value={decision} onValueChange={setDecision} className="flex flex-wrap gap-4">
          {["approve", "changes_requested", "reject"].map((v) => <div key={v} className="flex min-h-11 items-center gap-2">
            <RadioGroupItem id={`d-${v}`} value={v} /><Label htmlFor={`d-${v}`} className="font-normal">{human(v)}</Label></div>)}
        </RadioGroup></fieldset>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="grid gap-1"><Label htmlFor="r-name">Your name</Label><Input id="r-name" name="name" maxLength={200} required className="min-h-11" /></div>
        <div className="grid gap-1"><Label htmlFor="r-qual">Qualification and registration</Label><Input id="r-qual" name="qual" maxLength={200} required className="min-h-11" /></div>
      </div>
      <div className="grid gap-1"><Label htmlFor="r-comments">Comments (required unless approving)</Label>
        <Textarea id="r-comments" name="comments" rows={3} /></div>
      <fieldset className="flex flex-col gap-2"><legend className="text-sm font-medium">Do you have a conflict of interest? (choose one)</legend>
        <RadioGroup value={coi} onValueChange={setCoi} className="flex gap-4">
          {[["no", "No"], ["yes", "Yes"]].map(([v, l]) => <div key={v} className="flex min-h-11 items-center gap-2">
            <RadioGroupItem id={`coi-${v}`} value={v} /><Label htmlFor={`coi-${v}`} className="font-normal">{l}</Label></div>)}
        </RadioGroup></fieldset>
      {coi === "yes" && <div className="grid gap-1"><Label htmlFor="r-coi">Conflict details</Label>
        <Input id="r-coi" name="coi_details" maxLength={2000} className="min-h-11" /></div>}
      <div aria-live="polite">{(msg || save.isError) && <p role={save.isError ? "alert" : undefined}
        className={cn("text-sm", save.isError && "text-status-critical")}>{save.isError ? (save.error as Error).message : msg}</p>}</div>
      <div><Button type="submit" className="min-h-11" disabled={save.isPending}>Record decision</Button></div>
    </form>
  )
}

function ItemDetail({ id }: { id: string }) {
  const q = useQuery({ queryKey: ["review", "item", id], queryFn: () =>
    api<{ item: Item }>("GET", `/admin/assurance/review-items/${encodeURIComponent(id)}`) })
  if (q.isLoading) return <Skeleton className="h-64" />
  if (q.isError) return <ErrorState error={q.error} what="This review item" />
  const it = q.data!.item, c = it.consensus
  return (
    <div className="flex flex-col gap-4">
      <div><h2 className="text-lg font-semibold">{it.title}</h2><p className="text-sm text-muted-foreground">{human(it.item_type)},
        version {it.version}</p><p className="font-mono text-xs break-all text-muted-foreground">Content checksum {it.content_checksum}</p></div>
      <pre className="max-h-80 overflow-auto rounded-xl border bg-muted/40 p-3 font-mono text-xs">{JSON.stringify(it.content, null, 2)}</pre>
      <p className="text-sm">Consensus: <span className="font-semibold">{human(c.state)}</span> — {c.independent_decisions} independent
        of {c.required_reviewers} required; {c.conflicted_decisions} declared a conflict.</p>
      {!!it.decisions.length && <ul className="flex flex-col gap-1 text-sm">{it.decisions.map((d, i) => <li key={i}>{d.reviewer_name}
        {" "}({d.qualification}): {human(d.decision)}{d.coi_declared ? ` — conflict declared: ${d.coi_details ?? ""}` : ""}
        {d.comments ? ` — ${d.comments}` : ""}</li>)}</ul>}
      <DecisionForm key={it.id + it.decisions.length} item={it} />
    </div>
  )
}

function Portal() {
  const q = useQuery({ queryKey: ["review", "items"], queryFn: () => api<{ items: ItemSummary[] }>("GET", "/admin/assurance/review-items") })
  const [chosen, setChosen] = React.useState<string | null>(null)
  if (q.isLoading) return <Skeleton className="h-64" />
  if (q.isError) return q.error instanceof ApiError && q.error.status === 403
    ? <EmptyState icon={ClipboardCheck} title="Clinician or administrator role needed">Your account does not have the
      role needed for review. Roles are assigned by an administrator, never through registration.</EmptyState>
    : <ErrorState error={q.error} what="Review items" />
  const items = q.data!.items
  if (!items.length) return <EmptyState icon={ClipboardCheck} title="No review items yet" />
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <Panel className="p-2 sm:p-2"><ul className="flex flex-col">{items.map((i) => (
        <li key={i.id}><button type="button" onClick={() => setChosen(i.id)} aria-pressed={chosen === i.id}
          className={cn("flex min-h-11 w-full flex-col items-start gap-1 rounded-lg px-3 py-2 text-left text-sm hover:bg-muted",
            chosen === i.id && "bg-brand-lavender")}>
          <span className="font-medium">{i.title}</span>
          <span className="flex flex-wrap gap-1"><Badge variant="outline">{human(i.item_type)} v{i.version}</Badge>
            <Badge variant="secondary">{human(i.consensus.state)}</Badge></span></button></li>))}</ul></Panel>
      <Panel>{chosen ? <ItemDetail id={chosen} /> : <p className="text-sm text-muted-foreground">Choose an item to review.</p>}</Panel>
    </div>
  )
}

export function ReviewPage({ user }: { user: User }) {
  return (
    <AppShell current="review" title="Clinical review" user={user}>
      <Page wide>
        <PageHeader eyebrow="Clinical" title="Clinical review" description={`Independent review of clinical content and
          configurations. Signed in with roles: ${user.roles.join(", ") || "none"}.`} />
        <Portal />
        <p className="text-xs text-muted-foreground">Prefer the previous layout? <a className="underline" href="/classic/review">Classic review portal</a></p>
      </Page>
    </AppShell>
  )
}
