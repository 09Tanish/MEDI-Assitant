// Clinical review (UX-10). Urgent texts first, filters, the text beside its source, and one decision at a time with
// nothing preselected. The API enforces every rule (roles, verified qualification, two different people, the other
// reviewer's decision hidden until both are in, a third person for a disagreement); this page only shows and submits.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ClipboardCheck, Siren } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { EmptyState, ErrorState, Page, PageHeader, Panel } from "@/components/page"
import { PAGE_SIZE, Pager } from "@/components/evidence"
import { Disclosure, StatePanel } from "@/components/health"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Textarea } from "@/components/ui/textarea"
import { api, ApiError } from "@/lib/api"
import { useTexts, type Values } from "@/i18n/page"
import { review } from "@/i18n/pages/review"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"

const human = (s: string) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase())
interface Consensus { state: string; independent_decisions: number; required_reviewers: number; conflicted_decisions: number }
export interface ItemSummary { id: string; title: string; heading: string; kind: string; item_type: string; version: number
  status: string; urgent: boolean; topics: string[]; consensus: Consensus; mine: { decided: boolean; assigned: boolean } }
interface Decision { reviewer_name: string; qualification: string; decision: string; coi_declared: boolean; kind: string
  coi_details?: string | null; comments?: string | null }
export interface Source { source_id: string; title: string; organization: string; url: string | null; publication_date: string | null
  retrieval_date: string | null; guideline_version: string | null; license: string | null }
export interface Item extends ItemSummary { content_checksum: string; content: unknown; source: Source | null
  decisions_hidden: boolean; decisions: Decision[] }

/** The one place that reads the review list, so that a paged and filtered endpoint can replace it. */
export const loadReviewList = () => api<{ items: ItemSummary[] }>("GET", "/admin/assurance/review-items")

export type StateKey = "waiting" | "differ" | "finished" | "closed"
type TextKey = keyof typeof review.texts
const STATES: Record<StateKey, TextKey> = { waiting: "waiting", differ: "differ", finished: "finished", closed: "closedWithout" }
/** The state for sorting and filtering, and the text (with its values) that says it. */
export function stateOf(i: Pick<ItemSummary, "status" | "consensus">): { key: StateKey; text: TextKey; values?: Values } {
  const c = i.consensus
  if (c.state === "withdrawn") return { key: "closed", text: "withdrawn" }
  if (c.state === "disagreement_needs_adjudication") return i.status === "open"
    ? { key: "differ", text: "thirdDecides" } : { key: "closed", text: STATES.closed }
  if (c.state === "awaiting_reviews") return i.status === "open"
    ? { key: "waiting", text: "waitingCount", values: { n: c.independent_decisions, required: c.required_reviewers } }
    : { key: "closed", text: STATES.closed }
  return { key: "finished", text: ({ agreed_approve: "approvedResult", agreed_reject: "rejectedResult",
    agreed_changes_requested: "changesResult" } as Record<string, TextKey>)[c.state] ?? STATES.finished }
}
export interface Filters { kind: string; topic: string; state: string; mine: boolean }
const ORDER: Record<StateKey, number> = { differ: 0, waiting: 1, finished: 2, closed: 3 }
/** Filtered and sorted: urgent first, then what still needs a person, then by name. "Urgent" comes from the server. */
export function arrange(items: ItemSummary[], f: Filters): ItemSummary[] {
  return items.filter((i) => (!f.kind || i.kind === f.kind) && (!f.topic || i.topics.includes(f.topic))
    && (!f.state || stateOf(i).key === f.state) && (!f.mine || i.mine.decided || i.mine.assigned))
    .sort((a, b) => Number(b.urgent) - Number(a.urgent) || ORDER[stateOf(a).key] - ORDER[stateOf(b).key]
      || a.heading.localeCompare(b.heading))
}

const sel = "min-h-11 w-full min-w-0 rounded-md border border-input bg-background px-3 text-sm"
function Filter({ id, label, value, onChange, options }: { id: string; label: string; value: string; onChange: (v: string) => void
  options: [string, string][] }) {
  const { t } = useTexts(review)
  return (
    <div className="grid min-w-0 gap-1"><Label htmlFor={id}>{label}</Label>
      <select id={id} className={sel} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">{t("all")}</option>{options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
  )
}

/** Stored content in plain rows. Long texts and passages keep their words; nothing is rewritten. */
function Stored({ value }: { value: unknown }): React.ReactNode {
  const { t } = useTexts(review)
  if (value === null || value === undefined || value === "") return <span className="text-muted-foreground">{t("notStated")}</span>
  if (typeof value === "boolean") return value ? t("yes") : t("no")
  if (typeof value !== "object") return <span className="whitespace-pre-wrap">{String(value)}</span>
  if (Array.isArray(value)) return value.length ? <ul className="flex flex-col gap-2">{value.map((v, i) => <li key={i}><Stored value={v} /></li>)}</ul>
    : <span className="text-muted-foreground">{t("none")}</span>
  return <dl className="flex flex-col gap-2">{Object.entries(value).filter(([k]) => k !== "task_id").map(([k, v]) => (
    <div key={k} className="min-w-0"><dt className="font-medium">{human(k)}</dt><dd className="min-w-0 break-words"><Stored value={v} /></dd></div>))}</dl>
}

function SourceBox({ source }: { source: Source | null }) {
  const { t } = useTexts(review)
  if (!source) return <StatePanel state="not_known" as="h4" title={t("noSource")}>{t("noSourceText")}</StatePanel>
  const rows: [string, string | null][] = [[t("publisher"), source.organization], [t("published"), source.publication_date],
    [t("guidelineVersion"), source.guideline_version], [t("retrieved"), source.retrieval_date], [t("licence"), source.license]]
  return (
    <div className="flex flex-col gap-2 text-sm">
      <p className="font-medium break-words">{source.url ? <a className="text-primary underline" href={source.url} target="_blank"
        rel="noopener noreferrer">{source.title}</a> : source.title}</p>
      <dl className="flex flex-col gap-1">{rows.map(([k, v]) => <div key={k}><dt className="inline text-muted-foreground">{k}: </dt>
        <dd className="inline break-words">{v || t("notStatedSource")}</dd></div>)}</dl>
    </div>
  )
}

const CHOICES = [["approve", "approve"], ["changes_requested", "changesNeeded"], ["reject", "reject"]] as const
function DecisionForm({ item, onRecorded }: { item: Item; onRecorded: () => void }) {
  const { t } = useTexts(review)
  const qc = useQueryClient()
  const [decision, setDecision] = React.useState("")
  const [coi, setCoi] = React.useState("")
  const [reason, setReason] = React.useState("")
  const [details, setDetails] = React.useState("")
  const [msg, setMsg] = React.useState<TextKey | null>(null)
  const settle = stateOf(item).key === "differ"
  const save = useMutation({
    mutationFn: () => api("POST", `/admin/assurance/review-items/${encodeURIComponent(item.id)}/decisions`, {
      decision, comments: reason.trim(), coi_declared: coi === "yes", coi_details: coi === "yes" ? details : null,
      content_checksum: item.content_checksum }),
    onSuccess: () => { onRecorded(); return qc.invalidateQueries({ queryKey: ["review"] }) },
  })
  return (
    <form className="flex flex-col gap-3 rounded-xl border p-4" noValidate onSubmit={(e) => {
      e.preventDefault()
      const missing = !decision ? "chooseDecision" : !reason.trim() ? "writeReason"
        : !coi ? "sayConflict" : coi === "yes" && !details.trim() ? "describeConflict" : null
      setMsg(missing)
      if (!missing) save.mutate()
    }}>
      <h3 className="font-semibold">{settle ? t("settle") : t("recordYours")}</h3>
      <p className="text-sm text-muted-foreground">{t("fromQualification")}</p>
      <fieldset className="flex flex-col gap-1"><legend className="text-sm font-medium">{t("yourDecision")}</legend>
        <RadioGroup value={decision} onValueChange={setDecision} className="flex flex-wrap gap-x-4 gap-y-1">
          {CHOICES.map(([v, l]) => <div key={v} className="flex min-h-11 items-center gap-2">
            <RadioGroupItem id={`d-${v}`} value={v} /><Label htmlFor={`d-${v}`} className="font-normal">{t(l)}</Label></div>)}
        </RadioGroup></fieldset>
      <div className="grid gap-1"><Label htmlFor="r-reason">{t("reason")}</Label>
        <Textarea id="r-reason" rows={3} maxLength={5000} required value={reason} onChange={(e) => setReason(e.target.value)} /></div>
      <fieldset className="flex flex-col gap-1"><legend className="text-sm font-medium">{t("conflictQuestion")}</legend>
        <RadioGroup value={coi} onValueChange={setCoi} className="flex gap-4">
          {([["no", "no"], ["yes", "yes"]] as const).map(([v, l]) => <div key={v} className="flex min-h-11 items-center gap-2">
            <RadioGroupItem id={`coi-${v}`} value={v} /><Label htmlFor={`coi-${v}`} className="font-normal">{t(l)}</Label></div>)}
        </RadioGroup></fieldset>
      {coi === "yes" && <div className="grid gap-1"><Label htmlFor="r-coi">{t("conflictDetails")}</Label>
        <Textarea id="r-coi" rows={2} maxLength={2000} value={details} onChange={(e) => setDetails(e.target.value)} /></div>}
      <div aria-live="polite">{save.isError ? <p role="alert" className="text-sm text-status-critical">{(save.error as Error).message}</p>
        : msg && <p className="text-sm font-medium">{t(msg)}</p>}</div>
      <div><Button type="submit" className="min-h-11" disabled={save.isPending}>{t("record")}</Button></div>
    </form>
  )
}

function ItemDetail({ id, canDecide, onBack }: { id: string; canDecide: boolean; onBack: () => void }) {
  const { t, rich } = useTexts(review)
  const [recorded, setRecorded] = React.useState(false)
  const q = useQuery({ queryKey: ["review", "item", id], queryFn: () =>
    api<{ item: Item }>("GET", `/admin/assurance/review-items/${encodeURIComponent(id)}`) })
  const title = React.useRef<HTMLHeadingElement>(null)
  const loaded = !!q.data
  React.useEffect(() => { if (loaded) title.current?.focus() }, [loaded])
  const back = <Button variant="outline" className="min-h-11 self-start lg:hidden" onClick={onBack}>{t("backToList")}</Button>
  if (q.isLoading) return <div className="flex flex-col gap-3">{back}<StatePanel state="loading" /></div>
  if (q.isError) return <div className="flex flex-col gap-3">{back}<ErrorState error={q.error} what={t("whatItem")} /></div>
  const it = q.data!.item, c = it.consensus, st = stateOf(it)
  const open = st.key === "waiting" || st.key === "differ"
  return (
    <div className="flex min-w-0 flex-col gap-4">
      {back}
      <div>
        <h2 ref={title} tabIndex={-1} className="text-lg font-semibold break-words">{it.heading}</h2>
        <p className="text-sm text-muted-foreground">{t("kindVersion", { kind: human(it.kind), version: it.version })}</p>
        <p className="mt-1 flex flex-wrap gap-2">{it.urgent && <Badge variant="outline" className="border-emergency-strong text-emergency-strong">
          <Siren aria-hidden="true" />{t("urgentContent")}</Badge>}<Badge variant="secondary" className="whitespace-normal">{t(st.text, st.values)}</Badge></p>
      </div>
      <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
        <section aria-labelledby="to-review" className="min-w-0 rounded-xl border p-3">
          <h3 id="to-review" className="mb-2 font-semibold">{t("whatYouReview")}</h3>
          <div className="max-h-96 overflow-auto text-sm" tabIndex={0} role="region" aria-label={t("storedContent")}>
            <Stored value={it.content} /></div>
        </section>
        <section aria-labelledby="its-source" className="min-w-0 rounded-xl border p-3">
          <h3 id="its-source" className="mb-2 font-semibold">{t("itsSource")}</h3><SourceBox source={it.source} />
        </section>
      </div>
      <Disclosure label={t("technical")}><p className="font-mono text-xs break-all">{t("checksum", { checksum: it.content_checksum })}</p></Disclosure>
      <section aria-labelledby="decisions" className="flex flex-col gap-2">
        <h3 id="decisions" className="font-semibold">{t("decisions")}</h3>
        <p className="text-sm">{t("recorded", { n: c.independent_decisions, required: c.required_reviewers })}
          {c.conflicted_decisions > 0 && ` ${t("conflicted", { n: c.conflicted_decisions })}`}</p>
        {it.decisions_hidden && <p className="text-sm">{t("hidden")}</p>}
        {!!it.decisions.length && <ul className="flex flex-col gap-2 text-sm">{it.decisions.map((d, i) => {
          const choice = CHOICES.find(([v]) => v === d.decision)?.[1]
          return <li key={i} className="rounded-lg border p-3 break-words"><p className="font-medium">{rich("decisionBy", { name: d.reviewer_name,
            qualification: d.qualification, choice: choice ? t(choice) : human(d.decision) })}{d.kind === "adjudication" && ` ${t("settledIt")}`}</p>
            {d.coi_declared && <p>{t("declared", { details: d.coi_details ?? "" })}</p>}{d.comments && <p className="whitespace-pre-wrap">{d.comments}</p>}</li> })}</ul>}
      </section>
      <div aria-live="polite">{recorded && <p className="text-sm font-medium">{t("decisionRecorded")}</p>}</div>
      {!open ? <p className="text-sm">{t("noFurther")}</p>
        : it.mine.decided ? <p className="text-sm">{st.key === "differ" ? t("decidedDiffer") : t("decidedWait")}</p>
        : !canDecide ? <p className="text-sm">{t("onlyQualified")}</p>
        : <DecisionForm key={it.id} item={it} onRecorded={() => setRecorded(true)} />}
    </div>
  )
}

function Portal({ user }: { user: User }) {
  const { t, rich } = useTexts(review)
  const q = useQuery({ queryKey: ["review", "items"], queryFn: loadReviewList })
  const [chosen, setChosen] = React.useState<string | null>(null)
  const [f, setF] = React.useState<Filters>({ kind: "", topic: "", state: "", mine: false })
  const [page, setPage] = React.useState(1)
  const set = (change: Partial<Filters>) => { setF({ ...f, ...change }); setPage(1) }
  if (q.isLoading) return <StatePanel state="loading" />
  if (q.isError) return q.error instanceof ApiError && q.error.status === 403
    ? <EmptyState icon={ClipboardCheck} title={t("roleNeeded")}>{t("roleNeededText")}</EmptyState>
    : <ErrorState error={q.error} what={t("whatItems")} />
  const items = q.data!.items
  if (!items.length) return <EmptyState icon={ClipboardCheck} title={t("noItems")} />
  const found = arrange(items, f)
  const open = items.filter((i) => ["waiting", "differ"].includes(stateOf(i).key))
  const urgent = open.filter((i) => i.urgent).length
  const shown = found.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm">{rich("urgentOf", { urgent: <strong>{t("urgentCount", { n: urgent })}</strong>, open: open.length })}
        {" "}{t("finishedOf", { n: items.filter((i) => stateOf(i).key === "finished").length, total: items.length })}</p>
      <div className={cn("grid grid-cols-2 gap-3 md:grid-cols-4", chosen && "max-lg:hidden")}>
        <Filter id="f-kind" label={t("kind")} value={f.kind} onChange={(kind) => set({ kind })}
          options={[...new Set(items.map((i) => i.kind))].sort().map((k) => [k, human(k)])} />
        <Filter id="f-topic" label={t("topic")} value={f.topic} onChange={(topic) => set({ topic })}
          options={[...new Set(items.flatMap((i) => i.topics))].sort().map((k) => [k, human(k)])} />
        <Filter id="f-state" label={t("state")} value={f.state} onChange={(state) => set({ state })}
          options={Object.entries(STATES).map(([k, v]) => [k, t(v)])} />
        <div className="flex min-h-11 items-center gap-2 self-end"><Checkbox id="f-mine" className="size-5" checked={f.mine}
          onCheckedChange={(v) => set({ mine: v === true })} /><Label htmlFor="f-mine">{t("onlyMine")}</Label></div>
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <Panel className={cn("flex flex-col gap-2 p-2 sm:p-2", chosen && "max-lg:hidden")}>
          <p className="px-2 text-sm text-muted-foreground" role="status">{t("shown", { n: found.length })}</p>
          <ul className="flex flex-col">{shown.map((i) => (
            <li key={i.id}><button type="button" onClick={() => setChosen(i.id)} aria-pressed={chosen === i.id}
              className={cn("flex min-h-11 w-full min-w-0 flex-col items-start gap-1 rounded-lg border-l-4 border-transparent px-3 py-2 text-left text-sm hover:bg-muted",
                i.urgent && "border-l-emergency-strong", chosen === i.id && "bg-muted")}>
              <span className="font-medium break-words">{i.heading}</span>
              <span className="text-muted-foreground">{i.urgent && <span className="font-semibold text-foreground">{t("urgentMark")} </span>}{
                t("row", { kind: human(i.kind), version: i.version, state: t(stateOf(i).text, stateOf(i).values) })}{
                i.mine.decided ? ` ${t("youDecided")}` : i.mine.assigned ? ` ${t("assignedYou")}` : ""}</span>
            </button></li>))}</ul>
          <Pager page={page} size={PAGE_SIZE} total={found.length} onPage={setPage} what={t("pagerItems")} />
        </Panel>
        <Panel className={cn(!chosen && "max-lg:hidden")}>{chosen
          ? <ItemDetail key={chosen} id={chosen} canDecide={user.roles.includes("clinician")} onBack={() => setChosen(null)} />
          : <p className="text-sm text-muted-foreground">{t("chooseItem")}</p>}</Panel>
      </div>
    </div>
  )
}

export function ReviewPage({ user }: { user: User }) {
  const { t } = useTexts(review)
  return (
    <AppShell current="review" title={t("title")} user={user}>
      <Page wide>
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("pageText")} />
        <Portal user={user} />
      </Page>
    </AppShell>
  )
}
