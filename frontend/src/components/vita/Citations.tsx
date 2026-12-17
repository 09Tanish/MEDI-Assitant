import * as React from "react"
import { ChevronDown, ExternalLink } from "lucide-react"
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

/** One source. Retrieval similarity is deliberately not shown: it is not medical confidence. */
export function CitationCard({ c, idPrefix, open, onOpenChange }: {
  c: Citation; idPrefix: string; open?: boolean; onOpenChange?: (o: boolean) => void
}) {
  const app = applicability(c)
  return (
    <li id={`${idPrefix}-c${c.n}`} className="rounded-lg border bg-card p-3 text-sm scroll-mt-24">
      <div className="flex items-start gap-2">
        <span className="mt-0.5 inline-flex size-6 shrink-0 items-center justify-center rounded-full bg-secondary
          text-xs font-bold text-secondary-foreground" aria-hidden="true">{c.n}</span>
        <div className="min-w-0 flex-1">
          <div className="font-semibold break-words">{c.title}</div>
          <div className="mt-0.5 text-xs text-muted-foreground">
            {[c.organization, c.publication_date ? `Published ${c.publication_date}` : "Publication date not stated",
              c.geography].filter(Boolean).join(" · ")}
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Badge variant={c.review_status === "approved" ? "secondary" : "outline"}>
              {REVIEW[c.review_status] ?? c.review_status}</Badge>
            {c.population && <Badge variant="outline">Population: {c.population}</Badge>}
            {c.content_kind && <Badge variant="outline">{c.content_kind.replace(/_/g, " ")}</Badge>}
          </div>
          {app && <p className="mt-2 text-xs text-muted-foreground"><span className="font-medium">Applicability / limits:
            </span> {app}</p>}
          <Collapsible open={open} onOpenChange={onOpenChange}>
            <CollapsibleTrigger className="mt-2 inline-flex min-h-9 items-center gap-1 rounded text-xs font-medium
              text-primary hover:underline data-[state=open]:[&>svg]:rotate-180">
              Source passage <ChevronDown className="size-4 transition-transform" aria-hidden="true" />
            </CollapsibleTrigger>
            <CollapsibleContent>
              <blockquote className="mt-2 border-l-2 border-primary/40 pl-3 text-xs leading-relaxed whitespace-pre-line">
                {c.excerpt}
                {(c.section || c.page) && <footer className="mt-1 text-muted-foreground">
                  {[c.section, c.page ? `page ${c.page}` : null].filter(Boolean).join(", ")}</footer>}
              </blockquote>
            </CollapsibleContent>
          </Collapsible>
          {c.source_url && (
            <a href={c.source_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex min-h-9
              items-center gap-1 text-xs font-medium text-primary hover:underline break-all">
              Open original source <ExternalLink className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="sr-only">(opens in a new tab)</span>
            </a>
          )}
        </div>
      </div>
    </li>
  )
}

export function CitationList({ citations, idPrefix, openN, setOpenN }: {
  citations: Citation[]; idPrefix: string; openN: number | null; setOpenN: (n: number | null) => void
}) {
  if (!citations.length) return null
  return (
    <section aria-label="Sources" className="mt-3">
      <h3 className="mb-2 text-xs font-semibold tracking-wide text-muted-foreground uppercase">Sources</h3>
      <ol className="flex flex-col gap-2">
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

export function useOpenCitation() {
  return React.useState<number | null>(null)
}
