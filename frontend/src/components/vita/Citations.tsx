import * as React from "react"
import { BadgeCheck, ChevronDown, FileClock } from "lucide-react"
import { ExternalSource } from "@/components/ExternalSource"
import { useI18n } from "@/lib/i18n"
import { Badge } from "@/components/ui/badge"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import type { Citation } from "@/lib/types"
import { useTexts } from "@/i18n/page"
import { vitaAnswer } from "@/i18n/pages/vita"

const REVIEW: Record<string, keyof typeof vitaAnswer.texts> = {
  approved: "sourceApproved", pending_review: "sourcePending", rejected: "sourceRejected",
}

function applicability(c: Citation): string | null {
  const a = c.applicability
  if (!a) return null
  return Array.isArray(a) ? a.join("; ") : String(a)
}

/** One source: who says it and whether it is reviewed at a glance, the quoted passages on request. Retrieval similarity is
 *  deliberately not shown: it is not medical confidence. */
export function CitationCard({ c, idPrefix, open, onOpenChange }: {
  c: Citation; idPrefix: string; open?: boolean; onOpenChange?: (o: boolean) => void
}) {
  const { t: word } = useI18n()
  const { t, rich } = useTexts(vitaAnswer)
  const app = applicability(c)
  const review = REVIEW[c.review_status]
  const date = c.publication_date ? word("source.published", { date: c.publication_date }) : word("source.undated")
  const passages = c.passages?.length ? c.passages : [{ excerpt: c.excerpt, section: c.section, page: c.page }]
  const reviewed = c.review_status === "approved"
  const Review = reviewed ? BadgeCheck : FileClock
  return (
    <li id={`${idPrefix}-c${c.n}`} className="min-w-0 rounded-xl border bg-card text-sm scroll-mt-24 has-data-[state=open]:sm:col-span-2">
      <Collapsible open={open} onOpenChange={onOpenChange}>
        <CollapsibleTrigger className="flex min-h-14 w-full items-center gap-2.5 rounded-xl p-2.5 text-left hover:bg-accent/50
          data-[state=open]:[&>svg]:rotate-180">
          <span className="inline-flex size-7 shrink-0 items-center justify-center rounded-full bg-secondary
            text-xs font-bold text-secondary-foreground"><span className="sr-only">{t("sourceWord")} </span>{c.n}</span>
          <span className="min-w-0 flex-1">
            <span className="line-clamp-2 font-semibold break-words">{c.title}</span>
            <span className="block text-sm break-words text-muted-foreground">{c.organization}</span>
            <span className="block text-sm text-muted-foreground">{date}</span>
            <span className="mt-0.5 flex items-center gap-1 text-sm text-muted-foreground"><Review className="size-3.5 shrink-0"
              aria-hidden="true" />{review ? t(review) : c.review_status}</span>
          </span>
          <ChevronDown className="size-4 shrink-0 transition-transform" aria-hidden="true" />
        </CollapsibleTrigger>
        <CollapsibleContent className="border-t px-3 pt-2 pb-3">
          {!!c.geography?.length && <p className="text-xs text-muted-foreground">{String(c.geography).replace(/_/g, " ")}</p>}
          <div className="mt-2 flex flex-wrap gap-1.5 empty:hidden">
            {c.population?.length ? <Badge variant="outline">{rich("population", { population: c.population })}</Badge> : null}
            {c.content_kind && <Badge variant="outline">{c.content_kind.replace(/_/g, " ")}</Badge>}
          </div>
          {app && <p className="mt-2 text-sm text-muted-foreground"><span className="font-medium">{t("applicability")}</span> {app}</p>}
          <h4 className="mt-2 text-sm font-semibold">{passages.length > 1 ? t("passages") : t("onePassage")}</h4>
          {passages.map((x, i) => (
            <blockquote key={i} className="mt-2 max-h-64 overflow-y-auto border-l-2 border-primary/40 pl-3 text-xs leading-relaxed
              whitespace-pre-line" tabIndex={0}>
              {x.excerpt}
              {(x.section || x.page) && <footer className="mt-1 text-muted-foreground">
                {[x.section, x.page ? t("page", { page: x.page }) : null].filter(Boolean).join(", ")}</footer>}
            </blockquote>))}
        </CollapsibleContent>
      </Collapsible>
      {c.source_url && <div className="px-3 pb-1 empty:hidden"><ExternalSource url={c.source_url} title={c.title} /></div>}
    </li>
  )
}

export function CitationList({ citations, idPrefix, openN, setOpenN }: {
  citations: Citation[]; idPrefix: string; openN: number | null; setOpenN: (n: number | null) => void
}) {
  const { t: word } = useI18n()
  const { t } = useTexts(vitaAnswer)
  const [shown, setShown] = React.useState(false)
  if (!citations.length) return null
  const open = shown || openN !== null       // a citation mark in the text opens the list and its card
  return (
    <section aria-label={t("sources")} className="mt-3">
      <details open={open} className="group" onToggle={(e) => {
        const now = e.currentTarget.open
        if (now === open) return
        setShown(now)
        if (!now) setOpenN(null)
      }}>
        <summary className="mb-2 flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-lg border bg-card px-3 text-sm font-semibold
          [&::-webkit-details-marker]:hidden">
          <span className="flex-1">{citations.length === 1 ? word("vita.sources.one") : word("vita.sources.many", { count: citations.length })}</span>
          <ChevronDown className="size-4 shrink-0 transition-transform group-open:rotate-180" aria-hidden="true" />
        </summary>
      <ol className="grid items-start gap-2 sm:grid-cols-2">
        {citations.map((c) => <CitationCard key={c.n} c={c} idPrefix={idPrefix} open={openN === c.n}
          onOpenChange={(o) => { setShown(true); setOpenN(o ? c.n : null) }} />)}
      </ol>
      </details>
    </section>
  )
}

export function CiteMark({ n, idPrefix, onOpen }: { n: number; idPrefix: string; onOpen: (n: number) => void }) {
  const { t } = useTexts(vitaAnswer)
  return (
    <button type="button" onClick={() => {
      onOpen(n)
      requestAnimationFrame(() => document.getElementById(`${idPrefix}-c${n}`)?.scrollIntoView({ block: "nearest" }))
    }} className="mx-0.5 inline-flex min-h-6 min-w-6 items-center justify-center rounded bg-secondary px-1 align-baseline
      text-[11px] font-bold text-secondary-foreground hover:bg-accent" aria-label={t("showSource", { n })}>{n}</button>
  )
}
