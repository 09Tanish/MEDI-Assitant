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
import { useTexts } from "@/i18n/page"
import { knowledgeAdmin } from "@/i18n/pages/knowledgeAdmin"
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
  const { t } = useTexts(knowledgeAdmin)
  const imp = useMutation({ mutationFn: () => api<{ result: unknown }>("POST", "/admin/knowledge/corpus/import", {}) })
  return (
    <Loader<Obj & { health: Obj; sources_total: number; corpus_files: number }> path="/admin/knowledge/corpus" what={t("corpusStatus")}>
      {(d) => {
        const h = d.health as { ready?: boolean; semantic_model?: boolean; embedding_model?: string; vector_store_ok?: boolean
          documents?: { approved?: number; pending_review?: number } }
        return <div className="flex flex-col gap-4">
          <p className="text-sm">{t("registerLine", { sources: d.sources_total ?? "–", files: d.corpus_files })}</p>
          <p className="text-sm text-muted-foreground">{t("indexLine", { index: h.ready ? t("ready") : t("notReady"),
            model: h.semantic_model ? String(h.embedding_model) : t("keywordOnly"), store: h.vector_store_ok ? t("storeOk") : t("unavailable"),
            approved: h.documents?.approved ?? 0, pending: h.documents?.pending_review ?? 0 })}</p>
          <div className="grid gap-3 lg:grid-cols-3">{([["acquisition", "sources_by_acquisition_status"], ["licensing",
            "sources_by_licensing_status"], ["category", "sources_by_category"]] as const).map(([title, k]) => (
            <div key={k}><h3 className="mb-1 text-sm font-semibold">{t(title)}</h3>
              <DataTable caption={t(title)} head={[k === "sources_by_category" ? t("category") : t("status"), t("sources")]} rows={kvRows(d[k] as Obj)} /></div>))}</div>
          {admin && <div className="flex flex-wrap items-center gap-3"><Button variant="outline" className="min-h-11"
            disabled={imp.isPending} onClick={() => imp.mutate()}>{t("importCorpus")}</Button>
            <span aria-live="polite" className="text-sm">{imp.isError ? (imp.error as Error).message : imp.data
              ? t("importDone", { result: JSON.stringify(imp.data.result) }) : ""}</span></div>}
        </div>
      }}
    </Loader>
  )
}

function ClaimDecision({ c, onDone }: { c: Obj; onDone: () => void }) {
  const { t } = useTexts(knowledgeAdmin)
  const [dec, setDec] = React.useState<"approved" | "rejected">("approved")
  const [name, setName] = React.useState("")
  const m = useMutation({ mutationFn: () => api("POST", `/admin/knowledge/claims/${encodeURIComponent(String(c.claim_key))}/review`,
    { decision: dec, reviewer_name: name, statement_sha: c.statement_sha }), onSuccess: onDone })
  return (
    <Dialog>
      <div className="flex gap-1">{(["approved", "rejected"] as const).map((d) => <DialogTrigger key={d} asChild>
        <Button variant="outline" className="min-h-11" onClick={() => setDec(d)}>{d === "approved" ? t("approve") : t("reject")}</Button>
      </DialogTrigger>)}</div>
      <DialogContent>
        <DialogHeader><DialogTitle>{dec === "approved" ? t("approveTitle") : t("rejectTitle")}</DialogTitle>
          <DialogDescription>{String(c.statement)}</DialogDescription></DialogHeader>
        <div className="grid gap-1"><Label htmlFor="kc-name">{t("reviewerName")}</Label>
          <Input id="kc-name" className="min-h-11" value={name} onChange={(e) => setName(e.target.value)} /></div>
        {m.isError && <p role="alert" className="text-sm text-status-critical">{(m.error as Error).message}</p>}
        <DialogFooter><DialogClose asChild><Button variant="outline" className="min-h-11">{t("cancel")}</Button></DialogClose>
          <Button className="min-h-11" disabled={!name.trim() || m.isPending} onClick={() => m.mutate()}>{t("record")}</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ReviewTab({ clinician }: { clinician: boolean }) {
  const { t } = useTexts(knowledgeAdmin)
  const qc = useQueryClient()
  return <div className="flex flex-col gap-6">
    <Loader<{ count: number; documents: Obj[] }> path="/admin/knowledge/documents?review_status=pending_review" what={t("whatPending")}>
      {(d) => <Section title={t("pendingTitle", { n: d.count })}>{d.documents.length ? <DataTable caption={t("pendingCaption")}
        head={[t("document"), t("version"), t("organisation"), t("chunks")]} rows={d.documents.map((x) => [`${x.title} (${x.doc_key})`,
          String(x.version), String(x.organization ?? ""), String(x.chunk_count)])} /> : <p className="text-sm text-muted-foreground">{t("none")}</p>}</Section>}
    </Loader>
    <Loader<{ claims: Obj[] }> path="/admin/knowledge/claims?claim_type=emergency_action" what={t("whatStatements")}>
      {(d) => <Section title={t("pathwayTitle")}>{d.claims.length ? <DataTable caption={t("statementsCaption")}
        head={[t("statement"), t("source"), t("verifiedInSource"), t("status"), ""]} rows={d.claims.map((c) => [String(c.statement),
          `${c.source_id} · ${c.location ?? ""}`, c.verified_in_source ? t("yes") : t("no"), human(String(c.review_status)),
          clinician ? <ClaimDecision c={c} onDone={() => qc.invalidateQueries({ queryKey: ["kadmin"] })} /> : t("clinicianOnly")])} />
        : <p className="text-sm text-muted-foreground">{t("noStatements")}</p>}</Section>}
    </Loader>
  </div>
}

function IssuesTab() {
  const { t } = useTexts(knowledgeAdmin)
  return <div className="flex flex-col gap-6">
    <Loader<{ errors: Obj[] }> path="/admin/knowledge/errors" what={t("whatErrors")}>{(d) => <Section title={t("errors")}>
      <DataTable caption={t("errors")} head={[t("stage"), t("source"), t("code"), t("message"), t("when")]} rows={d.errors.map((e) =>
        [String(e.stage), String(e.source_id), String(e.error_code), String(e.message), String(e.occurred_at)])} /></Section>}</Loader>
    <Loader<{ count: number; note?: string; duplicate_groups: { text_sha: string; chunks: { doc_key: string; section?: string }[] }[] }>
      path="/admin/knowledge/duplicates" what={t("whatDuplicates")}>{(d) => <Section title={t("duplicatesTitle")} description={t("groups", { n: d.count ?? 0, note: d.note ?? "" })}>
      <DataTable caption={t("duplicatesCaption")} head={[t("textHash"), t("documentsSection")]} rows={(d.duplicate_groups ?? []).map((x) =>
        [x.text_sha.slice(0, 12), x.chunks.map((c) => c.doc_key + (c.section ? ` (${c.section})` : "")).join("; ")])} /></Section>}</Loader>
    <Loader<{ blocked_or_failed_sources: Obj[]; requested_not_acquired?: unknown; least_covered_conditions?: { name: string
      counts: { complete: number; partial: number; missing: number } }[] }> path="/admin/knowledge/gaps" what={t("whatGaps")}>{(d) => <>
      <Section title={t("blocked")}><DataTable caption={t("blockedCaption")} head={[t("source"), t("status"), t("licence"), t("reason")]}
        rows={d.blocked_or_failed_sources.map((b) => [String(b.title), String(b.status), String(b.licensing_status), String(b.reason)])} /></Section>
      {!!d.least_covered_conditions?.length && <Section title={t("leastCovered")}><DataTable caption={t("leastCoveredCaption")}
        head={[t("condition"), t("covered"), t("partly"), t("missing")]} rows={d.least_covered_conditions.slice(0, 20).map((c) => [c.name,
          String(c.counts.complete), String(c.counts.partial), String(c.counts.missing)])} /></Section>}
    </>}</Loader>
  </div>
}

function ExpansionTab() {
  const { t } = useTexts(knowledgeAdmin)
  return <Loader<{ registry?: { documents: number; chunks: number; review_status?: Obj }; acquisition?: Obj
    backlog?: { summary: Obj & { open_items: number }; top_items: Obj[] }; review_packages?: Record<string, Obj> }>
    path="/admin/knowledge/expansion" what={t("whatExpansion")}>{(d) => <div className="flex flex-col gap-6">
      <Section title={t("corpusReview")}><DataTable caption={t("corpus")} head={[t("item"), t("count")]} rows={[
        [t("registryDocuments"), String(d.registry?.documents ?? "–")], [t("chunks"), String(d.registry?.chunks ?? "–")],
        ...kvRows(d.registry?.review_status).map(([k, v]) => [t("reviewRow", { name: k }), v]),
        ...kvRows(d.acquisition).map(([k, v]) => [t("acquisitionRow", { name: k }), v])]} /></Section>
      {d.backlog && <Section title={t("researchBacklog")} description={t("openItems", { n: d.backlog.summary.open_items })}>
        <DataTable caption={t("backlog")} head={[t("rank"), t("condition"), t("dimension"), t("status"), t("specialty"), t("score")]} rows={d.backlog.top_items.map((i) =>
          [String(i.rank), String(i.condition), human(String(i.dimension)), String(i.status), String(i.specialty), String(i.priority_score)])} /></Section>}
      {d.review_packages && <Section title={t("packagesTitle")}><DataTable caption={t("packagesCaption")}
        head={[t("specialty"), t("sources"), t("emergencyRelevant"), t("indiaSpecific"), t("status")]} rows={Object.entries(d.review_packages).map(([k, v]) =>
          [human(k), String(v.sources), String(v.emergency_relevant), String(v.india_specific), human(String(v.review_status))])} /></Section>}
    </div>}</Loader>
}

async function uploadDoc({ form, failed }: { form: HTMLFormElement; failed: string }) {
  const { csrf_token } = await api<{ csrf_token: string }>("GET", "/auth/csrf")
  const fd = new FormData(form)
  for (const k of [...fd.keys()]) if (fd.get(k) === "") fd.delete(k)
  const res = await fetch("/api/v1/admin/knowledge/documents", { method: "POST", body: fd, credentials: "same-origin",
    headers: { "X-CSRF-Token": csrf_token, Accept: "application/json" } })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(data.error || data.message || failed, res.status, data.code)
  return data as { outcome: string; document: { review_status: string; chunk_count: number } }
}

function SubmitTab({ admin }: { admin: boolean }) {
  const { t } = useTexts(knowledgeAdmin)
  const up = useMutation({ mutationFn: uploadDoc })
  const cand = useMutation({ mutationFn: (body: Obj) => api<{ note: string; source_id: string }>("POST", "/admin/knowledge/source-candidates", body) })
  if (!admin) return <p className="text-sm">{t("onlyAdmins")}</p>
  const field = (n: string, l: string, req = false, prefix = "u") => <div key={n} className="grid gap-1"><Label htmlFor={`${prefix}-${n}`}>{l}</Label>
    <Input id={`${prefix}-${n}`} name={n} required={req} className="min-h-11" /></div>
  return <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
    <Panel><h3 className="font-semibold">{t("uploadTitle")}</h3><p className="mb-3 text-sm text-muted-foreground">{t("uploadText")}</p>
      <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); up.mutate({ form: e.currentTarget, failed: t("uploadFailed") }) }}>
        <div className="grid gap-1"><Label htmlFor="u-file">{t("file")}</Label>
          <Input id="u-file" name="file" type="file" required accept=".pdf,.html,.htm,.md,.txt" className="min-h-11" /></div>
        <div className="grid gap-3 sm:grid-cols-2">{field("title", t("titleField"), true)}{field("organization", t("organisation"), true)}
          {field("license", t("licenceField"), true)}{field("source_url", t("sourceUrl"))}
          {field("publication_date", t("publicationDate"))}{field("category", t("category"))}</div>
        <div><Button type="submit" className="min-h-11" disabled={up.isPending}>{t("upload")}</Button></div>
        <p aria-live="polite" className="text-sm">{up.isError ? (up.error as Error).message : up.data ? t("stored", { status: up.data.document.review_status,
          outcome: up.data.outcome, chunks: up.data.document.chunk_count }) : ""}</p>
      </form></Panel>
    <Panel><h3 className="font-semibold">{t("candidateTitle")}</h3><p className="mb-3 text-sm text-muted-foreground">{t("candidateText")}</p>
      <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); cand.mutate(Object.fromEntries(new FormData(e.currentTarget).entries())) }}>
        <div className="grid gap-3 sm:grid-cols-2">{field("url", t("url"), true, "f")}{field("title", t("titleField"), true, "f")}
          {field("organization", t("organisation"), true, "f")}{field("category", t("categoryField"), true, "f")}</div>
        <div><Button type="submit" className="min-h-11" disabled={cand.isPending}>{t("recordCandidate")}</Button></div>
        <p aria-live="polite" className="text-sm">{cand.isError ? (cand.error as Error).message : cand.data ? `${cand.data.note} (${cand.data.source_id})` : ""}</p>
      </form></Panel>
  </div>
}

export function KnowledgeAdminPage({ user }: { user: User }) {
  const { t, rich } = useTexts(knowledgeAdmin)
  const admin = user.roles.includes("admin"), clinician = user.roles.includes("clinician")
  return (
    <AppShell current="knowledge-admin" title={t("page")} user={user}>
      <Page wide>
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("signedInRoles", { roles: user.roles.join(", ") || t("noRoles") })} />
        <NotProven><p>{t("notProven")}</p></NotProven>
        {!admin && !clinician ? <EmptyState icon={LibraryBig} title={t("roleNeeded")}>{t("roleNeededText")}</EmptyState> : (
          <Tabs defaultValue="status" className="gap-4">
            <TabsList className="flex h-auto w-full flex-wrap justify-start group-data-[orientation=horizontal]/tabs:h-auto">{([["status", "tabStatus"], ["register", "tabRegister"],
              ["coverage", "tabCoverage"], ["review", "tabReview"], ["issues", "tabIssues"], ["expansion", "tabExpansion"], ["submit", "tabSubmit"]] as const)
              .map(([v, l]) => <TabsTrigger key={v} value={v} className="min-h-11 flex-none px-3">{t(l)}</TabsTrigger>)}</TabsList>
            <TabsContent value="status"><StatusTab admin={admin} /></TabsContent>
            <TabsContent value="register"><Loader<{ sources: Obj[] }> path="/admin/knowledge/register" what={t("whatRegister")}>
              {(d) => <><p className="mb-2 text-sm text-muted-foreground">{t("provenance", { n: d.sources.length })}</p>
                <DataTable caption={t("registerCaption")} head={[t("id"), t("titleField"), t("organisation"), t("category"), t("acquisitionHead"), t("licence"),
                  t("published"), t("retrieved")]} rows={d.sources.map((s) => [String(s.source_id), safeUrl(s.url) ? <a className="text-primary underline"
                  href={safeUrl(s.url)!} target="_blank" rel="noopener noreferrer">{String(s.title)}</a> : String(s.title), String(s.organization),
                  String(s.category), String(s.acquisition_status), String(s.licensing_status), String(s.publication_date ?? ""),
                  String(s.retrieval_date ?? "")])} /></>}</Loader></TabsContent>
            <TabsContent value="coverage"><Loader<{ profile_counts: Record<string, { complete: number; partial: number; missing: number }> }>
              path="/admin/knowledge/coverage" what={t("whatCoverage")}>{(d) => <><p className="mb-2 text-sm text-muted-foreground">{t("missingMeans")}</p><DataTable caption={t("coverageCaption")}
                head={[t("condition"), t("covered"), t("partly"), t("missing")]} rows={Object.entries(d.profile_counts).map(([k, c]) =>
                  [human(k), String(c.complete), String(c.partial), String(c.missing)])} /></>}</Loader></TabsContent>
            <TabsContent value="review"><ReviewTab clinician={clinician} /></TabsContent>
            <TabsContent value="issues"><IssuesTab /></TabsContent>
            <TabsContent value="expansion"><ExpansionTab /></TabsContent>
            <TabsContent value="submit"><SubmitTab admin={admin} /></TabsContent>
          </Tabs>)}
        <p className="text-xs text-muted-foreground">{rich("evaluationResults", {
          link: <a className="underline" href="/research">{t("researchDashboard")}</a> })}</p>
      </Page>
    </AppShell>
  )
}
