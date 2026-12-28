// Risk Insights (Phase 12 redesign of the PR 6 page). Shows each approved rule's server-side evaluation. There is no
// green state: a rule that did not match is "conditions not met", explicitly not an all-clear (Phase 12, §20).
import { useQuery } from "@tanstack/react-query"
import { CircleHelp, Flag, MinusCircle, Slash } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import {
  Bullets, CriticalNotices, DemoBanner, MissingList, References, ReviewLine, SubLabel, SupportingTable, Unavailable,
  type CriticalNotice, type MissingInfo, type Reference, type SupportingObservation,
} from "@/components/assessment"
import { InputReadiness } from "@/components/health/InputReadiness"
import { ToolLock, useToolLock } from "@/components/health/ToolLock"
import { ConsentGate, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { AskVitaActions } from "@/components/health/AskVitaActions"
import { TONE_CLASS, type Tone, fmtDate } from "@/components/health/status"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"

interface Rule { rule_id: string; version: number; state: string; title?: string; flag_label?: string | null
  note?: string | null; supporting_observations?: SupportingObservation[]; matched_conditions?: string[]
  missing_information?: MissingInfo[]; follow_up_guidance?: string[]; clinical_references?: Reference[]
  limitations?: string[]; mode?: string; approver_name?: string | null; approval_date?: string | null }
interface Category { category: string; label: string; message: string | null; rules: Rule[]; catalogue_gaps?: string[] }
export interface Risks { status: string; message?: string; note?: string; demonstration?: boolean; demonstration_label?: string | null
  critical_notices?: CriticalNotice[]; critical_notice_text?: string | null; evaluated_at?: string; engine_version?: string
  categories: Category[] }

const STATE: Record<string, { text: string; tone: Tone; icon: typeof Flag }> = {
  rule_matched: { text: "Flagged for follow-up", tone: "outside", icon: Flag },
  rule_not_matched: { text: "Conditions not met (not an all-clear)", tone: "missing", icon: MinusCircle },
  insufficient_data: { text: "Not enough information", tone: "missing", icon: CircleHelp },
  not_applicable: { text: "Does not apply to your profile", tone: "missing", icon: Slash },
  clinical_configuration_unavailable: { text: "No approved rule", tone: "missing", icon: Slash },
}

function RuleCard({ r }: { r: Rule }) {
  const s = STATE[r.state] ?? { text: r.state, tone: "missing" as Tone, icon: CircleHelp }
  return (
    <article className="rounded-xl border bg-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold", TONE_CLASS[s.tone])}>
          <s.icon className="size-3.5" aria-hidden="true" />{s.text}</span>
        <span className="text-xs text-muted-foreground">{r.rule_id} v{r.version}</span>
      </div>
      <h4 className="mt-2 font-semibold">{r.flag_label || r.title}</h4>
      {r.note && <p className="mt-1 text-sm text-muted-foreground">{r.note}</p>}
      <SupportingTable rows={r.supporting_observations} caption="Confirmed results read by this rule" />
      {!!r.matched_conditions?.length && <><SubLabel>Conditions met</SubLabel><Bullets items={r.matched_conditions} /></>}
      <MissingList items={r.missing_information} />
      {!!r.follow_up_guidance?.length && <><SubLabel>Follow-up guidance (from the approved rule)</SubLabel>
        <Bullets items={r.follow_up_guidance} /></>}
      <SubLabel>Sources</SubLabel><References refs={r.clinical_references} />
      <ReviewLine demo={r.mode === "demonstration"} by={r.approver_name} date={r.approval_date} />
      {!!r.limitations?.length && <details className="mt-2 text-sm"><summary className="min-h-11 cursor-pointer py-2
        font-medium text-primary">Limitations</summary><Bullets muted items={r.limitations} /></details>}
    </article>
  )
}

/** `locked`: the page already says that the tool is switched off; only what must still be seen is shown here. */
function RiskView({ locked }: { locked: boolean }) {
  const q = useQuery({ queryKey: ["risks"], queryFn: () => api<Risks>("GET", "/risks") })
  if (q.isLoading) return <Skeleton className="h-72" />
  if (q.isError) return locked ? null : <ErrorState error={q.error} what="Risk insights" />
  const d = q.data!
  const demo = d.demonstration ? d.demonstration_label : null
  const withRules = d.categories.filter((c) => c.rules.length)
  const without = d.categories.filter((c) => !c.rules.length)
  return (
    <div className="flex flex-col gap-6">
      <DemoBanner label={demo} />
      <CriticalNotices notices={d.critical_notices} text={d.critical_notice_text} />
      {d.status === "clinical_configuration_unavailable" ? (
        !locked && <Unavailable title="Risk insights unavailable" message={d.message} note={d.note} />
      ) : <>
        <p className="text-sm text-muted-foreground">{d.note} Evaluated {fmtDate(d.evaluated_at)} · engine {d.engine_version}.</p>
        {withRules.map((c) => (
          <Section key={c.category} id={`cat-${c.category}`} title={c.label}>
            <div className="flex flex-col gap-3">{c.rules.map((r) => <RuleCard key={`${r.rule_id}-${r.version}`} r={r} />)}</div>
            {!!c.catalogue_gaps?.length && <p className="text-xs text-muted-foreground">Not in the test catalogue, so never
              read: {c.catalogue_gaps.join(", ")}.</p>}
          </Section>))}
      </>}
      {without.length > 0 && d.status !== "clinical_configuration_unavailable" && (
        <Panel><h3 className="font-semibold">Not evaluated</h3><p className="mt-1 text-sm text-muted-foreground">No approved
          rule exists for: {without.map((c) => c.label).join(", ")}. These were not evaluated, which says nothing about
          your health.</p></Panel>)}
      {d.status === "clinical_configuration_unavailable" && (
        <Panel><h3 className="font-semibold">Categories without an approved rule</h3>
          <ul className="mt-2 flex flex-wrap gap-2">{d.categories.map((c) => <li key={c.category}
            className="rounded-full border bg-muted px-3 py-1 text-sm">{c.label}</li>)}</ul></Panel>)}
      <Panel className="flex flex-col gap-2"><h3 className="font-semibold">Questions about your results?</h3>
        <div><AskVitaActions name="my laboratory results" compact /></div></Panel>
      <DemoBanner label={demo} />
    </div>
  )
}

export function RisksPage({ user }: { user: User }) {
  const lock = useToolLock("risks")
  return (
    <AppShell current="risks" title="Risk Insights" user={user}>
      <Page>
        <PageHeader eyebrow="Prevention" title="Risk insights" description="Patterns in your confirmed laboratory results
          that a clinician-approved rule marks for follow-up. They are not diagnoses, and a rule that did not match does not
          mean you have no health risk." />
        {lock ? <><ToolLock name="Risk Insights" reason={lock} /><RiskView locked /><InputReadiness op="health_risk" tool="Risk Insights" /></>
          : lock === null && <ConsentGate need={["health_data_storage", "lab_report_processing"]} what="risk insights">
            <RiskView locked={false} /><InputReadiness op="health_risk" tool="Risk Insights" /></ConsentGate>}
      </Page>
    </AppShell>
  )
}
