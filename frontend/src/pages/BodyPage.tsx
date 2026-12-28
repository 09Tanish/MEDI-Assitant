// My Body (Phase 22, UX-06): an educational body explorer. It reads no personal record and marks no organ: every
// person sees the same page. Function text is quoted from stored sources; the drawing is a schematic made for this app.
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { BookOpenText, Check, FlaskConical, HeartPulse, MessageCircleQuestion } from "lucide-react"
import { AnatomyExplorer, type Anatomy } from "@/components/health/AnatomyExplorer"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { BodyMap, type Sys } from "@/components/health/BodyMap"
import { MedicalIllustration } from "@/components/health/MedicalIllustration"
import { vitaHref } from "@/components/health/AskVitaActions"
import { ToneNote } from "@/components/health/status"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"

export interface Systems { notice: string; review_note: string; systems: Sys[] }
export interface Detail { id: string; name: string; system: string; function_status: string
  function: { quote: string; source: { title: string; organization: string; url: string | null; review_status: string
    publication_date: string | null; license: string | null } }[]
  conditions: { condition_id: string; name: string; sources: number; prevention_sections: number }[]
  lab_tests: { test_id: string; name: string }[]; measurements: { kind: string; label: string }[]
  illustrations: string[]; vita_questions: string[]; anatomy: Anatomy | null }

export function SystemDetail({ d }: { d: Detail }) {
  const more = d.illustrations.filter((i) => i !== d.anatomy?.drawing)  // the explorer already shows that one
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <div><h2 id="system-title" className="text-xl font-bold" tabIndex={-1}>{d.name}</h2>
        <p className="text-sm text-muted-foreground">{d.system}</p></div>
      <Panel className="flex flex-col gap-3">
        <h3 className="font-semibold">What it does</h3>
        {d.function.length === 0 ? <p className="text-sm text-muted-foreground">No reviewed source is available for this yet, so
          nothing is shown.</p> : d.function.map((f) => (
          <figure key={f.quote} className="border-l-4 border-primary/40 pl-3">
            <blockquote className="text-sm leading-relaxed">{f.quote}</blockquote>
            <figcaption className="mt-1 text-sm text-muted-foreground">
              {f.source.url ? <a className="underline" href={f.source.url} target="_blank" rel="noopener noreferrer">{f.source.title}</a> : f.source.title}
              , {f.source.organization}{f.source.publication_date ? `, ${f.source.publication_date}` : ""}.
              {f.source.review_status !== "approved" && " Not yet reviewed by a clinician for PreventVital."}</figcaption>
          </figure>))}
      </Panel>
      <AnatomyExplorer key={d.id} anatomy={d.anatomy} />
      {more.length > 0 && <div className="grid gap-3 empty:hidden sm:grid-cols-2">
        {more.map((i) => <MedicalIllustration key={i} id={i} size="md" />)}</div>}
      <div className="grid gap-4 md:grid-cols-2">
        <Panel><h3 className="flex items-center gap-2 font-semibold"><BookOpenText className="size-4 text-primary" aria-hidden="true" />Conditions
          you can read about</h3>
          <ul className="mt-2 flex flex-col text-sm">{d.conditions.map((c) => <li key={c.condition_id}>
            <a className="inline-flex min-h-11 items-center font-medium text-primary underline" href={vitaHref(`What is ${c.name}?`)}>{c.name}</a>
            <span className="block pb-2 text-sm text-muted-foreground">{c.sources ? `${c.sources} source${c.sources > 1 ? "s" : ""}` : "No source shown yet"}
              {c.prevention_sections ? ", includes prevention" : ""}</span></li>)}</ul>
          <p className="mt-2 text-sm text-muted-foreground">Listed for learning. It does not mean you have any of them.</p></Panel>
        <Panel><h3 className="flex items-center gap-2 font-semibold"><FlaskConical className="size-4 text-primary" aria-hidden="true" />Tests and
          measurements</h3>
          {d.lab_tests.length + d.measurements.length === 0 ? <p className="mt-2 text-sm text-muted-foreground">None in PreventVital&apos;s list.</p>
            : <ul className="mt-2 flex flex-col gap-1 text-sm">
              {d.lab_tests.map((t) => <li key={t.test_id}><a className="inline-flex min-h-11 items-center text-primary underline"
                href={vitaHref(`What does the ${t.name} test measure?`)}>{t.name}: what it measures</a></li>)}
              {d.measurements.map((m) => <li key={m.kind} className="flex min-h-11 items-center gap-2"><HeartPulse className="size-4 text-muted-foreground"
                aria-hidden="true" />{m.label} (a reading, not a blood test)</li>)}</ul>}
          <p className="mt-2 text-sm text-muted-foreground">One result alone does not show whether an organ is healthy.</p></Panel>
      </div>
      <Panel><h3 className="font-semibold">Ask VITA</h3>
        <ul className="mt-1 flex flex-wrap gap-2">{d.vita_questions.map((q) => <li key={q}><a href={vitaHref(q)} className="inline-flex min-h-11
          items-center gap-2 rounded-full border px-4 text-sm font-medium hover:border-primary/50"><MessageCircleQuestion className="size-4
          text-primary" aria-hidden="true" />{q}</a></li>)}</ul></Panel>
    </div>
  )
}

export function BodyPage({ user }: { user: User | null }) {
  const [current, setCurrent] = React.useState(() => new URLSearchParams(window.location.search).get("part") ?? "heart")
  const list = useQuery({ queryKey: ["body"], queryFn: () => api<Systems>("GET", "/experience/body-systems"), staleTime: Infinity })
  const d = useQuery({ queryKey: ["body", current], staleTime: 300_000,
    queryFn: ({ signal }) => api<Detail>("GET", `/experience/body-systems/${encodeURIComponent(current)}`, undefined, signal) })
  const pick = (id: string) => {
    setCurrent(id)
    window.history.replaceState(null, "", `/body?part=${id}`)
  }
  return (
    <AppShell current="body" title="My Body" user={user}>
      <Page wide>
        <PageHeader eyebrow="Learn" title="My Body" description="Choose a part of the body to see what it does, which conditions and
          tests relate to it, and where the information comes from." />
        <ToneNote tone="info" title="This is a drawing for learning">{list.data?.notice ?? "It is not a picture of your body."} It does not
          use your records or results.</ToneNote>
        {list.isError ? <ErrorState error={list.error} what="The body explorer" /> : (
          <div className="grid gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
            <Section title="Choose a body part" id="parts">
              <Panel className="flex flex-col gap-3">
                {list.isLoading ? <Skeleton className="h-96" /> : <>
                  <BodyMap systems={list.data!.systems} current={current} onPick={pick} numbered />
                  <ul className="grid grid-cols-1 gap-1 min-[420px]:grid-cols-2 lg:grid-cols-1" aria-label="Body parts">
                    {list.data!.systems.map((s, i) => (
                      <li key={s.id}><button type="button" aria-pressed={s.id === current} onClick={() => pick(s.id)}
                        className={cn("flex min-h-11 w-full items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm font-medium hover:border-primary/50",
                          s.id === current ? "border-primary bg-accent font-bold text-accent-foreground" : "border-transparent")}>
                        <span aria-hidden="true" className="w-5 shrink-0 tabular-nums">{i + 1}.</span><span className="min-w-0 flex-1">{s.name}</span>
                        {s.id === current && <Check className="size-4 shrink-0" aria-hidden="true" />}</button></li>))}
                  </ul></>}
              </Panel>
            </Section>
            <div role="region" aria-live="polite" aria-label="About this body part" className="min-w-0">
              {d.isLoading ? <Skeleton className="h-96" /> : d.isError ? <ErrorState error={d.error} what="This body part" />
                : <SystemDetail d={d.data!} />}
            </div>
          </div>)}
        {list.data && <p className="text-sm text-muted-foreground">{list.data.review_note}</p>}
      </Page>
    </AppShell>
  )
}
