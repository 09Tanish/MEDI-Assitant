// Heart-health methods (Phase 23): which published methods exist, what they need, what is missing and why no estimate
// is shown. No gauge, no score, no colour-coded risk. A number appears only if the server returns an estimate from an
// approved, release-gated model; this component never calculates one.
import { useQuery } from "@tanstack/react-query"
import { CircleCheck, CircleDashed, HeartPulse, TriangleAlert } from "lucide-react"
import { ErrorState, Panel } from "@/components/page"
import { ToneNote, fmtDate } from "@/components/health/status"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion"
import { Skeleton } from "@/components/ui/skeleton"
import { useTexts } from "@/i18n/page"
import { cardio } from "@/i18n/pages/cardio"
import { api } from "@/lib/api"

interface CardioInput { status: string; measured_at?: string; recorded_for?: string; age_days?: number; source_kind?: string; note?: string }
export interface CardioModel { model_id: string; name: string; category: string; state: string; state_text: string
  inputs_required: string[]; inputs_missing: string[]; inputs_not_usable: Record<string, string[] | null>
  applicability_problems: string[]; indian_applicability: string; limitations: string[]
  estimate: null | { risk_percent_1dp: number; horizon_years: number; outcome: string; model_version: string
    confidence_interval_note: string } }
export interface CardioAssessment { inputs: Record<string, CardioInput>; models: CardioModel[]
  cardiac_arrest_note: string; notes: string[] }

// Why each input is asked for is in i18n/pages/cardio: explanations only, no thresholds and no judgement of the value.
type CardioKey = keyof typeof cardio.texts
const has = (key: string): key is CardioKey => Object.hasOwn(cardio.texts, key)

export function CardioMethodologyView({ data }: { data: CardioAssessment }) {
  const { t, rich } = useTexts(cardio)
  const known = (key: string) => has(key) ? t(key) : undefined
  const main = data.models.filter((m) => m.model_id.startsWith("globorisk_"))
  const keys = [...new Set(main.flatMap((m) => m.inputs_required))]
  const estimates = data.models.filter((m) => m.estimate)
  const others = data.models.filter((m) => m.category === "risk_prediction")
  return (
    <Panel className="flex flex-col gap-4">
      <div className="flex items-center gap-3">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-brand-lavender text-primary">
          <HeartPulse className="size-5" aria-hidden="true" /></span>
        <h3 className="font-semibold">{t("heading")}</h3>
      </div>
      {estimates.length === 0
        ? <ToneNote tone="info" title={t("noneTitle")}>{t("noneBody")}</ToneNote>
        : estimates.map((m) => (
          <ToneNote key={m.model_id} tone="info" title={t("estimateTitle", { name: m.name, percent: m.estimate!.risk_percent_1dp,
            years: m.estimate!.horizon_years })}>
            {t("estimateBody", { outcome: m.estimate!.outcome, note: m.estimate!.confidence_interval_note,
              applicability: m.indian_applicability })}</ToneNote>))}
      <div>
        <h4 className="mb-2 text-sm font-semibold">{t("usuallyNeed")}</h4>
        <ul className="grid gap-2 sm:grid-cols-2">{keys.map((k) => {
          const i = data.inputs[k] ?? { status: "missing" }
          const ok = i.status === "available"
          const Icon = ok ? CircleCheck : i.status === "not_usable" ? TriangleAlert : CircleDashed
          const when = i.measured_at ?? i.recorded_for
          return (
            <li key={k} className="flex gap-2 rounded-xl border p-3 text-sm">
              <Icon className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
              <div className="min-w-0"><div className="font-medium">{known(`input.${k}`) ?? k.replaceAll("_", " ")}</div>
                <div>{known(`status.${i.status}`) ?? i.status.replaceAll("_", " ")}{ok && when ? `, ${fmtDate(when)}` : ""}</div>
                {i.status === "not_usable" && i.note && <div className="text-xs">{i.note}</div>}
                <div className="text-xs text-muted-foreground">{known(`why.${k}`)}</div></div>
            </li>)
        })}</ul>
        <p className="mt-2 text-sm text-muted-foreground">{rich("missingNote", {
          trends: <a className="underline" href="/trends">{t("trendsLink")}</a> })}</p>
      </div>
      <Accordion type="single" collapsible>
        <AccordionItem value="methods">
          <AccordionTrigger>{t("compare")}</AccordionTrigger>
          <AccordionContent>
            <ul className="flex flex-col gap-3 text-sm">{others.map((m) => (
              <li key={m.model_id}><div className="font-medium">{m.name}</div>
                <div>{m.state_text}</div>
                <div className="text-muted-foreground">{t("india", { applicability: m.indian_applicability })}</div></li>))}</ul>
          </AccordionContent>
        </AccordionItem>
      </Accordion>
      <p className="text-sm"><strong>{t("arrest")}</strong> {data.cardiac_arrest_note}</p>
    </Panel>
  )
}

export function CardioMethodology() {
  const { t } = useTexts(cardio)
  const q = useQuery({ queryKey: ["cardio-assessment"], queryFn: () => api<CardioAssessment>("GET", "/cardio/assessment") })
  if (q.isLoading) return <Skeleton className="h-64" />
  if (q.isError) return <ErrorState error={q.error} what={t("heading")} />
  return <CardioMethodologyView data={q.data!} />
}
