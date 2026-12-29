// Medical Knowledge Explorer (Phase 12 redesign of the PR 3/8 page). General health education from the curated, cited
// knowledge base: no personal data is used and no sign-in is needed. Emergency and safety responses come from the
// server (which checks for emergencies before retrieval) and are always shown first and in full.
import { AnswerNotes, RelatedSources } from "@/components/AnswerNotes"
import { AnswerText } from "@/components/AnswerText"
import { ExternalSource } from "@/components/ExternalSource"
import { useI18n } from "@/lib/i18n"
import type { Abstention, RelatedSource } from "@/lib/types"
import * as React from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { BadgeCheck, BookOpenText, CircleSlash, FileClock, Phone, Search, Siren } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { EmptyState, ErrorState, Page, PageHeader, Panel } from "@/components/page"
import { ResponseBlocks } from "@/components/vita/ResponseBlocks"
import { MedicalIllustration, illustrationFor } from "@/components/health/MedicalIllustration"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import type { SafetyResponse, User } from "@/lib/types"
import { cn } from "@/lib/utils"
import { useTexts } from "@/i18n/page"
import { knowledge } from "@/i18n/pages/knowledge"

interface KCitation { n: number; chunk_id: string; title: string; organization?: string | null; publication_date?: string | null
  section?: string | null; page?: number | null; geography?: string[]; population?: string[]; review_status: string }
export interface KAnswer { status: string; answer?: { sentences: { text: string; citations: number[] }[] } | null; citations?: KCitation[]
  emergency_banner?: string | null; response?: SafetyResponse; topic_notices?: string[]; evidence_notes?: string[]
  premise_notice?: string | null; limitations?: string[]; abstention?: Abstention | null
  correction?: { title: string; sentences: { text: string; citations: number[] }[] }
  related_sources?: RelatedSource[]; related_sources_note?: string | null
  unreviewed?: boolean; notice?: string | null; disclaimer?: string; retrieval?: { mode?: string; embedding_model?: string
    semantic_available?: boolean }; generation?: { mode?: string } }
export interface Chunk { source: { title: string; organization?: string; publication_date?: string | null; guideline_version?: string | null
  version: number; review_status: string; source_url?: string | null; license: string; cited_sources?: { title: string; url?: string | null }[] | null }
  chunk: { text: string; section?: string | null; page?: number | null } }
export interface Topics { categories: { category: string; conditions: { condition_id: string; name: string; sources: number
  approved_sources?: number }[] }[] }
export interface Topic { name: string; applicability_note?: string | null; counts?: Record<string, number>; missing_note?: string
  dimensions?: Record<string, { status: string; sections?: (string | null)[] }>; sources?: { title: string; source_url?: string | null; organization?: string
    publication_date?: string | null; retrieval_date?: string | null; geography?: string[]; population?: string[]
    review_status: string; limitations?: string[] }[] }
export interface Health { ready: boolean; documents?: { approved?: number; pending_review?: number }; unreviewed_allowed?: boolean
  semantic_model?: boolean }

const reviewText = (s: string) => (s === "approved" ? "reviewApproved" : "reviewNot")

function SourcePassage({ chunkId }: { chunkId: string }) {
  const { t } = useTexts(knowledge)
  const q = useQuery({ queryKey: ["chunk", chunkId], queryFn: () => api<Chunk>("GET", `/knowledge/chunks/${encodeURIComponent(chunkId)}`) })
  if (q.isLoading) return <Skeleton className="h-20" />
  if (q.isError) return <p className="text-sm text-muted-foreground">{t("sourceUnavailable", { message: (q.error as Error).message })}</p>
  const { source: s, chunk: c } = q.data!
  return (
    <div className="mt-2 flex flex-col gap-2 text-sm">
      <p className="text-sm text-muted-foreground">{[s.organization, s.publication_date && t("published", { date: s.publication_date }),
        s.guideline_version && t("version", { version: s.guideline_version }), t("documentVersion", { version: s.version }), c.section && t("section", { section: c.section }),
        c.page && t("pageNumber", { page: c.page }), t("reviewStatus", { status: s.review_status })].filter(Boolean).join(" · ")}</p>
      <blockquote className="border-l-2 border-primary/40 pl-3 leading-relaxed whitespace-pre-line">{c.text}</blockquote>
      <ExternalSource url={s.source_url} title={s.title} />
      {!!s.cited_sources?.length && <><p className="text-sm">{t("cites")}</p><ul className="list-disc pl-5 text-sm">
        {s.cited_sources.map((x, i) => <li key={i}>{x.title}<ExternalSource url={x.url} title={x.title} /></li>)}</ul></>}
      <p className="text-sm text-muted-foreground">{t("licence", { licence: s.license })}</p>
    </div>
  )
}

function Result({ d }: { d: KAnswer }) {
  const { t } = useTexts(knowledge)
  const [open, setOpen] = React.useState<number | null>(null)
  const notes = [...(d.topic_notices ?? []), ...(d.evidence_notes ?? [])]
  if (d.status === "emergency" || d.status === "refused") {
    const em = d.status === "emergency"
    return (
      <section role={em ? "alert" : "status"} className={cn("rounded-2xl border-2 p-4 sm:p-5", em
        ? "border-emergency-strong bg-emergency-soft" : "bg-card")}>
        {em && <div className="mb-3 flex flex-col gap-2 sm:flex-row">
          <a href="tel:112" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-emergency px-4 font-bold
            text-emergency-foreground"><Phone className="size-5" aria-hidden="true" />{t("call")}</a>
          <a href="tel:14416" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg border-2
            border-emergency-strong bg-card px-4 text-sm font-semibold text-emergency-strong">Tele-MANAS 14416</a></div>}
        {d.emergency_banner && <p className="mb-2 flex gap-2 font-semibold"><Siren className="size-5 shrink-0 text-emergency-strong"
          aria-hidden="true" />{d.emergency_banner}</p>}
        {d.response?.title && <h2 className="text-lg font-bold">{d.response.title}</h2>}
        <ResponseBlocks blocks={d.response?.blocks ?? []} />
        {d.correction && <div className="mt-3"><h3 className="text-sm font-semibold">{d.correction.title}</h3>
          {d.correction.sentences.map((s, i) => <p key={i} className="mt-1 whitespace-pre-line">{s.text} {s.citations.map((n) => {
            const c = d.citations?.find((x) => x.n === n)
            return c ? <cite key={n} className="text-xs text-muted-foreground not-italic">({c.title}
              {c.organization ? `, ${c.organization}` : ""})</cite> : null })}</p>)}
          {d.unreviewed && d.notice && <p className="mt-2 text-sm text-muted-foreground">{d.notice}</p>}</div>}
        <RelatedSources items={d.related_sources} note={d.related_sources_note} />
      </section>
    )
  }
  return (
    <div className="flex flex-col gap-4">
      {d.emergency_banner && <p role="alert" className="rounded-xl border-2 border-emergency-strong bg-emergency-soft p-3
        text-sm font-semibold">{d.emergency_banner}</p>}
      {d.unreviewed && d.notice && <p className="rounded-xl border border-status-outside/40 bg-status-outside-soft p-3 text-sm">{d.notice}</p>}
      <Panel className={cn(d.status === "insufficient_evidence" && "border-dashed")}>
        <h2 className="mb-2 text-sm font-semibold text-muted-foreground">{d.status === "insufficient_evidence"
          ? t("notEnough") : t("answer")}</h2>
        <AnswerText className="flex flex-col gap-2 leading-relaxed" sentences={d.answer?.sentences ?? []} cite={(n) => (
            <button type="button" onClick={() => { setOpen(n); requestAnimationFrame(() =>
              document.getElementById(`kc-${n}`)?.scrollIntoView({ block: "nearest" })) }}
              className="mx-0.5 inline-flex min-h-6 min-w-6 items-center justify-center rounded bg-secondary px-1 align-baseline
              text-[11px] font-bold text-secondary-foreground" aria-label={t("showSource", { n })}>{n}</button>)} />
        <AnswerNotes premise={d.premise_notice} limitations={d.limitations} abstention={d.abstention} />
      </Panel>
      {notes.length > 0 && <ul className="list-disc rounded-xl bg-muted/50 p-3 pl-8 text-sm">{notes.map((n, i) => <li key={i}>{n}</li>)}</ul>}
      {!!d.citations?.length && (
        <section aria-label={t("sources")}><h3 className="mb-2 text-xs font-semibold tracking-wide text-muted-foreground uppercase">{t("sources")}</h3>
          <ol className="flex flex-col gap-2">{d.citations.map((c) => (
            <li key={c.n} id={`kc-${c.n}`} className="scroll-mt-24 rounded-xl border bg-card p-3 text-sm">
              <div className="flex gap-2"><span className="font-semibold tabular-nums">[{c.n}]</span><div className="min-w-0 flex-1">
                <p className="font-medium">{c.title}</p>
                <p className="text-sm text-muted-foreground">{[c.organization, c.publication_date && t("dated", { date: c.publication_date }),
                  c.section, c.page ? t("pageNumber", { page: c.page }) : null, c.geography?.length ? t("geography", { list: c.geography.join(", ") }) : null,
                  c.population?.length ? t("population", { list: c.population.join(", ") }) : null].filter(Boolean).join(" · ")}</p>
                <Badge variant="outline" className="mt-1">{t(reviewText(c.review_status))}</Badge>
                <div><button type="button" aria-expanded={open === c.n} onClick={() => setOpen(open === c.n ? null : c.n)}
                  className="min-h-11 text-sm font-medium text-primary hover:underline">{open === c.n ? t("hidePassage") : t("readPassage")}</button></div>
                {open === c.n && <SourcePassage chunkId={c.chunk_id} />}
              </div></div>
            </li>))}</ol></section>)}
      <p className="text-xs text-muted-foreground">{[d.retrieval?.mode && t("retrieval", { mode: d.retrieval.mode }),
        d.retrieval?.embedding_model && t("embeddings", { model: d.retrieval.embedding_model }), d.generation?.mode && t("answerMode", { mode: d.generation.mode }),
        d.retrieval?.semantic_available === false ? t("keywordOnly") : null, d.disclaimer]
        .filter(Boolean).join(" · ")}</p>
    </div>
  )
}

/** How many sources a topic has and whether they are reviewed, in words with an icon. */
function TopicState({ sources, approved }: { sources: number; approved?: number }) {
  const { t } = useI18n()
  const reviewed = Math.min(approved ?? 0, sources)
  const Icon = !sources ? CircleSlash : reviewed === sources ? BadgeCheck : FileClock
  return (
    <span className="flex items-center gap-1 text-xs text-muted-foreground"><Icon className="size-3.5 shrink-0" aria-hidden="true" />
      {!sources ? t("knowledge.topic.none") : <>{t("knowledge.topic.sources", { count: sources })} · {reviewed === sources
        ? t("knowledge.topic.reviewed") : reviewed ? t("knowledge.topic.part", { count: reviewed }) : t("knowledge.topic.unreviewed")}</>}
    </span>
  )
}

function TopicDetail({ id }: { id: string }) {
  const { t: word } = useI18n()
  const { t: say } = useTexts(knowledge)
  const q = useQuery({ queryKey: ["topic", id], queryFn: () => api<Topic>("GET", `/knowledge/topics/${encodeURIComponent(id)}`) })
  if (q.isLoading) return <Skeleton className="h-40" />
  if (q.isError) return <ErrorState error={q.error} what={say("topicError")} />
  const t = q.data!, c = t.counts ?? {}
  const total = (c.complete ?? 0) + (c.partial ?? 0) + (c.missing ?? 0)
  return (
    <div className="flex flex-col gap-3">
      <h3 className="text-lg font-semibold">{t.name}</h3>
      {/* Phase 18 §19: educational topics map to governed illustrations by condition id. Unreviewed images follow the
          release policy in MedicalIllustration (hidden in production, labelled in research builds). */}
      {illustrationFor(id) && <MedicalIllustration id={illustrationFor(id)!} size="sm" className="sm:max-w-xs" />}
      {t.applicability_note && <p className="text-sm text-muted-foreground">{t.applicability_note}</p>}
      <p className="text-sm">{say("coverage", { complete: c.complete ?? 0, total, partial: c.partial ?? 0, missing: c.missing ?? 0 })}</p>
      <ul className="flex flex-wrap gap-1.5">{Object.entries(t.dimensions ?? {}).map(([k, v]) => (
        <li key={k}><Badge variant={v.status === "complete" ? "secondary" : "outline"} className={cn(v.status === "missing" && "text-muted-foreground")}>
          {k.replace(/_/g, " ")}: {v.status}</Badge></li>))}</ul>
      {Object.entries(t.dimensions ?? {}).some(([, v]) => v.sections?.some(Boolean)) && (
        <details className="rounded-lg border px-3 text-sm">
          <summary className="flex min-h-11 cursor-pointer items-center font-medium">{word("knowledge.sections",
            { count: new Set(Object.values(t.dimensions ?? {}).flatMap((v) => v.sections ?? []).filter(Boolean)).size })}</summary>
          <dl className="mb-2 flex flex-col gap-1.5">{Object.entries(t.dimensions ?? {}).filter(([, v]) => v.sections?.some(Boolean)).map(([k, v]) => (
            <div key={k}><dt className="font-medium capitalize">{k.replace(/_/g, " ")}</dt>
              <dd className="text-muted-foreground">{[...new Set(v.sections?.filter(Boolean))].join("; ")}</dd></div>))}</dl>
        </details>)}
      {t.missing_note && <p className="text-xs text-muted-foreground">{t.missing_note}</p>}
      {!t.sources?.length ? <p className="rounded-xl bg-status-missing-soft p-3 text-sm">{say("noTopicSource")}</p> : (
        <ol className="flex list-decimal flex-col gap-2 pl-5 text-sm">{t.sources.map((s, i) => (
          <li key={i}><span className="font-medium">{s.title}</span>
            <span className="block text-sm text-muted-foreground">{[s.organization, s.publication_date && say("dated", { date: s.publication_date }),
              s.retrieval_date && say("retrieved", { date: s.retrieval_date }), s.geography?.length ? say("geography", { list: s.geography.join(", ") }) : null,
              s.population?.length ? say("population", { list: s.population.join(", ") }) : null, say(reviewText(s.review_status))].filter(Boolean).join(" · ")}</span>
            {(s.limitations ?? []).map((l, j) => <span key={j} className="block text-sm text-muted-foreground italic">{say("limitation", { text: l })}</span>)}
            <ExternalSource url={s.source_url} title={s.title} />
          </li>))}</ol>)}
    </div>
  )
}

function Topics() {
  const q = useQuery({ queryKey: ["topics"], queryFn: () => api<Topics>("GET", "/knowledge/topics") })
  const [filter, setFilter] = React.useState("")
  const [chosen, setChosen] = React.useState<string | null>(null)
  const { t } = useI18n()
  const { t: say } = useTexts(knowledge)
  if (q.isLoading) return <Skeleton className="h-60" />
  if (q.isError) return <ErrorState error={q.error} what={say("topicsError")} />
  const f = filter.trim().toLowerCase()
  const cats = q.data!.categories.map((c) => ({ ...c, conditions: c.conditions.filter((x) => !f || x.name.toLowerCase().includes(f)) }))
    .filter((c) => c.conditions.length)
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <Panel className="flex max-h-[36rem] flex-col gap-3">
        <div className="relative"><Search className="absolute top-3 left-3 size-4 text-muted-foreground" aria-hidden="true" />
          <Input type="search" aria-label={t("knowledge.search")} placeholder={t("knowledge.search")} value={filter} onChange={(e) => setFilter(e.target.value)}
            className="min-h-11 pl-9" /></div>
        <div className="flex-1 overflow-y-auto pr-1">{cats.map((c) => (
          <div key={c.category} className="mb-3"><h3 className="mb-1 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
            {c.category.replace(/_/g, " ")}</h3>
            <ul className="flex flex-wrap gap-1.5">{c.conditions.map((x) => (
              <li key={x.condition_id}><button type="button" onClick={() => { setChosen(x.condition_id); requestAnimationFrame(() =>
                document.getElementById("topic-detail")?.scrollIntoView({ block: "start", behavior: "smooth" })) }} aria-pressed={chosen === x.condition_id}
                className={cn("flex min-h-11 flex-col items-start justify-center rounded-xl border px-3 py-1 text-left text-sm", chosen === x.condition_id ? "border-primary bg-brand-lavender text-primary"
                  : "hover:bg-muted", !x.sources && "text-muted-foreground")}>{x.name} <TopicState sources={x.sources} approved={x.approved_sources} /></button></li>))}</ul>
          </div>))}
          {!cats.length && <p className="text-sm text-muted-foreground">{say("noMatch")}</p>}</div>
        <p className="text-sm text-muted-foreground">{say("countNote")}</p>
      </Panel>
      <Panel className="scroll-mt-20"><div id="topic-detail" />{chosen ? <TopicDetail id={chosen} /> : <EmptyState icon={BookOpenText} title={say("choose")}>{say("chooseText")}</EmptyState>}</Panel>
    </div>
  )
}

export function KnowledgePage({ user }: { user: User | null }) {
  const { t, rich } = useTexts(knowledge)
  const health = useQuery({ queryKey: ["knowledge-health"], queryFn: () => api<Health>("GET", "/knowledge/health") })
  const [question, setQuestion] = React.useState("")
  const ask = useMutation({ mutationFn: (q: string) => api<KAnswer>("POST", "/knowledge/ask", { question: q }) })
  const h = health.data
  return (
    <AppShell current="knowledge" title={t("title")} user={user}>
      <Page>
        <PageHeader eyebrow={t("eyebrow")} title={t("heading")} description={t("page")} />
        <p className="text-xs text-muted-foreground" aria-live="polite">{health.isLoading ? t("checking")
          : !h ? t("statusUnavailable") : [t(h.ready ? "ready" : "notReady"), t("reviewedCount", { count: h.documents?.approved ?? 0 }),
            h.unreviewed_allowed ? t("developmentMode", { count: h.documents?.pending_review ?? 0 }) : null,
            h.semantic_model ? null : t("noSemantic")].filter(Boolean).join(" · ")}</p>
        <Panel>
          <form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); if (question.trim()) ask.mutate(question.trim()) }}>
            <label htmlFor="k-question" className="text-sm font-semibold">{t("questionLabel")}</label>
            <Textarea id="k-question" rows={3} maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)}
              placeholder={t("questionPlaceholder")} className="text-base" />
            <div className="flex flex-wrap items-center gap-3"><Button type="submit" className="min-h-11" disabled={ask.isPending || !question.trim()}>
              {ask.isPending ? t("searching") : t("ask")}</Button>
              <span className="text-sm text-muted-foreground">{rich("emergencyLine", {
                number: <a className="font-semibold underline" href="tel:112">112</a>,
                mental: <a className="font-semibold underline" href="tel:14416">14416</a> })}</span></div>
          </form>
        </Panel>
        <div aria-live="polite">{ask.isError ? <ErrorState error={ask.error} what={t("answerError")} /> : ask.data && <Result d={ask.data} />}</div>
        <section aria-labelledby="topics-title" className="flex flex-col gap-3">
          <h2 id="topics-title" className="text-lg font-semibold">{t("browse")}</h2><Topics /></section>
      </Page>
    </AppShell>
  )
}
