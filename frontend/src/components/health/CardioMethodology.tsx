// Heart-health methods (Phase 23): which published methods exist, what they need, what is missing and why no estimate
// is shown. No gauge, no score, no colour-coded risk. A number appears only if the server returns an estimate from an
// approved, release-gated model; this component never calculates one.
import { useQuery } from "@tanstack/react-query"
import { CircleCheck, CircleDashed, HeartPulse, TriangleAlert } from "lucide-react"
import { ErrorState, Panel } from "@/components/page"
import { ToneNote, fmtDate } from "@/components/health/status"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"

interface CardioInput { status: string; measured_at?: string; recorded_for?: string; age_days?: number; source_kind?: string; note?: string }
export interface CardioModel { model_id: string; name: string; category: string; state: string; state_text: string
  inputs_required: string[]; inputs_missing: string[]; inputs_not_usable: Record<string, string[] | null>
  applicability_problems: string[]; indian_applicability: string; limitations: string[]
  estimate: null | { risk_percent_1dp: number; horizon_years: number; outcome: string; model_version: string
    confidence_interval_note: string } }
export interface CardioAssessment { inputs: Record<string, CardioInput>; models: CardioModel[]
  cardiac_arrest_note: string; notes: string[] }

// Why each input is asked for, in plain words. Explanations only: no thresholds and no judgement of the value.
const INPUT: Record<string, { label: string; why: string }> = {
  age: { label: "Age", why: "The methods were built for certain ages, and risk changes with age." },
  sex: { label: "Sex", why: "The published methods have separate equations for men and women, and no others." },
  sbp_mmhg: { label: "Blood pressure (upper number)", why: "High pressure strains the heart and blood vessels." },
  bmi: { label: "Body mass index", why: "Calculated from the height and weight you record." },
  current_smoker: { label: "Smoking", why: "Smoking damages blood vessels. These methods do not count smokeless tobacco." },
  diabetes: { label: "Diabetes", why: "Diabetes raises the chance of heart disease." },
  cardiovascular_history: { label: "Past heart disease or stroke",
    why: "These methods are only for people who have not had heart disease. No answer is never read as “no”." },
  total_cholesterol_mmol_l: { label: "Total cholesterol (mmol/L)", why: "From a confirmed lab report in this unit." },
}
const STATUS: Record<string, string> = {
  available: "Recorded", missing: "Not recorded", no_consent: "Consent not given", declined: "Preferred not to say",
  not_usable: "Cannot be used yet", pending_confirmation_only: "Waiting for you to confirm",
  not_recorded_by_design: "Not collected",
}

export function CardioMethodologyView({ data }: { data: CardioAssessment }) {
  const main = data.models.filter((m) => m.model_id.startsWith("globorisk_"))
  const keys = [...new Set(main.flatMap((m) => m.inputs_required))]
  const estimates = data.models.filter((m) => m.estimate)
  const others = data.models.filter((m) => m.category === "risk_prediction")
  return (
    <Panel className="flex flex-col gap-4">
      <div className="flex items-center gap-3">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-brand-lavender text-primary">
          <HeartPulse className="size-5" aria-hidden="true" /></span>
        <h3 className="font-semibold">Heart-health methods</h3>
      </div>
      {estimates.length === 0
        ? <ToneNote tone="info" title="No heart-risk estimate is shown">
            No method has been approved by a clinician for use here. This is not a sign that your risk is high or low.</ToneNote>
        : estimates.map((m) => (
          <ToneNote key={m.model_id} tone="info" title={`${m.name}: ${m.estimate!.risk_percent_1dp}% over ${m.estimate!.horizon_years} years`}>
            Outcome: {m.estimate!.outcome}. {m.estimate!.confidence_interval_note} It describes groups of people with
            similar answers, not what will happen to you. {m.indian_applicability}</ToneNote>))}
      <div>
        <h4 className="mb-2 text-sm font-semibold">What these methods usually need</h4>
        <ul className="grid gap-2 sm:grid-cols-2">{keys.map((k) => {
          const i = data.inputs[k] ?? { status: "missing" }
          const ok = i.status === "available"
          const Icon = ok ? CircleCheck : i.status === "not_usable" ? TriangleAlert : CircleDashed
          const when = i.measured_at ?? i.recorded_for
          return (
            <li key={k} className="flex gap-2 rounded-xl border p-3 text-sm">
              <Icon className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
              <div className="min-w-0"><div className="font-medium">{INPUT[k]?.label ?? k.replaceAll("_", " ")}</div>
                <div>{STATUS[i.status] ?? i.status.replaceAll("_", " ")}{ok && when ? `, ${fmtDate(when)}` : ""}</div>
                {i.status === "not_usable" && i.note && <div className="text-xs">{i.note}</div>}
                <div className="text-xs text-muted-foreground">{INPUT[k]?.why}</div></div>
            </li>)
        })}</ul>
        <p className="mt-2 text-sm text-muted-foreground">Missing information is never treated as normal or as a sign of
          poor health. See <a className="underline" href="/trends">your trends</a> for past readings.</p>
      </div>
      <Accordion type="single" collapsible>
        <AccordionItem value="methods">
          <AccordionTrigger>How the published methods compare</AccordionTrigger>
          <AccordionContent>
            <ul className="flex flex-col gap-3 text-sm">{others.map((m) => (
              <li key={m.model_id}><div className="font-medium">{m.name}</div>
                <div>{m.state_text}</div>
                <div className="text-muted-foreground">For people in India: {m.indian_applicability}</div></li>))}</ul>
          </AccordionContent>
        </AccordionItem>
      </Accordion>
      <p className="text-sm"><strong>Cardiac arrest is different.</strong> {data.cardiac_arrest_note}</p>
    </Panel>
  )
}

export function CardioMethodology() {
  const q = useQuery({ queryKey: ["cardio-assessment"], queryFn: () => api<CardioAssessment>("GET", "/cardio/assessment") })
  if (q.isLoading) return <Skeleton className="h-64" />
  if (q.isError) return <ErrorState error={q.error} what="Heart-health methods" />
  return <CardioMethodologyView data={q.data!} />
}
