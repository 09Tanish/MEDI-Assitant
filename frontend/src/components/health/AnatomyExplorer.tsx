// The flat body explorer (UX-05): a registered drawing with numbered places as real buttons, and the same numbered list.
// Choosing in one selects in the other. It shows what the server delivers and reads no personal record, so every person
// sees the same page. Without the drawing the list still works.
import * as React from "react"
import { Check, X } from "lucide-react"
import { MedicalIllustration, illustrationShown } from "@/components/health/MedicalIllustration"
import { Panel } from "@/components/page"
import { MedicalText, useI18n } from "@/lib/i18n"
import { cn } from "@/lib/utils"

export interface Place { id: string; number: number; name: string; x: number; y: number; review_state: string
  sentence_status: string; sentence: { quote: string; source: { title: string; organization: string; url: string | null
    publication_date: string | null; review_status: string } } | null }
export interface Anatomy { drawing: string; places: Place[] }

export function AnatomyExplorer({ anatomy }: { anatomy: Anatomy | null }) {
  const { t } = useI18n()
  const [selected, setSelected] = React.useState<number | null>(null)
  const [broken, setBroken] = React.useState(false)
  const root = React.useRef<HTMLDivElement>(null)
  const info = React.useRef<HTMLDivElement>(null)
  if (!anatomy) return <p className="text-sm text-muted-foreground"><MedicalText k="body.places.notDelivered" /></p>
  const place = anatomy.places.find((p) => p.number === selected)
  const drawn = !broken && illustrationShown(anatomy.drawing)
  const close = () => {
    // The Close button goes away with the text, so the focus returns to the part in the list.
    if (info.current?.contains(document.activeElement))
      root.current?.querySelector<HTMLElement>(`[data-list] button[data-place="${selected}"]`)?.focus()
    setSelected(null)
  }
  const keys = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") return close()
    const from = (e.target as HTMLElement).closest<HTMLElement>("button[data-place]")
    if (!from || e.altKey || e.ctrlKey || e.metaKey) return
    const all = [...from.closest("[data-places]")!.querySelectorAll<HTMLElement>("button[data-place]")]
    const i = all.indexOf(from)
    const to = ({ ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: all.length - 1 } as
      Record<string, number>)[e.key]
    if (to === undefined) return
    e.preventDefault()
    const next = all[(to + all.length) % all.length]
    next.focus()
    setSelected(Number(next.dataset.place))
  }
  const fromList = (n: number) => {
    setSelected(n)
    requestAnimationFrame(() => info.current?.scrollIntoView?.({ block: "nearest" }))  // on a phone it is above the list
  }
  const markers = (
    <div role="group" aria-label={t("body.places.drawing")} data-places className="absolute inset-0">
      {anatomy.places.map((p) => (
        <button key={p.id} type="button" data-place={p.number} aria-label={`${p.number}. ${p.name}`} title={p.name}
          aria-pressed={p.number === selected} onClick={() => setSelected(p.number)} style={{ left: `${p.x}%`, top: `${p.y}%` }}
          className={cn("absolute flex size-6 -translate-x-1/2 -translate-y-1/2 cursor-pointer items-center justify-center rounded-full border-2 text-xs font-bold leading-none",
            // The chosen marker is filled and has a ring outside it, so colour is not the only sign. All stay 24 px.
            p.number === selected ? "z-10 border-card bg-primary text-primary-foreground outline-[3px] outline-offset-1 outline-black"
              : "border-primary bg-card text-foreground")}>{p.number}</button>))}
    </div>)
  return (
    <Panel className="flex min-w-0 flex-col gap-3 max-sm:p-2">
      <div ref={root} onKeyDown={keys} className="flex min-w-0 flex-col gap-3">
        <div><h3 className="font-semibold">{t("body.places.title")}</h3>
          <p className="text-sm text-muted-foreground">{t("body.places.hint")}</p>
          {anatomy.places.some((p) => p.review_state !== "approved") &&
            <p className="text-sm text-muted-foreground"><MedicalText k="body.places.unchecked" /></p>}</div>
        <div className={cn("grid min-w-0 gap-3", drawn && "xl:grid-cols-[minmax(0,1fr)_16rem] xl:items-start")}>
          {drawn ? <MedicalIllustration id={anatomy.drawing} overlay={markers} onError={() => setBroken(true)} className="min-w-0 max-sm:p-1" />
            : <p className="text-sm text-muted-foreground">{t("body.places.noDrawing")}</p>}
          <div className="flex min-w-0 flex-col gap-3">
            <div ref={info} aria-live="polite" className="empty:hidden">
              {place && <div className="rounded-lg border-2 border-primary p-3">
                <div className="flex items-start justify-between gap-2">
                  <h4 className="min-w-0 pt-2 font-semibold">{place.number}. {place.name}</h4>
                  <button type="button" onClick={close} className="inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1 rounded-md px-2 text-sm font-medium text-primary">
                    <X className="size-4" aria-hidden="true" />{t("body.places.close")}</button>
                </div>
                {place.sentence ? <figure className="mt-1">
                  <blockquote className="text-sm leading-relaxed">{place.sentence.quote}</blockquote>
                  <figcaption className="mt-1 text-sm text-muted-foreground">
                    {place.sentence.source.url ? <a className="underline" href={place.sentence.source.url} target="_blank"
                      rel="noopener noreferrer">{place.sentence.source.title}</a> : place.sentence.source.title}
                    , {place.sentence.source.organization}
                    {place.sentence.source.publication_date ? `, ${place.sentence.source.publication_date}` : ""}.{" "}
                    {place.sentence.source.review_status !== "approved" && <MedicalText k="body.places.sourceUnreviewed" />}</figcaption>
                </figure> : <p className="mt-1 text-sm"><MedicalText
                  k={place.sentence_status === "not_stored" ? "body.places.none" : "body.places.noSource"} /></p>}
              </div>}
            </div>
            <ol className="grid grid-cols-1 gap-1 sm:grid-cols-2 xl:grid-cols-1" aria-label={t("body.places.list")} data-places data-list>
              {anatomy.places.map((p) => (
                <li key={p.id}><button type="button" data-place={p.number} aria-pressed={p.number === selected}
                  onClick={() => fromList(p.number)}
                  className={cn("flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm font-medium hover:border-primary/50",
                    p.number === selected ? "border-primary bg-accent font-bold text-accent-foreground" : "border-border")}>
                  <span className="w-6 shrink-0 tabular-nums">{p.number}.</span><span className="min-w-0 flex-1 break-words">{p.name}</span>
                  {p.number === selected && <Check className="size-4 shrink-0" aria-hidden="true" />}</button></li>))}
            </ol>
          </div>
        </div>
      </div>
    </Panel>
  )
}
