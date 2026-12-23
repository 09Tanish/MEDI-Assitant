// Staff Workspace (Phase 22, UX-17): work waiting and recorded test results for clinicians and administrators. The two
// are kept apart. Counts and statuses only: no patient, value or file name. Nothing here approves anything.
import { useQuery } from "@tanstack/react-query"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { ToneNote } from "@/components/health/status"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"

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

function Cards({ d }: { d: Record<string, Json> }) {
  return <div className="grid gap-4 md:grid-cols-2">{Object.entries(d).filter(([k]) => k !== "note").map(([k, v]) => (
    <Panel key={k} className="text-sm"><h3 className="mb-2 font-semibold">{words(k)}</h3><Facts v={v} /></Panel>))}</div>
}

export function WorkspaceView({ d }: { d: Workspace }) {
  return (
    <div className="flex flex-col gap-8">
      <Section title="Work waiting" id="work" description={d.operational.note}><Cards d={d.operational} />
        <p className="flex flex-wrap gap-4 text-sm"><a className="inline-flex min-h-11 items-center text-primary underline" href="/review">Open the review queue</a>
          <a className="inline-flex min-h-11 items-center text-primary underline" href="/knowledge/admin">Open evidence review</a></p></Section>
      <Section title="Recorded test results" id="evaluation" description={d.evaluation.note}><Cards d={d.evaluation} />
        <p><a className="inline-flex min-h-11 items-center text-sm text-primary underline" href="/validation">Open validation status</a></p></Section>
      <Section title="Heart-risk methods" id="cardio" description={`${d.cardio_methods.registered} registered, ${d.cardio_methods.approved} approved.`}>
        <Panel><ul className="flex flex-col divide-y text-sm">{d.cardio_methods.methods.map((m) => <li key={m.model_id} className="flex flex-wrap justify-between gap-2 py-2">
          <span>{m.name}</span><span className="text-muted-foreground">{m.approved ? "Approved" : "Not approved"} · {words(m.implementation)}</span></li>)}</ul></Panel></Section>
      <Section title="Illustrations" id="illustrations"><Panel className="text-sm"><Facts v={d.illustrations} /></Panel></Section>
      <Section title="Open weaknesses and hazards" id="weaknesses" description={`${d.safety.open} of ${d.safety.hazards} hazards are open.`}>
        {!d.weaknesses ? <p className="text-sm">The weakness register is not available.</p> : (
          <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label="Weakness register"><table className="w-full min-w-[40rem] text-left text-sm">
            <caption className="sr-only">Weakness register</caption>
            <thead className="bg-muted/60 text-xs text-muted-foreground"><tr>{["Id", "Weakness", "Severity", "Status", "Phase"].map((h) => <th key={h} scope="col" className="px-3 py-2">{h}</th>)}</tr></thead>
            <tbody>{d.weaknesses.items.map((w) => <tr key={w.id} className="border-t"><th scope="row" className="px-3 py-2">{w.id}</th><td className="px-3 py-2">{w.title}</td>
              <td className="px-3 py-2">{w.severity}</td><td className="px-3 py-2">{words(w.status)}</td><td className="px-3 py-2">{w.phases.join(", ") || "Not assigned"}</td></tr>)}</tbody></table></div>)}
      </Section>
    </div>
  )
}

export function WorkspacePage({ user }: { user: User }) {
  const staff = user.roles.some((r) => r === "clinician" || r === "admin")
  const q = useQuery({ queryKey: ["workspace"], enabled: staff, queryFn: ({ signal }) => api<Workspace>("GET", "/admin/experience/workspace", undefined, signal) })
  return (
    <AppShell current="workspace" title="Staff Workspace" user={user}>
      <Page wide>
        <PageHeader eyebrow="Clinical assurance" title="Staff Workspace" description="Review work, recorded evaluations and safety status in one place." />
        {!staff ? <ToneNote tone="missing" title="For clinicians and administrators">Your account does not have access to this page.</ToneNote> : <>
          <ToneNote tone="info" title="Test results are not patient outcomes">Recorded evaluations use synthetic or developer-written material. They are kept
            separate from the live counts.</ToneNote>
          {q.isLoading ? <Skeleton className="h-96" /> : q.isError ? <ErrorState error={q.error} what="The workspace" /> : <WorkspaceView d={q.data!} />}</>}
      </Page>
    </AppShell>
  )
}
