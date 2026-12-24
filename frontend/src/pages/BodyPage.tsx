// My Body (Phase 22, UX-06): an educational body explorer. It reads no personal record and marks no organ: every
// person sees the same page. Function text is quoted from stored sources; the drawing is a schematic made for this app.
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { BookOpenText, FlaskConical, HeartPulse, MessageCircleQuestion } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { MedicalIllustration } from "@/components/health/MedicalIllustration"
import { vitaHref } from "@/components/health/AskVitaActions"
import { ToneNote } from "@/components/health/status"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"

interface Sys { id: string; name: string; system: string; map_region: string }
export interface Systems { notice: string; review_note: string; systems: Sys[] }
export interface Detail { id: string; name: string; system: string; function_status: string
  function: { quote: string; source: { title: string; organization: string; url: string | null; review_status: string
    publication_date: string | null; license: string | null } }[]
  conditions: { condition_id: string; name: string; sources: number; prevention_sections: number }[]
  lab_tests: { test_id: string; name: string }[]; measurements: { kind: string; label: string }[]
  illustrations: string[]; vita_questions: string[] }

// Marker positions on the schematic (viewBox 0 0 200 420). Positions show roughly where to look; sizes mean nothing.
const POS: Record<string, [number, number]> = { brain: [100, 32], endocrine: [100, 84], lungs: [78, 122], heart: [112, 134],
  liver: [82, 168], pancreas: [112, 180], kidneys: [128, 198], digestive: [98, 214], musculoskeletal: [80, 310] }

export function BodyMap({ systems, current, onPick }: { systems: Sys[]; current: string; onPick: (id: string) => void }) {
  return (
    // The list beside this drawing offers the same choices to keyboard and screen-reader users.
    <svg viewBox="0 0 200 420" className="mx-auto h-80 w-auto lg:h-[26rem]" aria-hidden="true" focusable="false">
      <g fill="var(--brand-lavender)" stroke="var(--primary)" strokeOpacity="0.45" strokeWidth="1.5" strokeLinejoin="round">
        <path d="M58 98 Q42 102 38 124 L26 208 Q24 220 32 221 Q39 222 41 210 L58 140 Z" />
        <path d="M142 98 Q158 102 162 124 L174 208 Q176 220 168 221 Q161 222 159 210 L142 140 Z" />
        <path d="M64 226 L70 392 Q71 404 82 404 Q92 404 92 392 L98 246 L102 246 L108 392 Q108 404 118 404 Q129 404 130 392 L136 226 Z" />
        <path d="M88 60 L88 84 Q62 92 57 104 Q64 160 62 190 Q62 216 64 232 Q100 256 136 232 Q138 216 138 190 Q136 160 143 104 Q138 92 112 84 L112 60 Z" />
        <ellipse cx="100" cy="38" rx="25" ry="31" />
      </g>
      {systems.map((s) => {
        const [x, y] = POS[s.map_region] ?? [100, 210]
        const on = s.id === current
        return (
          <g key={s.id} onClick={() => onPick(s.id)} className="cursor-pointer">
            <circle cx={x} cy={y} r="13" fill="transparent" />
            <circle cx={x} cy={y} r={on ? 9 : 6} fill={on ? "var(--primary)" : "var(--card)"} stroke="var(--primary)" strokeWidth="2.5" />
          </g>)
      })}
    </svg>
  )
}

export function SystemDetail({ d }: { d: Detail }) {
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
            <figcaption className="mt-1 text-xs text-muted-foreground">
              {f.source.url ? <a className="underline" href={f.source.url} target="_blank" rel="noopener noreferrer">{f.source.title}</a> : f.source.title}
              , {f.source.organization}{f.source.publication_date ? `, ${f.source.publication_date}` : ""}.
              {f.source.review_status !== "approved" && " Not yet reviewed by a clinician for PreventVital."}</figcaption>
          </figure>))}
      </Panel>
      {d.illustrations.length > 0 && <div className="grid gap-3 empty:hidden sm:grid-cols-2">
        {d.illustrations.map((i) => <MedicalIllustration key={i} id={i} size="md" />)}</div>}
      <div className="grid gap-4 md:grid-cols-2">
        <Panel><h3 className="flex items-center gap-2 font-semibold"><BookOpenText className="size-4 text-primary" aria-hidden="true" />Conditions
          you can read about</h3>
          <ul className="mt-2 flex flex-col text-sm">{d.conditions.map((c) => <li key={c.condition_id}>
            <a className="inline-flex min-h-11 items-center font-medium text-primary underline" href={vitaHref(`What is ${c.name}?`)}>{c.name}</a>
            <span className="block pb-2 text-xs text-muted-foreground">{c.sources ? `${c.sources} source${c.sources > 1 ? "s" : ""}` : "No source shown yet"}
              {c.prevention_sections ? ", includes prevention" : ""}</span></li>)}</ul>
          <p className="mt-2 text-xs text-muted-foreground">Listed for learning. It does not mean you have any of them.</p></Panel>
        <Panel><h3 className="flex items-center gap-2 font-semibold"><FlaskConical className="size-4 text-primary" aria-hidden="true" />Tests and
          measurements</h3>
          {d.lab_tests.length + d.measurements.length === 0 ? <p className="mt-2 text-sm text-muted-foreground">None in PreventVital&apos;s list.</p>
            : <ul className="mt-2 flex flex-col gap-1 text-sm">
              {d.lab_tests.map((t) => <li key={t.test_id}><a className="inline-flex min-h-11 items-center text-primary underline"
                href={vitaHref(`What does the ${t.name} test measure?`)}>{t.name}: what it measures</a></li>)}
              {d.measurements.map((m) => <li key={m.kind} className="flex min-h-11 items-center gap-2"><HeartPulse className="size-4 text-muted-foreground"
                aria-hidden="true" />{m.label} (a reading, not a blood test)</li>)}</ul>}
          <p className="mt-2 text-xs text-muted-foreground">One result alone does not show whether an organ is healthy.</p></Panel>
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
                  <BodyMap systems={list.data!.systems} current={current} onPick={pick} />
                  <ul className="grid grid-cols-1 gap-1 min-[420px]:grid-cols-2 lg:grid-cols-1" aria-label="Body parts">
                    {list.data!.systems.map((s) => (
                      <li key={s.id}><button type="button" aria-pressed={s.id === current} onClick={() => pick(s.id)}
                        className={cn("min-h-11 w-full rounded-lg border px-3 py-2 text-left text-sm font-medium hover:border-primary/50",
                          s.id === current ? "border-primary bg-accent text-accent-foreground" : "border-transparent")}>{s.name}</button></li>))}
                  </ul></>}
              </Panel>
            </Section>
            <div role="region" aria-live="polite" aria-label="About this body part" className="min-w-0">
              {d.isLoading ? <Skeleton className="h-96" /> : d.isError ? <ErrorState error={d.error} what="This body part" />
                : <SystemDetail d={d.data!} />}
            </div>
          </div>)}
        {list.data && <p className="text-xs text-muted-foreground">{list.data.review_note}</p>}
      </Page>
    </AppShell>
  )
}
