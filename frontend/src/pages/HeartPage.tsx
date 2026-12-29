// Heart Health (Phase 22, UX-07): first what was recorded (with dates), at most two charts and the warning signs with
// 112; blood fats, blood sugar and the published methods open on request. No estimate, score, category or gauge is
// computed here; the methodology panel shows a number only when the server returns one from an approved method (none is
// approved). "Not recorded", "not shown" and "could not be loaded" are different words: missing never looks like a value.
import { useQueries, useQuery, type UseQueryResult } from "@tanstack/react-query"
import { CircleCheck, CircleDashed, CircleSlash, FlaskConical, HeartPulse } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, ErrorState, Page, PageHeader, Panel, Section, useConsents } from "@/components/page"
import { AskVitaActions } from "@/components/health/AskVitaActions"
import { BloodPressureChart } from "@/components/health/BloodPressureChart"
import { CardioMethodology } from "@/components/health/CardioMethodology"
import { Disclosure } from "@/components/health/Disclosure"
import { HistoricalTrendChart } from "@/components/health/HistoricalTrendChart"
import { ToneNote, fmtDate, fmtValue } from "@/components/health/status"
import { vitalAsTrend } from "@/lib/trends"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { Trend, VitalTrend } from "@/lib/health"
import { MedicalText, useI18n, type Key } from "@/lib/i18n"
import type { User } from "@/lib/types"
import { useTexts } from "@/i18n/page"
import { heart } from "@/i18n/pages/heart"
import { inEnglish } from "@/i18n/pages/english"

const FATS = [["cholesterol_total", "cholesterolTotal"], ["ldl_cholesterol", "ldl"], ["hdl_cholesterol", "hdl"],
  ["triglycerides", "triglycerides"]] as const
const SUGAR = [["glucose_fasting", "glucoseFasting"], ["hba1c", "hba1c"]] as const
const LABS = [...FATS, ...SUGAR]
const VITALS = [["blood_pressure", "heart.bp"], ["heart_rate", "heart.hr"]] as const

const vitalQuery = (kind: string, enabled = true) => ({ queryKey: ["vital-trend", kind, "365", ""], enabled,
  queryFn: ({ signal }: { signal: AbortSignal }) => api<VitalTrend>("GET", `/health/trends?kind=${kind}&days=365`, undefined, signal) })
const labQuery = (id: string, enabled = true) => ({ queryKey: ["lab-trend", id], enabled,
  queryFn: ({ signal }: { signal: AbortSignal }) => api<Trend>("GET", `/labs/trends/${id}`, undefined, signal) })

/** The newest recorded value of one test, as the report wrote it, with its date. Several values of one day are all named. */
export function latestResult(points: Trend["points"]): { values: string[]; date: string | null } | null {
  if (!points.length) return null
  const date = points.reduce<string | null>((d, p) => (p.sample_date && (!d || p.sample_date > d) ? p.sample_date : d), null)
  const values = points.filter((p) => (p.sample_date ?? null) === date).map((p) => fmtValue(p.value_as_reported, p.comparator, p.unit_as_reported))
  return { values: [...new Set(values)], date }
}

function Recorded() {
  const { t } = useI18n()
  const { t: word } = useTexts(heart)
  const consents = useConsents()
  const has = (k: string) => !!consents.data?.status[k]?.granted
  const mayVitals = has("health_data_storage") && has("health_tracking"), mayLabs = has("health_data_storage") && has("lab_report_processing")
  const vitals = useQueries({ queries: VITALS.map(([kind]) => vitalQuery(kind, mayVitals)) })
  const labs = useQueries({ queries: LABS.map(([id]) => labQuery(id, mayLabs)) })
  if (consents.isLoading) return <Skeleton className="h-64" />
  const missing = (k: Parameters<typeof MedicalText>[0]["k"]) => <span className="text-muted-foreground"><MedicalText k={k} /></span>
  // Consent and loading states come first, so that "no value" is only said when the list was really read.
  const state = <T,>(may: boolean, q: UseQueryResult<T>, show: (d: T) => React.ReactNode) =>
    consents.isError || (may && q.isError) ? missing("heart.none.error") : !may ? missing("heart.none.consent")
      : !q.data ? <span className="text-muted-foreground">{t("state.loading")}</span> : show(q.data)
  const row = (name: string, value: React.ReactNode) => (
    <div key={name} className="flex flex-wrap items-baseline justify-between gap-x-3 py-1.5">
      <dt className="text-sm">{name}</dt><dd className="min-w-0 text-sm break-words">{value}</dd></div>
  )
  return (
    <Panel>
      <dl className="grid divide-y md:grid-cols-2 md:gap-x-8">
        {VITALS.map(([kind, name], i) => row(t(name), state(mayVitals, vitals[i], (d) => {
          const series = kind === "blood_pressure" ? [d.series.systolic, d.series.diastolic] : [d.series.value]
          const latest = series.map((s) => s?.summary?.latest)
          return latest.every(Boolean) ? <><span className="font-semibold">{latest.map((l) => l!.value).join("/")} {series[0]!.unit}</span>
            {", "}{fmtDate(latest[0]!.at)}</> : missing("heart.none.reading")
        })))}
        {LABS.map(([, name], i) => row(word(name), state(mayLabs, labs[i], (d) => {
          const r = latestResult(d.points)
          if (!r) return missing("heart.none.result")
          return <>{r.values.length > 1 ? <MedicalText k="heart.none.several" vars={{ values: r.values.join("; ") }} />
            : <span className="font-semibold">{r.values[0]}</span>}{", "}{r.date ? fmtDate(r.date) : <MedicalText k="heart.none.date" />}</>
        })))}
      </dl>
    </Panel>
  )
}

function Vital({ kind, name }: { kind: string; name: Key }) {
  const { t } = useI18n()
  const title = t(name)
  const q = useQuery(vitalQuery(kind))
  return (
    <Panel className="flex flex-col gap-2">
      <h3 className="font-semibold">{t("heart.chart", { name: title })}</h3>
      {q.isLoading ? <Skeleton className="h-44" /> : q.isError ? <ErrorState error={q.error} what={title} />
        : !q.data!.points.length ? <p className="text-sm text-muted-foreground"><MedicalText k="heart.none.reading" />.{" "}
          <a className="text-primary underline" href="/health-profile">{t("heart.addReading")}</a></p>
        : kind === "blood_pressure" ? <BloodPressureChart trend={q.data!} height={180} />
        : <HistoricalTrendChart trend={vitalAsTrend(q.data!)} height={180} />}
    </Panel>
  )
}

function Lab({ id, name: key }: { id: string; name: Word }) {
  const { t } = useTexts(heart)
  const name = t(key)
  const q = useQuery(labQuery(id))
  return (
    <Panel className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">{name}</h3><AskVitaActions name={inEnglish(heart)(key)} compact /></div>
      {q.isLoading ? <Skeleton className="h-48" /> : q.isError ? <ErrorState error={q.error} what={name} />
        : !q.data!.points.length ? <p className="text-sm text-muted-foreground"><MedicalText k="heart.none.result" />.</p>
        : <HistoricalTrendChart trend={q.data!} height={190} />}
    </Panel>
  )
}

type Word = keyof typeof heart.texts

function Labs({ tests }: { tests: readonly (readonly [string, Word])[] }) {
  const { t } = useTexts(heart)
  return (
    <div className="flex flex-col gap-3 pt-2">
      <p className="text-muted-foreground"><MedicalText k="heart.labs.note" /></p>
      <ConsentGate need={["health_data_storage", "lab_report_processing"]} what={t("yourResults")}>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{tests.map(([id, name]) => <Lab key={id} id={id} name={name} />)}</div>
      </ConsentGate>
    </div>
  )
}

export interface Le8 { name: string; notice: string; recorded: number; metric_count: number; indian_applicability: string; blocked_by: string[]
  metrics: { metric: string; label: string; status: string; inputs: { key: string; label: string; status: string; date: string | null
    reasons: string[]; explanation?: string }[] }[] }
const LE8: Record<string, { text: Word; icon: typeof CircleCheck }> = {
  recorded: { text: "recorded", icon: CircleCheck }, partly_recorded: { text: "partlyRecorded", icon: CircleDashed },
  missing: { text: "missing", icon: CircleDashed }, not_collected: { text: "notCollected", icon: CircleSlash } }
const INPUT: Record<string, Word> = { available: "inputAvailable", missing: "inputMissing", not_usable: "inputNotUsable",
  no_consent: "inputNoConsent", not_collected: "inputNotCollected" }

export function Le8Readiness({ d }: { d: Le8 }) {
  const { t } = useTexts(heart)
  return (
    <Panel className="flex flex-col gap-4">
      <h3 className="font-semibold">{t("le8Title")}</h3>
      <p className="text-sm text-muted-foreground">{t("le8About")}</p>
      <ToneNote tone="missing" title={t("noScoreTitle")}>{d.notice}</ToneNote>
      <ul className="grid gap-3 sm:grid-cols-2">{d.metrics.map((m) => {
        const s = LE8[m.status] ?? LE8.missing
        return (
          <li key={m.metric} className="rounded-xl border p-3 text-sm">
            <div className="flex items-start justify-between gap-2"><span className="font-medium">{m.label}</span>
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground"><s.icon className="size-4" aria-hidden="true" />{t(s.text)}</span></div>
            <ul className="mt-1 text-sm text-muted-foreground">{m.inputs.map((i) => <li key={i.key}>{i.label}: {i.explanation ?? (INPUT[i.status] ? t(INPUT[i.status]) : i.status)}
              {i.date && i.status === "available" ? `, ${fmtDate(i.date)}` : ""}</li>)}</ul>
          </li>)
      })}</ul>
      <div className="text-sm"><h3 className="font-semibold">{t("whyNoScore")}</h3><ul className="mt-1 list-disc pl-5">
        {d.blocked_by.map((b) => <li key={b}>{b}</li>)}</ul>
        <p className="mt-2 text-muted-foreground">{t("forIndia", { text: d.indian_applicability })}</p></div>
    </Panel>
  )
}

function Le8Section() {
  const { t } = useTexts(heart)
  const q = useQuery({ queryKey: ["le8-readiness"], queryFn: () => api<Le8>("GET", "/experience/le8-readiness") })
  return q.isLoading ? <Skeleton className="h-64" /> : q.isError ? <ErrorState error={q.error} what={t("inputsError")} /> : <Le8Readiness d={q.data!} />
}

function Fold({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="rounded-2xl border bg-card px-4 py-1"><Disclosure label={label} className="pb-1">{children}</Disclosure></div>
}

export function HeartPage({ user }: { user: User }) {
  const { t } = useI18n()
  const { t: word } = useTexts(heart)
  const link = "inline-flex min-h-11 items-center gap-1.5 text-primary underline"
  return (
    <AppShell current="heart" title={t("heart.title")} user={user}>
      <Page wide>
        <PageHeader title={t("heart.title")} description={t("heart.page")}
          actions={<a href="/body?part=heart" className="inline-flex min-h-11 items-center rounded-md border px-4 text-sm font-medium">{t("heart.learn")}</a>} />
        <ToneNote tone="critical" title={t("heart.warning.title")}><MedicalText k="heart.warning.call" />{" "}
          <a className="font-bold underline" href="tel:112">112</a> <MedicalText k="heart.warning.after" /></ToneNote>
        <Section title={t("heart.recorded")} id="recorded" description={<MedicalText k="heart.recorded.note" />}><Recorded /></Section>
        <Section title={t("heart.charts")} id="readings">
          <ConsentGate need={["health_data_storage", "health_tracking"]} what={word("yourReadings")}>
            <div className="grid gap-4 xl:grid-cols-2">{VITALS.map(([kind, name]) => <Vital key={kind} kind={kind} name={name} />)}</div>
          </ConsentGate>
        </Section>
        <Section title={t("heart.more")} id="more">
          <p className="text-sm" data-testid="no-score"><MedicalText k="heart.noScore" /></p>
          <Fold label={t("heart.fats")}><Labs tests={FATS} /></Fold>
          <Fold label={t("heart.sugar")}><Labs tests={SUGAR} /></Fold>
          <Fold label={t("heart.methods")}><div className="flex flex-col gap-4 pt-2"><CardioMethodology /><Le8Section /></div></Fold>
        </Section>
        <p className="flex flex-wrap items-center gap-3 text-sm"><a className={link} href="/health-profile">
          <HeartPulse className="size-4" aria-hidden="true" />{t("heart.add")}</a>
          <a className={link} href="/labs"><FlaskConical className="size-4" aria-hidden="true" />{t("heart.upload")}</a></p>
      </Page>
    </AppShell>
  )
}
