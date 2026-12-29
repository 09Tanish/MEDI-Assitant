// A quoted answer as a picture first and text on request (VITA remediation): the key point, where it is in the body, and one tile
// for each side of the subject. Every word is quoted from a source; the tiles count and group, they do not summarise or judge.
import * as React from "react"
import { Activity, ChevronDown, CircleHelp, FlaskConical, HeartPulse, Pill, ShieldCheck, Siren, SpellCheck, Users } from "lucide-react"
import { AnswerText, splitQuote } from "@/components/AnswerText"
import { BodyMap } from "@/components/health/BodyMap"
import { MedicalIllustration } from "@/components/health/MedicalIllustration"
import type { AnswerPart, BodyPlace, Sentence } from "@/lib/types"
import { cn } from "@/lib/utils"
import { useTexts } from "@/i18n/page"
import { vitaAnswer } from "@/i18n/pages/vita"

const ICON: Record<string, typeof Activity> = { symptoms: Activity, causes: CircleHelp, risk: Users, complications: Siren,
  tests: FlaskConical, treatment: Pill, prevention: ShieldCheck }

/** How many separate things the quoted text lists. */
export function pointCount(sentences: Sentence[]): number {
  return sentences.reduce((n, s) => n + (splitQuote(s.text).items.length || 1), 0)
}

export function PartDetail({ part, cite }: { part: AnswerPart; cite: (n: number) => React.ReactNode }) {
  return (
    <div className="flex flex-col gap-3 text-sm leading-relaxed">
      {part.sentences.map((s, i) => {
        const { lead, items } = splitQuote(s.text)
        return (
          <div key={i}>
            <p>{lead}{s.citations.map((n) => <React.Fragment key={n}>{cite(n)}</React.Fragment>)}</p>
            {items.length > 0 && <ul className="mt-2 grid gap-1.5 sm:grid-cols-2">
              {items.map((x, j) => <li key={j} className="flex gap-2 rounded-lg bg-muted px-3 py-2">
                <span className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" aria-hidden="true" /><span className="min-w-0">{x}</span></li>)}
            </ul>}
          </div>)
      })}
    </div>
  )
}

function BodyPlaceCard({ place }: { place: BodyPlace }) {
  const { t } = useTexts(vitaAnswer)
  return (
    <a href={`/body?part=${place.id}`} className="flex shrink-0 items-center gap-3 rounded-xl bg-brand-pale-blue p-3 text-sm
      hover:ring-2 hover:ring-primary/40 sm:w-36 sm:flex-col sm:text-center">
      <BodyMap systems={[{ id: place.id, name: place.name, map_region: place.map_region }]} current={place.id} className="h-24 w-auto sm:h-32" />
      <span><span className="block text-xs text-muted-foreground">{t("whereInBody")}</span>
        <span className="font-semibold text-primary underline">{place.name}</span></span>
    </a>
  )
}

export function HealthAnswer({ title, sentences, parts = [], body, readAs = [], cite, after }: {
  title?: string | null; sentences: Sentence[]; parts?: AnswerPart[]; body?: BodyPlace | null
  readAs?: { typed: string; read: string }[]; cite: (n: number) => React.ReactNode
  /** shown directly under the short answer, before the topics */
  after?: React.ReactNode
}) {
  const { t, rich } = useTexts(vitaAnswer)
  const id = React.useId()
  const [open, setOpen] = React.useState<string | null>(null)
  const shown = parts.find((p) => p.id === open)
  const [first, ...rest] = sentences
  const lead = first && splitQuote(first.text)
  return (
    <section className="overflow-hidden rounded-2xl border bg-card" aria-label={title ? t("about", { title }) : t("answer")} data-testid="health-answer">
      {readAs.length > 0 && <p className="flex items-center gap-2 border-b bg-info px-4 py-2 text-sm text-info-foreground">
        <SpellCheck className="size-4 shrink-0" aria-hidden="true" /><span>{rich("showingFor", {
          read: <strong>{readAs.map((x) => x.read).join(", ")}</strong>, typed: readAs.map((x) => x.typed).join(", ") })}</span></p>}
      <div className="flex flex-col gap-4 p-4 sm:flex-row">
        <div className="min-w-0 flex-1">
          {title && <h3 className="mb-2 flex items-center gap-2 text-lg font-bold"><HeartPulse className="size-5 shrink-0 text-primary"
            aria-hidden="true" />{title}</h3>}
          {lead && lead.items.length === 0 && parts.length > 0 ? <>
            <p className="border-l-4 border-primary pl-3 text-base leading-relaxed font-medium">{lead.lead}
              {first.citations.map((n) => <React.Fragment key={n}>{cite(n)}</React.Fragment>)}</p>
            <AnswerText className="mt-2 flex flex-col gap-2 text-sm leading-relaxed" sentences={rest} cite={cite} /></>
            : <AnswerText className="flex flex-col gap-2 text-[15px] leading-relaxed" sentences={sentences} cite={cite} />}
          {after && <div className="mt-3">{after}</div>}
        </div>
        {body && <BodyPlaceCard place={body} />}
      </div>
      {parts.length > 0 && (
        <div className="border-t p-4">
          <p className="mb-2 text-xs font-medium text-muted-foreground">{t("chooseTopic")}</p>
          <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(10.5rem,45%),1fr))] gap-2">
            {parts.map((p) => {
              const Icon = ICON[p.id] ?? Activity, on = p.id === open, n = pointCount(p.sentences)
              return (
                <li key={p.id}>
                  <button type="button" aria-expanded={on} aria-controls={`${id}-detail`} onClick={() => setOpen(on ? null : p.id)}
                    className={cn("flex h-full min-h-14 w-full items-center gap-2.5 rounded-xl border p-2.5 text-left hover:border-primary/60",
                      on ? "border-primary bg-accent text-accent-foreground" : "bg-background")}>
                    <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-brand-pale-blue text-primary"
                      aria-hidden="true"><Icon className="size-5" /></span>
                    <span className="min-w-0 flex-1"><span className="block text-sm font-semibold">{p.title}</span>
                      <span className="block text-xs text-muted-foreground">{t(n === 1 ? "onePoint" : "points", { count: n })}</span></span>
                    <ChevronDown className={cn("hidden size-4 shrink-0 transition-transform min-[420px]:block", on && "rotate-180")} aria-hidden="true" />
                  </button>
                </li>)
            })}
          </ul>
          <div id={`${id}-detail`} role="region" aria-live="polite" aria-label={shown ? shown.title : t("topicDetails")}
            className={cn(shown && "mt-3 rounded-xl border bg-background p-3")}>
            {shown && <><h4 className="mb-2 font-semibold">{shown.title}</h4><PartDetail part={shown} cite={cite} />
              {shown.id === "symptoms" && <p className="mt-3 text-sm font-medium text-emergency">{rich("emergencyCall", {
                number: <a className="underline" href="tel:112">112</a> })}</p>}</>}
          </div>
        </div>
      )}
      {parts.length > 0 && body?.illustrations.map((x) => <MedicalIllustration key={x} id={x} size="sm" className="mx-4 mb-4" />)}
    </section>
  )
}
