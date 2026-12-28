// Results of one confirmed report as value cards by topic (UX-03): value, unit, the range printed on this report as a
// line, and words. Behind "Details": the previous compatible value, what the test measures (stored text only), where the
// value comes from, the original page and VITA. A topic only helps to find a result (the grouping of My Body); it says
// nothing about an organ, and no organ or card is coloured by a value.
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { Eye, Filter } from "lucide-react"
import { BiomarkerEducationCard } from "@/components/health/BiomarkerEducationCard"
import { ValueCard } from "@/components/health"
import { SourcePage } from "@/components/labs/SourceVerification"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"
import type { LabReport, ReportSummary, ResultCard, ReviewObservation, SummaryObservation } from "@/lib/health"

const OUTSIDE = new Set(["above", "below", "outside_expected"])
const OTHER = "Other results"
export interface Topic { name: string; lab_tests?: string[] }

/** Topics in the stored order, then everything no topic lists. */
export function byTopic(obs: SummaryObservation[], topics: Topic[]): [string, SummaryObservation[]][] {
  const groups = new Map<string, SummaryObservation[]>(topics.map((t) => [t.name, []]))
  groups.set(OTHER, [])
  for (const o of obs) {
    const name = topics.find((t) => o.test_id && t.lab_tests?.includes(o.test_id))?.name ?? OTHER
    groups.get(name)!.push(o)
  }
  return [...groups].filter(([, list]) => list.length)
}

function OriginalPage({ reportId, o }: { reportId: string; o: ReviewObservation }) {
  const [open, setOpen] = React.useState(false)
  return (
    <div className="flex flex-col gap-2">
      <Button variant="outline" size="sm" className="min-h-11 self-start" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Eye aria-hidden="true" />{open ? "Hide the original page" : "Show the original page"}</Button>
      {open && <SourcePage reportId={reportId} o={o} />}
    </div>
  )
}

export function ResultsByTopic({ s, cards, report }: { s: ReportSummary; cards?: ResultCard[]; report: LabReport }) {
  const [only, setOnly] = React.useState(false)
  const systems = useQuery({ queryKey: ["body-systems"], staleTime: Infinity,
    queryFn: () => api<{ systems: Topic[] }>("GET", "/experience/body-systems") })
  const obs = useQuery({ queryKey: ["lab-obs", report.id],
    queryFn: () => api<{ observations: ReviewObservation[] }>("GET", `/labs/reports/${report.id}/observations`) })
  const read = new Map((obs.data?.observations ?? []).map((o) => [o.id, o]))
  const cardById = new Map((cards ?? []).map((c) => [c.observation_id, c]))
  const discuss = new Map(s.discussion_points.map((d) => [d.observation_id, d.text]))
  const outside = s.observations.filter((o) => OUTSIDE.has(o.comparison))
  const notCompared = s.observations.filter((o) => o.comparison === "unavailable").length
  const groups = byTopic(only ? outside : s.observations, systems.data?.systems ?? [])
  const source = (o: SummaryObservation) => {
    const r = read.get(o.observation_id)
    const page = r?.provenance?.page ?? r?.source_page
    const corrected = r && ["value", "unit", "reference_range"].some((k) => k in r.corrections)
    return <>{s.report.lab_name ?? "Laboratory not recorded"}{page ? `, page ${page}` : ""}
      {r?.raw.source === "user_entered" ? <span className="block">Typed by you from the report</span>
        : corrected ? <span className="block">Corrected by you; read as {r.raw.value_text ?? "nothing"} {r.raw.unit_text}</span> : null}
      {o.printed_flag_text && <span className="block">Lab flag: {o.printed_flag_text}</span>}</>
  }
  return (
    <section aria-labelledby="results" className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="results" className="text-xl font-bold tracking-tight">Results</h2>
        <Button variant={only ? "default" : "outline"} className="h-auto min-h-11 whitespace-normal" aria-pressed={only}
          onClick={() => setOnly(!only)}><Filter aria-hidden="true" />Outside the printed range ({outside.length})</Button>
      </div>
      <p className="text-sm text-muted-foreground" role="status">
        {only ? `Showing ${outside.length} of ${s.observations.length} results.` : `${s.observations.length} results.`}
        {notCompared > 0 && ` ${notCompared} could not be compared with a printed range${only ? " and are not in this filter" : ""}.`}
        {" "}Topics only help you find a result.</p>
      {groups.map(([name, list]) => (
        <div key={name} className="flex min-w-0 flex-col gap-2">
          <h3 className="font-semibold">{name}</h3>
          <div className="grid gap-3 xl:grid-cols-2 xl:items-start">
            {list.map((o) => (
              <div key={o.observation_id} id={`bm-${o.observation_id}`} className="min-w-0 scroll-mt-20">
                <ValueCard as="h4" name={o.name} value={o.value} comparator={o.comparator} unit={o.unit} range={o.range_used}
                  reportedRange={o.reported_range} comparison={o.comparison} date={o.sample_date} source={source(o)} confirmed
                  labCritical={o.lab_critical}>
                  <BiomarkerEducationCard embedded o={o} card={cardById.get(o.observation_id)}
                    discuss={discuss.get(o.observation_id)} />
                  {read.get(o.observation_id) && <OriginalPage reportId={report.id} o={read.get(o.observation_id)!} />}
                </ValueCard>
              </div>
            ))}
          </div>
        </div>
      ))}
    </section>
  )
}
