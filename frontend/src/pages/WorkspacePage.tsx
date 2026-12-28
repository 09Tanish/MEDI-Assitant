// Staff Workspace (Phase 22, UX-17): work waiting and recorded test results for clinicians and administrators. The two
// are kept apart. Counts and statuses only: no patient, value or file name. Nothing here approves anything.
import { useQuery } from "@tanstack/react-query"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { ToneNote } from "@/components/health/status"
import { Disclosure } from "@/components/health"
import { DataTable, EmergencyTable, LabTable, NotProven, type Dashboard } from "@/components/evidence"
import { Skeleton } from "@/components/ui/skeleton"
import type { Functions, Suspension } from "@/pages/SuspensionPage"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"

type Json = string | number | boolean | null | undefined | Json[] | { [k: string]: Json }
export interface Workspace {
  note: string
  operational: Record<string, Json> & { note: string }; evaluation: Record<string, Json> & { note: string }
  cardio_methods: { registered: number; approved: number; methods: { model_id: string; name: string; implementation: string; approved: boolean }[] }
  illustrations: { total: number | null; by_review_status: Record<string, number>; by_licence: Record<string, number>; policy: string }
  weaknesses: null | { total: number; by_status: Record<string, number>; items: { id: string; title: string; severity: string; status: string; phases: string[] }[] }
  safety: { hazards: number; open: number; capabilities: Json }
}
const words = (k: string) => { const s = k.replace(/_/g, " "); return s.charAt(0).toUpperCase() + s.slice(1) }
const scalar = (v: Json) => v === null || v === undefined ? "Not measured" : typeof v === "boolean" ? (v ? "Yes" : "No") : String(v)

/** Nested counts as a definition list; long lists are summarised by their length. */
function Facts({ v, depth = 0 }: { v: Json; depth?: number }) {
  if (v === null || typeof v !== "object") return <>{scalar(v)}</>
  if (Array.isArray(v)) return <>{v.every((x) => x === null || typeof x !== "object") && v.length <= 8 ? v.map(scalar).join(", ") || "None" : `${v.length} entries`}</>
  if ("suppressed" in v && "count" in v) return <>{v.suppressed ? "Fewer than 5 (hidden)" : scalar(v.count)}</>
  const e = Object.entries(v)
  if (!e.length) return <>None</>
  return (
    <dl className={depth ? "border-l pl-3" : ""}>{e.map(([k, x]) => {
      const nested = x !== null && typeof x === "object" && !Array.isArray(x) && Object.keys(x).length > 0 && !("suppressed" in x)
      return <div key={k} className={nested ? "py-1" : "flex justify-between gap-4 py-1"}><dt className={nested ? "font-medium" : "text-muted-foreground"}>{words(k)}</dt>
        <dd className="min-w-0 break-words tabular-nums">{depth > 2 && nested ? `${Object.keys(x as object).length} entries` : <Facts v={x} depth={depth + 1} />}</dd></div>
    })}</dl>
  )
}

function Cards({ d, skip }: { d: Record<string, Json>; skip: string[] }) {
  return <div className="grid gap-4 md:grid-cols-2">{Object.entries(d).filter(([k]) => !skip.includes(k)).map(([k, v]) => (
    <Panel key={k} className="text-sm"><h3 className="mb-2 font-semibold">{CARD_TITLES[k] ?? words(k)}</h3><Facts v={v} /></Panel>))}</div>
}
const CARD_TITLES: Record<string, string> = { evidence_documents: "Library documents", data_quality_groups: "Data quality questions",
  extraction: "Report reading" }
const link = "inline-flex min-h-11 items-center text-primary underline"

/** What waits for a person, said in words, before any count. */
function Waiting({ d, incidents, functions, stop }: { d: Workspace; incidents?: number; functions?: Functions; stop?: Suspension }) {
  const by = (d.operational.review_queue as { by_state?: Record<string, number> } | undefined)?.by_state ?? {}
  const open = (by.pending ?? 0) + (by.assigned ?? 0) + (by.under_review ?? 0)
  const locked = functions?.capabilities.filter((c) => !c.all_passed) ?? []
  return (
    <div className="grid gap-3 md:grid-cols-3">
      <Panel><h3 className="font-semibold">Open reviews</h3>
        <p className="mt-1 text-sm">{open ? `${open} items wait for review.` : "No item waits for review."}</p>
        <a className={link} href="/review">Open the review queue</a></Panel>
      <Panel><h3 className="font-semibold">Incidents</h3>
        <p className="mt-1 text-sm">{incidents === undefined ? "Only administrators see incident reports."
          : incidents ? `${incidents} new incident reports wait to be sorted.` : "No new incident report."}</p>
        <a className={link} href="/validation">Report a safety concern</a></Panel>
      <Panel><h3 className="font-semibold">Locks</h3>
        <p className="mt-1 text-sm">{!stop ? "The state of the emergency stop is not known." : stop.suspended
          ? "The service or a part of it is switched off." : "Nothing is switched off by the emergency stop."}</p>
        <p className="text-sm">{!functions ? "The release state is not known." : `${locked.length} of ${functions.capabilities.length} functions have not passed their release gates and are closed in production.`}</p>
        {!!locked.length && <Disclosure label="Which functions">
          <ul className="list-disc pl-5 text-sm">{locked.map((c) => <li key={c.capability}>{c.name}</li>)}</ul></Disclosure>}
        <a className={link} href="/suspension">Open the emergency stop</a></Panel>
    </div>
  )
}

export function WorkspaceView({ d, incidents, functions, stop }: { d: Workspace; incidents?: number; functions?: Functions; stop?: Suspension }) {
  const results = d.evaluation as unknown as Partial<Dashboard>
  return (
    <div className="flex flex-col gap-8">
      <Section title="Work waiting" id="work" description={d.operational.note}>
        <Waiting d={d} incidents={incidents} functions={functions} stop={stop} />
        <Disclosure label="All counts"><Cards d={d.operational} skip={["note"]} /></Disclosure>
        <p><a className={cn(link, "text-sm")} href="/knowledge/admin">Open evidence review</a></p></Section>
      <Section title="Test results and their limits" id="evaluation">
        <NotProven><p>{d.evaluation.note}</p><p>The sets were not labelled by clinicians, and no study with patients or users has been done.</p></NotProven>
        {results.emergency && <><h3 className="font-semibold">Emergency detection</h3><EmergencyTable d={results as Dashboard} /></>}
        {results.lab_extraction && <><h3 className="font-semibold">Reading of laboratory reports</h3><LabTable d={results as Dashboard} /></>}
        <p><a className={cn(link, "text-sm")} href="/validation">Open validation status</a></p></Section>
      <Section title="Registers" id="registers" description={`${d.safety.open} of ${d.safety.hazards} hazards are open. ${d.cardio_methods.approved} of ${d.cardio_methods.registered} heart-risk methods are approved.`}>
        <Disclosure label="Heart-risk methods"><ul className="flex flex-col divide-y text-sm">{d.cardio_methods.methods.map((m) => <li key={m.model_id} className="flex flex-wrap justify-between gap-2 py-2">
          <span>{m.name}</span><span className="text-muted-foreground">{m.approved ? "Approved" : "Not approved"} · {words(m.implementation)}</span></li>)}</ul></Disclosure>
        <Disclosure label="Drawings"><div className="text-sm"><Facts v={d.illustrations} /></div></Disclosure>
        <Disclosure label="Known weaknesses">
          {!d.weaknesses ? <p className="text-sm">The weakness register is not available.</p> : <DataTable caption="Weakness register"
            head={["Id", "Weakness", "Severity", "Status"]} rows={d.weaknesses.items.map((w) => [w.id, w.title, w.severity, words(w.status)])} />}
        </Disclosure>
      </Section>
    </div>
  )
}

export function WorkspacePage({ user }: { user: User }) {
  const staff = user.roles.some((r) => r === "clinician" || r === "admin")
  const q = useQuery({ queryKey: ["workspace"], enabled: staff, queryFn: ({ signal }) => api<Workspace>("GET", "/admin/experience/workspace", undefined, signal) })
  const incidents = useQuery({ queryKey: ["workspace", "incidents"], enabled: user.roles.includes("admin"),
    queryFn: () => api<{ total?: number }>("GET", "/admin/assurance/incidents?status=new&page=1&per_page=1") })
  const functions = useQuery({ queryKey: ["release-status"], enabled: staff, queryFn: () => api<Functions>("GET", "/assurance/release-status") })
  const stop = useQuery({ queryKey: ["suspension"], enabled: staff, queryFn: () => api<Suspension>("GET", "/admin/service/suspension") })
  return (
    <AppShell current="workspace" title="Staff Workspace" user={user}>
      <Page wide>
        <PageHeader eyebrow="Clinical assurance" title="Staff Workspace" description="What waits for a person, what is locked, and what has been tested." />
        {!staff ? <ToneNote tone="missing" title="For clinicians and administrators">Your account does not have access to this page.</ToneNote> : <>
          {q.isLoading ? <Skeleton className="h-96" /> : q.isError ? <ErrorState error={q.error} what="The workspace" /> : <WorkspaceView d={q.data!} incidents={incidents.data?.total} functions={functions.data} stop={stop.data} />}</>}
      </Page>
    </AppShell>
  )
}
