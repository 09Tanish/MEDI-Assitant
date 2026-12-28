import { BadgeCheck, ChevronDown, ExternalLink, FileClock } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import type { Citation } from "@/lib/types"

const REVIEW: Record<string, string> = {
  approved: "Approved source", pending_review: "Not yet clinically reviewed", rejected: "Rejected",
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
  const app = applicability(c)
  const passages = c.passages?.length ? c.passages : [{ excerpt: c.excerpt, section: c.section, page: c.page }]
  const reviewed = c.review_status === "approved"
  const Review = reviewed ? BadgeCheck : FileClock
  return (
    <li id={`${idPrefix}-c${c.n}`} className="min-w-0 rounded-xl border bg-card text-sm scroll-mt-24 has-data-[state=open]:sm:col-span-2">
      <Collapsible open={open} onOpenChange={onOpenChange}>
        <CollapsibleTrigger className="flex min-h-14 w-full items-center gap-2.5 rounded-xl p-2.5 text-left hover:bg-accent/50
          data-[state=open]:[&>svg]:rotate-180">
          <span className="inline-flex size-7 shrink-0 items-center justify-center rounded-full bg-secondary
            text-xs font-bold text-secondary-foreground"><span className="sr-only">Source </span>{c.n}</span>
          <span className="min-w-0 flex-1">
            <span className="line-clamp-2 font-semibold break-words">{c.title}</span>
            <span className="block truncate text-sm text-muted-foreground">{c.organization}</span>
            <span className="mt-0.5 flex items-center gap-1 text-sm text-muted-foreground"><Review className="size-3.5 shrink-0"
              aria-hidden="true" />{REVIEW[c.review_status] ?? c.review_status}</span>
          </span>
          <ChevronDown className="size-4 shrink-0 transition-transform" aria-hidden="true" />
        </CollapsibleTrigger>
        <CollapsibleContent className="border-t px-3 pt-2 pb-3">
          <p className="text-xs text-muted-foreground">
            {[c.publication_date ? `Published ${c.publication_date}` : "Publication date not stated", c.geography].filter((x) => x?.length)
              .map((x) => String(x).replace(/_/g, " ")).join(" · ")}</p>
          <div className="mt-2 flex flex-wrap gap-1.5 empty:hidden">
            {c.population?.length ? <Badge variant="outline">Population: {c.population}</Badge> : null}
            {c.content_kind && <Badge variant="outline">{c.content_kind.replace(/_/g, " ")}</Badge>}
          </div>
          {app && <p className="mt-2 text-sm text-muted-foreground"><span className="font-medium">Applicability / limits:
            </span> {app}</p>}
          <h4 className="mt-2 text-sm font-semibold">Source passage{passages.length > 1 ? "s" : ""}</h4>
          {passages.map((x, i) => (
            <blockquote key={i} className="mt-2 max-h-64 overflow-y-auto border-l-2 border-primary/40 pl-3 text-xs leading-relaxed
              whitespace-pre-line" tabIndex={0}>
              {x.excerpt}
              {(x.section || x.page) && <footer className="mt-1 text-muted-foreground">
                {[x.section, x.page ? `page ${x.page}` : null].filter(Boolean).join(", ")}</footer>}
            </blockquote>))}
          {c.source_url && (
            <a href={c.source_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex min-h-9
              items-center gap-1 text-xs font-medium text-primary hover:underline break-all">
              Open original source <ExternalLink className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="sr-only">(opens in a new tab)</span>
            </a>
          )}
        </CollapsibleContent>
      </Collapsible>
    </li>
  )
}

export function CitationList({ citations, idPrefix, openN, setOpenN }: {
  citations: Citation[]; idPrefix: string; openN: number | null; setOpenN: (n: number | null) => void
}) {
  if (!citations.length) return null
  return (
    <section aria-label="Sources" className="mt-3">
      <h3 className="mb-2 text-xs font-semibold tracking-wide text-muted-foreground uppercase">Sources ({citations.length})</h3>
      <ol className="grid items-start gap-2 sm:grid-cols-2">
        {citations.map((c) => <CitationCard key={c.n} c={c} idPrefix={idPrefix} open={openN === c.n}
          onOpenChange={(o) => setOpenN(o ? c.n : null)} />)}
      </ol>
    </section>
  )
}

export function CiteMark({ n, idPrefix, onOpen }: { n: number; idPrefix: string; onOpen: (n: number) => void }) {
  return (
    <button type="button" onClick={() => {
      onOpen(n)
      requestAnimationFrame(() => document.getElementById(`${idPrefix}-c${n}`)?.scrollIntoView({ block: "nearest" }))
    }} className="mx-0.5 inline-flex min-h-6 min-w-6 items-center justify-center rounded bg-secondary px-1 align-baseline
      text-[11px] font-bold text-secondary-foreground hover:bg-accent" aria-label={`Show source ${n}`}>{n}</button>
  )
}
