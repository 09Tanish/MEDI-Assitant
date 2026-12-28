// Knowledge administration (Phase 12 redesign of the PR 8 admin page). For administrators and clinicians; the API
// enforces each permission (imports and submissions are administrator-only; claim decisions are clinician-only).
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { LibraryBig } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { EmptyState, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { DataTable, NotProven, human } from "@/components/evidence"
import { Button } from "@/components/ui/button"
import {
  Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { api, ApiError } from "@/lib/api"
import type { User } from "@/lib/types"

export type Obj = Record<string, unknown>
const safeUrl = (u?: unknown) => (typeof u === "string" && /^https?:\/\//i.test(u) ? u : null)
const kvRows = (o?: Record<string, unknown> | null) => Object.entries(o ?? {}).map(([k, v]) => [human(k), String(v)])

function Loader<T>({ path, children, what }: { path: string; what: string; children: (d: T) => React.ReactNode }) {
  const q = useQuery({ queryKey: ["kadmin", path], queryFn: () => api<T>("GET", path) })
  if (q.isLoading) return <Skeleton className="h-40" />
  if (q.isError) return <ErrorState error={q.error} what={what} />
  return <>{children(q.data!)}</>
}

function StatusTab({ admin }: { admin: boolean }) {
  const imp = useMutation({ mutationFn: () => api<{ result: unknown }>("POST", "/admin/knowledge/corpus/import", {}) })
  return (
    <Loader<Obj & { health: Obj; sources_total: number; corpus_files: number }> path="/admin/knowledge/corpus" what="Corpus status">
      {(d) => {
        const h = d.health as { ready?: boolean; semantic_model?: boolean; embedding_model?: string; vector_store_ok?: boolean
          documents?: { approved?: number; pending_review?: number } }
        return <div className="flex flex-col gap-4">
          <p className="text-sm">Sources in register: {d.sources_total ?? "–"} · corpus files: {d.corpus_files}</p>
          <p className="text-sm text-muted-foreground">Index: {h.ready ? "ready" : "not ready"} · embedding model: {h.semantic_model
            ? h.embedding_model : "none (keyword retrieval only)"} · vector store: {h.vector_store_ok ? "ok" : "unavailable"} · documents
            approved {h.documents?.approved ?? 0}, pending review {h.documents?.pending_review ?? 0}</p>
          <div className="grid gap-3 lg:grid-cols-3">{([["Acquisition", "sources_by_acquisition_status"], ["Licensing",
            "sources_by_licensing_status"], ["Category", "sources_by_category"]] as const).map(([t, k]) => (
            <div key={k}><h3 className="mb-1 text-sm font-semibold">{t}</h3>
              <DataTable caption={t} head={[k === "sources_by_category" ? "Category" : "Status", "Sources"]} rows={kvRows(d[k] as Obj)} /></div>))}</div>
          {admin && <div className="flex flex-wrap items-center gap-3"><Button variant="outline" className="min-h-11"
            disabled={imp.isPending} onClick={() => imp.mutate()}>Import shipped corpus (incremental)</Button>
            <span aria-live="polite" className="text-sm">{imp.isError ? (imp.error as Error).message : imp.data
              ? `Import finished: ${JSON.stringify(imp.data.result)}` : ""}</span></div>}
        </div>
      }}
    </Loader>
  )
}

function ClaimDecision({ c, onDone }: { c: Obj; onDone: () => void }) {
  const [dec, setDec] = React.useState<"approved" | "rejected">("approved")
  const [name, setName] = React.useState("")
  const m = useMutation({ mutationFn: () => api("POST", `/admin/knowledge/claims/${encodeURIComponent(String(c.claim_key))}/review`,
    { decision: dec, reviewer_name: name, statement_sha: c.statement_sha }), onSuccess: onDone })
  return (
    <Dialog>
      <div className="flex gap-1">{(["approved", "rejected"] as const).map((d) => <DialogTrigger key={d} asChild>
        <Button variant="outline" className="min-h-11" onClick={() => setDec(d)}>{d === "approved" ? "Approve" : "Reject"}</Button>
      </DialogTrigger>)}</div>
      <DialogContent>
        <DialogHeader><DialogTitle>{dec === "approved" ? "Approve" : "Reject"} this statement?</DialogTitle>
          <DialogDescription>{String(c.statement)}</DialogDescription></DialogHeader>
        <div className="grid gap-1"><Label htmlFor="kc-name">Reviewer name and qualification</Label>
          <Input id="kc-name" className="min-h-11" value={name} onChange={(e) => setName(e.target.value)} /></div>
        {m.isError && <p role="alert" className="text-sm text-status-critical">{(m.error as Error).message}</p>}
        <DialogFooter><DialogClose asChild><Button variant="outline" className="min-h-11">Cancel</Button></DialogClose>
          <Button className="min-h-11" disabled={!name.trim() || m.isPending} onClick={() => m.mutate()}>Record decision</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ReviewTab({ clinician }: { clinician: boolean }) {
  const qc = useQueryClient()
  return <div className="flex flex-col gap-6">
    <Loader<{ count: number; documents: Obj[] }> path="/admin/knowledge/documents?review_status=pending_review" what="Pending documents">
      {(d) => <Section title={`Documents pending review: ${d.count}`}>{d.documents.length ? <DataTable caption="Pending documents"
        head={["Document", "Version", "Organisation", "Chunks"]} rows={d.documents.map((x) => [`${x.title} (${x.doc_key})`,
          String(x.version), String(x.organization ?? ""), String(x.chunk_count)])} /> : <p className="text-sm text-muted-foreground">None.</p>}</Section>}
    </Loader>
    <Loader<{ claims: Obj[] }> path="/admin/knowledge/claims?claim_type=emergency_action" what="Pathway statements">
      {(d) => <Section title="Cardiac arrest pathway statements">{d.claims.length ? <DataTable caption="Pathway statements"
        head={["Statement", "Source", "Verified in source", "Status", ""]} rows={d.claims.map((c) => [String(c.statement),
          `${c.source_id} · ${c.location ?? ""}`, c.verified_in_source ? "Yes" : "NO", human(String(c.review_status)),
          clinician ? <ClaimDecision c={c} onDone={() => qc.invalidateQueries({ queryKey: ["kadmin"] })} /> : "Clinician only"])} />
        : <p className="text-sm text-muted-foreground">No statements recorded.</p>}</Section>}
    </Loader>
  </div>
}

function IssuesTab() {
  return <div className="flex flex-col gap-6">
    <Loader<{ errors: Obj[] }> path="/admin/knowledge/errors" what="Ingestion errors">{(d) => <Section title="Ingestion errors">
      <DataTable caption="Ingestion errors" head={["Stage", "Source", "Code", "Message", "When"]} rows={d.errors.map((e) =>
        [String(e.stage), String(e.source_id), String(e.error_code), String(e.message), String(e.occurred_at)])} /></Section>}</Loader>
    <Loader<{ count: number; note?: string; duplicate_groups: { text_sha: string; chunks: { doc_key: string; section?: string }[] }[] }>
      path="/admin/knowledge/duplicates" what="Duplicates">{(d) => <Section title="Possible duplicates" description={`${d.count ?? 0} group(s). ${d.note ?? ""}`}>
      <DataTable caption="Duplicates" head={["Text hash", "Documents (section)"]} rows={(d.duplicate_groups ?? []).map((x) =>
        [x.text_sha.slice(0, 12), x.chunks.map((c) => c.doc_key + (c.section ? ` (${c.section})` : "")).join("; ")])} /></Section>}</Loader>
    <Loader<{ blocked_or_failed_sources: Obj[]; requested_not_acquired?: unknown; least_covered_conditions?: { name: string
      counts: { complete: number; partial: number; missing: number } }[] }> path="/admin/knowledge/gaps" what="Gaps">{(d) => <>
      <Section title="Blocked or failed sources"><DataTable caption="Blocked sources" head={["Source", "Status", "Licence", "Reason"]}
        rows={d.blocked_or_failed_sources.map((b) => [String(b.title), String(b.status), String(b.licensing_status), String(b.reason)])} /></Section>
      {!!d.least_covered_conditions?.length && <Section title="Least-covered conditions"><DataTable caption="Least covered"
        head={["Condition", "Covered", "Partly", "Missing"]} rows={d.least_covered_conditions.slice(0, 20).map((c) => [c.name,
          String(c.counts.complete), String(c.counts.partial), String(c.counts.missing)])} /></Section>}
    </>}</Loader>
  </div>
}

function ExpansionTab() {
  return <Loader<{ registry?: { documents: number; chunks: number; review_status?: Obj }; acquisition?: Obj
    backlog?: { summary: Obj & { open_items: number }; top_items: Obj[] }; review_packages?: Record<string, Obj> }>
    path="/admin/knowledge/expansion" what="Expansion">{(d) => <div className="flex flex-col gap-6">
      <Section title="Corpus and review"><DataTable caption="Corpus" head={["Item", "Count"]} rows={[
        ["Registry documents", String(d.registry?.documents ?? "–")], ["Chunks", String(d.registry?.chunks ?? "–")],
        ...kvRows(d.registry?.review_status).map(([k, v]) => [`Review: ${k}`, v]),
        ...kvRows(d.acquisition).map(([k, v]) => [`Acquisition: ${k}`, v])]} /></Section>
      {d.backlog && <Section title="Research backlog (highest priority first)" description={`${d.backlog.summary.open_items} open items.`}>
        <DataTable caption="Backlog" head={["Rank", "Condition", "Dimension", "Status", "Specialty", "Score"]} rows={d.backlog.top_items.map((i) =>
          [String(i.rank), String(i.condition), human(String(i.dimension)), String(i.status), String(i.specialty), String(i.priority_score)])} /></Section>}
      {d.review_packages && <Section title="Clinical review packages (all pending review)"><DataTable caption="Review packages"
        head={["Specialty", "Sources", "Emergency relevant", "India specific", "Status"]} rows={Object.entries(d.review_packages).map(([k, v]) =>
          [human(k), String(v.sources), String(v.emergency_relevant), String(v.india_specific), human(String(v.review_status))])} /></Section>}
    </div>}</Loader>
}

async function uploadDoc(form: HTMLFormElement) {
  const { csrf_token } = await api<{ csrf_token: string }>("GET", "/auth/csrf")
  const fd = new FormData(form)
  for (const k of [...fd.keys()]) if (fd.get(k) === "") fd.delete(k)
  const res = await fetch("/api/v1/admin/knowledge/documents", { method: "POST", body: fd, credentials: "same-origin",
    headers: { "X-CSRF-Token": csrf_token, Accept: "application/json" } })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(data.error || data.message || "Upload failed", res.status, data.code)
  return data as { outcome: string; document: { review_status: string; chunk_count: number } }
}

function SubmitTab({ admin }: { admin: boolean }) {
  const up = useMutation({ mutationFn: uploadDoc })
  const cand = useMutation({ mutationFn: (body: Obj) => api<{ note: string; source_id: string }>("POST", "/admin/knowledge/source-candidates", body) })
  if (!admin) return <p className="text-sm">Only administrators can submit sources.</p>
  const field = (n: string, l: string, req = false, prefix = "u") => <div key={n} className="grid gap-1"><Label htmlFor={`${prefix}-${n}`}>{l}</Label>
    <Input id={`${prefix}-${n}`} name={n} required={req} className="min-h-11" /></div>
  return <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
    <Panel><h3 className="font-semibold">Upload a permitted document</h3><p className="mb-3 text-sm text-muted-foreground">Upload only
      documents whose licence permits storage. The file is parsed safely, screened for embedded instructions and stored as pending
      review: it is never used in production until a clinician approves it.</p>
      <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); up.mutate(e.currentTarget) }}>
        <div className="grid gap-1"><Label htmlFor="u-file">File (PDF, HTML, Markdown or text)</Label>
          <Input id="u-file" name="file" type="file" required accept=".pdf,.html,.htm,.md,.txt" className="min-h-11" /></div>
        <div className="grid gap-3 sm:grid-cols-2">{field("title", "Title", true)}{field("organization", "Organisation", true)}
          {field("license", "Licence (e.g. CC BY 4.0)", true)}{field("source_url", "Source URL")}
          {field("publication_date", "Publication date (YYYY-MM-DD)")}{field("category", "Category")}</div>
        <div><Button type="submit" className="min-h-11" disabled={up.isPending}>Upload for review</Button></div>
        <p aria-live="polite" className="text-sm">{up.isError ? (up.error as Error).message : up.data ? `Stored as ${up.data.document.review_status} (${
          up.data.outcome}, ${up.data.document.chunk_count} chunks).` : ""}</p>
      </form></Panel>
    <Panel><h3 className="font-semibold">Record a source candidate (not fetched)</h3><p className="mb-3 text-sm text-muted-foreground">A
      submitted URL is checked against the fetch allowlist and private-network rules but is NOT fetched. Its licence must be verified
      before acquisition.</p>
      <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); cand.mutate(Object.fromEntries(new FormData(e.currentTarget).entries())) }}>
        <div className="grid gap-3 sm:grid-cols-2">{field("url", "URL", true, "f")}{field("title", "Title", true, "f")}
          {field("organization", "Organisation", true, "f")}{field("category", "Category (e.g. cardiovascular)", true, "f")}</div>
        <div><Button type="submit" className="min-h-11" disabled={cand.isPending}>Record candidate</Button></div>
        <p aria-live="polite" className="text-sm">{cand.isError ? (cand.error as Error).message : cand.data ? `${cand.data.note} (${cand.data.source_id})` : ""}</p>
      </form></Panel>
  </div>
}

export function KnowledgeAdminPage({ user }: { user: User }) {
  const admin = user.roles.includes("admin"), clinician = user.roles.includes("clinician")
  return (
    <AppShell current="knowledge-admin" title="Knowledge admin" user={user}>
      <Page wide>
        <PageHeader eyebrow="Administration" title="Knowledge administration" description={`Sources, coverage and review for the
          medical knowledge base. Signed in with role(s): ${user.roles.join(", ") || "none"}.`} />
        <NotProven><p>A source in this library is not thereby correct, current or approved. Coverage counts say that a text was
          found, not that it is right. Only a finished review by clinicians says that a text was checked.</p></NotProven>
        {!admin && !clinician ? <EmptyState icon={LibraryBig} title="Administrator or clinician role needed">This page is for
          administrators and clinicians.</EmptyState> : (
          <Tabs defaultValue="status" className="gap-4">
            <TabsList className="flex h-auto w-full flex-wrap justify-start group-data-[orientation=horizontal]/tabs:h-auto">{[["status", "Status"], ["register", "Register"],
              ["coverage", "Coverage"], ["review", "Review"], ["issues", "Issues"], ["expansion", "Expansion"], ["submit", "Submit"]]
              .map(([v, l]) => <TabsTrigger key={v} value={v} className="min-h-11 flex-none px-3">{l}</TabsTrigger>)}</TabsList>
            <TabsContent value="status"><StatusTab admin={admin} /></TabsContent>
            <TabsContent value="register"><Loader<{ sources: Obj[] }> path="/admin/knowledge/register" what="The source register">
              {(d) => <><p className="mb-2 text-sm text-muted-foreground">{d.sources.length} source(s). Provenance and licence status
                only; review decisions are recorded per document version.</p>
                <DataTable caption="Source register" head={["Id", "Title", "Organisation", "Category", "Acquisition", "Licence",
                  "Published", "Retrieved"]} rows={d.sources.map((s) => [String(s.source_id), safeUrl(s.url) ? <a className="text-primary underline"
                  href={safeUrl(s.url)!} target="_blank" rel="noopener noreferrer">{String(s.title)}</a> : String(s.title), String(s.organization),
                  String(s.category), String(s.acquisition_status), String(s.licensing_status), String(s.publication_date ?? ""),
                  String(s.retrieval_date ?? "")])} /></>}</Loader></TabsContent>
            <TabsContent value="coverage"><Loader<{ profile_counts: Record<string, { complete: number; partial: number; missing: number }> }>
              path="/admin/knowledge/coverage" what="Coverage">{(d) => <><p className="mb-2 text-sm text-muted-foreground">Missing means
                no acquired source section; nothing is generated to fill it.</p><DataTable caption="Coverage per condition"
                head={["Condition", "Covered", "Partly", "Missing"]} rows={Object.entries(d.profile_counts).map(([k, c]) =>
                  [human(k), String(c.complete), String(c.partial), String(c.missing)])} /></>}</Loader></TabsContent>
            <TabsContent value="review"><ReviewTab clinician={clinician} /></TabsContent>
            <TabsContent value="issues"><IssuesTab /></TabsContent>
            <TabsContent value="expansion"><ExpansionTab /></TabsContent>
            <TabsContent value="submit"><SubmitTab admin={admin} /></TabsContent>
          </Tabs>)}
        <p className="text-xs text-muted-foreground">Evaluation results are on the <a className="underline" href="/research">Research
          dashboard</a>.</p>
      </Page>
    </AppShell>
  )
}
