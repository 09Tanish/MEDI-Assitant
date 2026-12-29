// Sources behind educational text, with their review status always visible (Phase 12, §13).
import { BookOpenText, ExternalLink } from "lucide-react"
import { useTexts } from "@/i18n/page"
import { resultCard } from "@/i18n/pages/resultCard"
import type { Citation } from "@/lib/types"

export function EvidenceSourcePanel({ citations, title: given }: { citations: (Citation & { n?: number })[]
  title?: string }) {
  const { t } = useTexts(resultCard)
  if (!citations.length) return null
  const title = given ?? t("sources")
  return (
    <section aria-label={title} className="rounded-xl border bg-muted/30 p-3">
      <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
        <BookOpenText className="size-3.5" aria-hidden="true" />{title}</h4>
      <ol className="flex flex-col gap-2 text-sm">
        {citations.map((c, i) => {
          const approved = c.review_status === "approved"
          const safe = c.source_url && /^https?:\/\//.test(c.source_url)
          return (
            <li key={c.chunk_id ?? i} className="flex gap-2">
              <span className="font-semibold tabular-nums">[{c.n ?? i + 1}]</span>
              <span className="min-w-0">
                {safe ? <a href={c.source_url!} target="_blank" rel="noopener noreferrer"
                  className="font-medium text-primary underline-offset-2 hover:underline">{c.title}
                  <ExternalLink className="ml-1 inline size-3" aria-label={t("newTab")} /></a>
                  : <span className="font-medium">{c.title}</span>}
                <span className="block text-sm text-muted-foreground">{c.organization ?? t("noOrganisation")}
                  {c.publication_date ? ` · ${c.publication_date}` : ""} · {approved ? t("approvedSource")
                  : t("unreviewedSource")}</span>
              </span>
            </li>
          )
        })}
      </ol>
    </section>
  )
}
