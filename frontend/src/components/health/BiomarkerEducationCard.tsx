// One confirmed result explained at three levels (Phase 12, §13): what the test measures (reviewed education with
// citations, or an explicit "unavailable"), what MY recorded result means (the deterministic printed-range comparison
// and compatible history), and what to discuss with my doctor (fixed educational prompts). No diagnosis, no
// medication advice, no severity. Simple and Detailed views show the same facts; Detailed opens the method notes.
import * as React from "react"
import { AlertOctagon, BookOpenText, ChevronDown, MessageSquareText, UserRound } from "lucide-react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { ResultCard, SummaryObservation } from "@/lib/health"
import { usePrefs } from "@/lib/prefs"
import { AskVitaActions } from "./AskVitaActions"
import { BiomarkerRangeIndicator } from "./BiomarkerRangeIndicator"
import { EvidenceSourcePanel } from "./EvidenceSourcePanel"
import { MedicalGlossaryTooltip } from "./MedicalGlossaryTooltip"
import { MedicalIllustration, illustrationFor } from "./MedicalIllustration"
import { ReportComparisonCard } from "./ReportComparisonCard"
import { BUCKET, COMPARISON_REASON, StatusBadge, ToneNote, fmtDate, fmtValue, rangeText } from "./status"

const MEANING: Record<string, (o: SummaryObservation) => string> = {
  within: (o) => `Your confirmed value is inside the range printed by the laboratory (${o.reported_range}). This is an ` +
    "arithmetic comparison. It does not prove good health.",
  above: (o) => `Your confirmed value is above the range printed by the laboratory (${o.reported_range}). This is an ` +
    "arithmetic comparison, not a diagnosis. How far above says nothing about how serious it is.",
  below: (o) => `Your confirmed value is below the range printed by the laboratory (${o.reported_range}). This is an ` +
    "arithmetic comparison, not a diagnosis. How far below says nothing about how serious it is.",
  outside_expected: (o) => `Your result differs from the expected result printed by the laboratory (${o.reported_range}).`,
  unavailable: (o) => "No comparison was made: " + (COMPARISON_REASON[o.comparison_reason ?? ""] ??
    "the printed range could not be used") + ". Missing information is not treated as a good or a bad result.",
}

export function BiomarkerEducationCard({ o, card, discuss, embedded }: { o: SummaryObservation; card?: ResultCard
  discuss?: string
  /** Inside a value card (UX-03): that card already shows name, value, date and the lab's mark. */
  embedded?: boolean }) {
  const { view } = usePrefs()
  const [more, setMore] = React.useState(view === "detailed")
  React.useEffect(() => setMore(view === "detailed"), [view])
  const edu = card?.education
  const ill = illustrationFor(o.test_id)
  const headingId = `bm-${o.observation_id}`
  return (
    <article aria-labelledby={embedded ? undefined : headingId} aria-label={embedded ? `More about ${o.name}` : undefined}
      className={embedded ? "flex min-w-0 flex-col gap-3 pt-2" : "flex min-w-0 flex-col gap-4 rounded-2xl border bg-card p-4 sm:p-5"}>
      {!embedded && <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 id={headingId} className="text-lg font-semibold">{o.name}</h3>
          {o.name_on_report && o.name_on_report !== o.name && (
            <p className="text-xs text-muted-foreground">Printed on the report as “{o.name_on_report}”</p>)}
          <p className="mt-1 text-2xl font-bold tabular-nums">{fmtValue(o.value, o.comparator, o.unit)}</p>
          <p className="text-xs text-muted-foreground">Sample {fmtDate(o.sample_date)} · <MedicalGlossaryTooltip
            id="provenance">Source</MedicalGlossaryTooltip>: uploaded report you confirmed</p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <StatusBadge bucket={o.comparison} critical={o.lab_critical} />
          {o.printed_flag_text && <span className="text-sm text-muted-foreground"><MedicalGlossaryTooltip id="lab_flag">
            Lab flag</MedicalGlossaryTooltip>: <strong>{o.printed_flag_text}</strong></span>}
        </div>
      </header>}

      {!embedded && o.lab_critical && (
        <ToneNote tone="critical" role="alert" title="The laboratory marked this result as critical">
          Contact your doctor or the laboratory promptly. If you feel unwell, call <a className="font-semibold underline"
            href="tel:112">112</a>.</ToneNote>
      )}

      <Tabs defaultValue="mine" className="min-w-0">
        <TabsList className="grid h-auto w-full grid-cols-3 gap-1 p-1 group-data-[orientation=horizontal]/tabs:h-auto">
          <TabsTrigger value="measures" className="h-auto min-h-11 flex-col gap-0.5 px-1 py-1.5 text-xs whitespace-normal sm:flex-row sm:gap-1.5 sm:text-sm"><BookOpenText aria-hidden="true" />What it measures</TabsTrigger>
          <TabsTrigger value="mine" className="h-auto min-h-11 flex-col gap-0.5 px-1 py-1.5 text-xs whitespace-normal sm:flex-row sm:gap-1.5 sm:text-sm"><UserRound aria-hidden="true" />My result</TabsTrigger>
          <TabsTrigger value="discuss" className="h-auto min-h-11 flex-col gap-0.5 px-1 py-1.5 text-xs whitespace-normal sm:flex-row sm:gap-1.5 sm:text-sm"><MessageSquareText aria-hidden="true" />Discuss</TabsTrigger>
        </TabsList>

        <TabsContent value="measures" className="flex flex-col gap-3 pt-2">
          {ill && <MedicalIllustration id={ill} size="sm" />}
          {edu?.status === "available" ? (
            <>
              <div className="flex flex-col gap-2 text-sm leading-relaxed">
                {edu.sentences.map((s, i) => <p key={i} className="whitespace-pre-line">{s.text} <span className="text-xs text-muted-foreground">
                  {s.citations.map((n) => `[${n}]`).join("")}</span></p>)}
              </div>
              {edu.message && <ToneNote tone="info">{edu.message}</ToneNote>}
              <EvidenceSourcePanel citations={edu.citations} />
            </>
          ) : (
            <ToneNote tone="missing" title="Education unavailable">{edu?.message ?? "No approved reference material " +
              "about this test was found. Your confirmed result is still shown."}</ToneNote>
          )}
        </TabsContent>

        <TabsContent value="mine" className="flex flex-col gap-3 pt-2">
          <p className="text-sm leading-relaxed">{MEANING[o.comparison](o)}</p>
          <BiomarkerRangeIndicator value={o.value} comparator={o.comparator} unit={o.unit} range={o.range_used}
            label={o.name} />
          <dl className="grid grid-cols-1 gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
            <div><dt className="text-xs text-muted-foreground"><MedicalGlossaryTooltip id="printed_range">Printed range
              </MedicalGlossaryTooltip></dt><dd>{o.reported_range ?? "None printed"}</dd></div>
            <div><dt className="text-xs text-muted-foreground">Comparison</dt><dd>{BUCKET[o.comparison].label}
              {o.range_used ? ` (${rangeText(o.range_used)})` : ""}</dd></div>
          </dl>
          <div>
            <h4 className="mb-1 text-sm font-semibold"><MedicalGlossaryTooltip id="compatible">Previous compatible result
              </MedicalGlossaryTooltip></h4>
            <ReportComparisonCard o={o} />
          </div>
        </TabsContent>

        <TabsContent value="discuss" className="flex flex-col gap-2 pt-2 text-sm">
          <p className="text-muted-foreground">Questions you may want to bring to your doctor. They are general prompts,
            not advice about your care.</p>
          <ul className="list-disc space-y-1 pl-5">
            {discuss && <li>{discuss}</li>}
            <li>What does this result mean for me, given my history and any symptoms?</li>
            <li>Should this test be repeated, and when?</li>
            {o.previous_compatible?.status === "available" && <li>Is the change since my previous result important?</li>}
            {o.comparison === "unavailable" && <li>Which reference range applies to me for this test?</li>}
          </ul>
        </TabsContent>
      </Tabs>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-3">
        <button type="button" onClick={() => setMore((m) => !m)} aria-expanded={more}
          className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-primary">
          <ChevronDown className={more ? "size-4 rotate-180 transition-transform" : "size-4 transition-transform"}
            aria-hidden="true" />{more ? "Hide method and limits" : "Method and limits"}
        </button>
        <AskVitaActions name={o.name} compact />
      </div>
      {more && (
        <div className="flex flex-col gap-2 rounded-xl bg-muted/40 p-3 text-sm text-muted-foreground">
          <ul className="list-disc space-y-1 pl-4">
            {(card?.limitations ?? o.limitations).map((l) => <li key={l.code}>{l.text}</li>)}
          </ul>
          {card && <p>Review status. Comparison: {card.clinical_review_status.comparison}. Clinical rules:{" "}
            {card.clinical_review_status.rules}. Education: {card.clinical_review_status.education.replace(/_/g, " ")}.
            Engine {card.engine_version}.</p>}
          {card?.critical_screening && <p className="flex gap-1"><AlertOctagon className="size-3.5 shrink-0" aria-hidden="true" />
            {card.critical_screening.message}</p>}
        </div>
      )}
    </article>
  )
}
