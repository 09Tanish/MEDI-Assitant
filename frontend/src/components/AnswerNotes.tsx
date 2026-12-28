// Phase 19: notices that keep an answer honest. A partial, corrected or withheld answer says so in words, next to the text.
import { useTexts } from "@/i18n/page"
import { answerNotes } from "@/i18n/pages/answerNotes"
import type { Abstention, RelatedSource } from "@/lib/types"

const web = (u: string | null) => (u && /^https?:\/\//i.test(u) ? u : null)

export function AnswerNotes({ premise, limitations, abstention }: {
  premise?: string | null; limitations?: string[] | null; abstention?: Abstention | null }) {
  const { t } = useTexts(answerNotes)
  if (!premise && !limitations?.length && !abstention) return null
  return (
    <div className="mt-2 flex flex-col gap-2 text-sm">
      {premise && <p role="note" className="rounded-lg border border-status-outside/40 bg-status-outside-soft p-3">{premise}</p>}
      {limitations?.map((x, i) => <p key={i} role="note" className="rounded-lg bg-muted px-3 py-2">{x}</p>)}
      {abstention && (
        <div role="note" className="rounded-lg bg-muted px-3 py-2">
          <p>{abstention.explanation}</p>
          {abstention.next_steps.length > 0 && <>
            <p className="mt-1 font-medium">{t("whatYouCanDo")}</p>
            <ul className="list-disc pl-5">{abstention.next_steps.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
        </div>
      )}
    </div>
  )
}

export function RelatedSources({ items, note }: { items?: RelatedSource[] | null; note?: string | null }) {
  const { t } = useTexts(answerNotes)
  if (!items?.length) return null
  return (
    <section aria-label={t("related")} className="mt-3 rounded-lg border border-dashed p-3 text-sm">
      <h3 className="font-semibold">{t("related")}</h3>
      <ul className="my-1 list-disc pl-5">{items.map((x, i) => (
        <li key={i}>{web(x.source_url) ? <a className="text-primary underline" href={web(x.source_url)!} target="_blank"
          rel="noopener noreferrer">{x.title}</a> : x.title}{x.organization ? ` (${x.organization})` : ""}</li>))}</ul>
      {note && <p className="text-xs text-muted-foreground">{note}</p>}
    </section>
  )
}
