// Preventive Programs (Phase 12 redesign of the PR 7 page). Browsing uses no health data; personal eligibility comes
// from the server's evaluation of approved criteria. Joining needs an explicit, never-preselected confirmation, and the
// person can pause, resume, leave or delete at any time. No program claims a health improvement.
import * as React from "react"
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query"
import { BookOpenText, CheckCircle2, CircleHelp, MinusCircle, Slash, Star } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import {
  Bullets, CriticalNotices, DemoBanner, MissingList, References, SubLabel, SupportingTable,
  type CriticalNotice, type MissingInfo, type Reference, type SupportingObservation,
} from "@/components/assessment"
import { ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { Locked } from "@/components/health/Locked"
import { StudyParticipation } from "@/components/health/StudyParticipation"
import { TONE_CLASS, type Tone, fmtDate } from "@/components/health/status"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import {
  Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { api, ApiError } from "@/lib/api"
import { MedicalText, useI18n } from "@/lib/i18n"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"
import { useTexts } from "@/i18n/page"
import { programs } from "@/i18n/pages/programs"

interface Activity { activity_id: string; kind: string; kind_label: string; title: string; repeat_interval_days?: number | null
  interval_source?: Reference | null }
interface Eligibility { state: string; note?: string | null; matched_conditions?: string[]; matched_exclusions?: string[]
  supporting_observations?: SupportingObservation[]; risk_evidence?: { rule_id: string; rule_version?: number | null
    risk_state?: string | null; usable: boolean }[]; missing_information?: MissingInfo[]; follow_up_guidance?: string[] }
interface Program { program_id: string; version: number; name: string; description: string; category_label: string
  is_primary?: boolean; eligibility?: Eligibility | null; why_shown?: string; interest?: { matches_stated_interest: boolean
    note?: string | null } | null; interest_topics?: string[]; educational_goals: string[]; activities: Activity[]
  duration?: { weeks: number } | null; clinical_references?: Reference[]; limitations?: string[]
  review_status: { status: string; approved_by?: string | null; approval_date?: string | null }
  enrollment?: { status: string } | null }
export interface Catalogue { status: string; message?: string; note?: string; programs: Program[]; demonstration?: boolean
  demonstration_label?: string | null }
export interface Recs extends Catalogue { evaluated_at?: string; engine_version?: string; critical_notices?: CriticalNotice[]
  critical_notice_text?: string | null; selection?: { primary?: unknown; explanation: string; policy?: { title: string
    policy_id: string; version: number; tie_break_text: string } | null } | null }
export interface Enrollment { id: string; status: string; basis: string; evidence_note?: string | null; left_at?: string | null
  demonstration?: boolean; demonstration_label?: string | null
  program: { name: string; category_label: string; program_id: string } }
export interface ProgressData { summary: { activities_completed: number; activities_total: number; activity_completion_percent: number }
  note: string; goals: string[]; activities: (Activity & { completions: number; next_reminder_date?: string | null })[]
  goal_check_ins: { at: string; goal_status?: string | null; note?: string | null }[]
  lab_history?: { test_name?: string; test_id: string; comparator?: string | null; value: string; unit?: string | null
    sample_date: string }[] | null; lab_history_note?: string | null }

type Word = keyof typeof programs.texts
const STATE: Record<string, { text: Word; tone: Tone; icon: typeof Star }> = {
  eligible: { text: "stateEligible", tone: "info", icon: CheckCircle2 },
  not_eligible: { text: "stateNotEligible", tone: "missing", icon: MinusCircle },
  insufficient_information: { text: "stateInsufficient", tone: "missing", icon: CircleHelp },
  not_applicable: { text: "stateNotApplicable", tone: "missing", icon: Slash },
  configuration_unavailable: { text: "stateGeneral", tone: "info", icon: BookOpenText },
}
const STATUS_TEXT: Record<string, Word> = { active: "statusActive", paused: "statusPaused", left: "statusLeft" }
const GOAL_STATUS: Record<string, Word> = { not_started: "goalNotStarted", in_progress: "goalInProgress",
  achieved: "goalAchieved", not_achieved: "goalNotAchieved" }
const sel = "min-h-11 rounded-md border border-input bg-transparent px-3 text-sm"

function Confirm({ trigger, title, body, action, onConfirm }: { trigger: React.ReactNode; title: string; body: string
  action: string; onConfirm: () => void }) {
  const { t } = useTexts(programs)
  return (
    <Dialog>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>{title}</DialogTitle><DialogDescription>{body}</DialogDescription></DialogHeader>
        <DialogFooter><DialogClose asChild><Button variant="outline" className="min-h-11">{t("cancel")}</Button></DialogClose>
          <DialogClose asChild><Button className="min-h-11" variant="destructive" onClick={onConfirm}>{action}</Button></DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function JoinControl({ p }: { p: Program }) {
  const { t } = useTexts(programs)
  const qc = useQueryClient()
  const [ok, setOk] = React.useState(false)
  const [goal, setGoal] = React.useState("")
  const join = useMutation({
    mutationFn: () => api("POST", "/programs/enrollments", { program_id: p.program_id, confirm: true,
      ...(goal.trim() ? { goals: [goal.trim()] } : {}) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["programs"] }),
  })
  if (p.enrollment) return <p className="mt-3 text-sm text-muted-foreground">{t("joinedAlready", {
    status: (STATUS_TEXT[p.enrollment.status] ? t(STATUS_TEXT[p.enrollment.status]) : p.enrollment.status).toLowerCase() })}</p>
  const id = `join-${p.program_id}`
  return (
    <div className="mt-4 flex flex-col gap-3 rounded-xl border bg-muted/30 p-3">
      <div className="flex items-start gap-3"><Checkbox id={id} className="mt-0.5 size-5" checked={ok}
        onCheckedChange={(v) => setOk(v === true)} />
        <Label htmlFor={id} className="font-normal leading-snug">{t("joinConfirm")}</Label></div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input className="min-h-11" maxLength={200} value={goal} onChange={(e) => setGoal(e.target.value)}
          placeholder={t("goalPlaceholder")} aria-label={t("goalLabel", { name: p.name })} />
        <Button className="min-h-11" disabled={!ok || join.isPending} onClick={() => join.mutate()}>{t("join")}</Button>
      </div>
      {join.isError && <p role="alert" className="text-sm text-status-critical">{(join.error as Error).message}</p>}
    </div>
  )
}

function ProgramCard({ p, canEnroll }: { p: Program; canEnroll: boolean }) {
  const { t } = useTexts(programs)
  const e = p.eligibility
  const known = e ? STATE[e.state] : undefined
  const s = e ? { ...(known ?? { tone: "missing" as Tone, icon: CircleHelp }), text: known ? t(known.text) : e.state } : null
  return (
    <article className={cn("rounded-2xl border bg-card p-4 sm:p-5", p.is_primary && "border-primary/50 ring-1 ring-primary/30")}>
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary">{p.category_label}</Badge>
        {p.is_primary && <Badge className="gap-1"><Star className="size-3" aria-hidden="true" />{t("primary")}</Badge>}
        {s && <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold",
          TONE_CLASS[s.tone])}><s.icon className="size-3.5" aria-hidden="true" />{s.text}</span>}
        {p.interest?.matches_stated_interest && <Badge variant="outline">{t("matchesInterest")}</Badge>}
      </div>
      <h3 className="mt-2 text-lg font-semibold">{p.name}</h3>
      <p className="text-sm text-muted-foreground">{p.description}</p>
      {p.interest?.note && <p className="text-sm text-muted-foreground">{p.interest.note}</p>}
      {e && <>
        {p.why_shown && <p className="mt-2 text-sm">{p.why_shown}</p>}
        {e.note && e.state !== "eligible" && e.note !== p.why_shown && <p className="text-sm text-muted-foreground">{e.note}</p>}
        {!!e.matched_conditions?.length && <><SubLabel>{t("criteriaMet")}</SubLabel><Bullets items={e.matched_conditions} /></>}
        {!!e.matched_exclusions?.length && <><SubLabel>{t("exclusion")}</SubLabel><Bullets items={e.matched_exclusions} /></>}
        <SupportingTable rows={e.supporting_observations} caption={t("resultsRead")} />
        {!!e.risk_evidence?.length && <><SubLabel>{t("riskRules")}</SubLabel><Bullets items={e.risk_evidence.map((r) => {
          const rule = `${r.rule_id}${r.rule_version ? " v" + r.rule_version : ""}`
          const state = r.risk_state ? r.risk_state.replace(/_/g, " ") : t("riskNotAvailable")
          return r.usable ? `${rule}: ${state}` : t("riskNotUsable", { rule, state })
        })} /></>}
        <MissingList items={e.missing_information} />
        {!!e.follow_up_guidance?.length && <><SubLabel>{t("followUp")}</SubLabel>
          <Bullets items={e.follow_up_guidance} /></>}
      </>}
      <SubLabel>{t("educationalGoals")}</SubLabel><Bullets items={p.educational_goals} />
      <details className="mt-2 text-sm"><summary className="min-h-11 cursor-pointer py-2 font-medium text-primary">
        {p.duration ? t("activitiesWeeks", { count: p.activities.length, weeks: p.duration.weeks }) : t("activities", { count: p.activities.length })}</summary>
        <Bullets items={p.activities.map((a) => a.repeat_interval_days ? t(a.interval_source ? "activityEveryFrom" : "activityEvery",
          { kind: a.kind_label, title: a.title, days: a.repeat_interval_days, source: a.interval_source?.title ?? "" }) : `${a.kind_label}: ${a.title}`)} />
      </details>
      <SubLabel>{t("sources")}</SubLabel><References refs={p.clinical_references} />
      <details className="text-sm"><summary className="min-h-11 cursor-pointer py-2 font-medium text-primary">{t("limitations")}</summary>
        <Bullets muted items={p.limitations} /></details>
      <p className="text-sm text-muted-foreground">{p.review_status.status === "synthetic_demonstration"
        ? t("reviewSynthetic") : t("reviewApproved", { name: String(p.review_status.approved_by), date: fmtDate(p.review_status.approval_date) })}</p>
      {canEnroll && <JoinControl p={p} />}
    </article>
  )
}

function EnrollmentCard({ e }: { e: Enrollment }) {
  const { t } = useTexts(programs)
  const qc = useQueryClient()
  const prog = useQuery({ queryKey: ["programs", "progress", e.id], enabled: e.status !== "left",
    queryFn: () => api<ProgressData>("GET", `/programs/enrollments/${e.id}/progress`) })
  const [goalSel, setGoalSel] = React.useState<Record<string, string>>({})
  const act = useMutation({
    mutationFn: (x: { method: string; path: string; body?: unknown }) => api(x.method, x.path, x.body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["programs"] }),
  })
  const base = `/programs/enrollments/${e.id}`
  const del = <Confirm title={t("deleteTitle")} action={t("delete")} onConfirm={() => act.mutate({ method: "DELETE", path: base })}
    body={t("deleteText")}
    trigger={<Button variant="ghost" className="min-h-11 text-status-critical">{t("deleteButton")}</Button>} />
  if (e.status === "left") return <li className="flex flex-wrap items-center justify-between gap-2 text-sm">
    <span>{t("leftOn", { name: e.program.name, date: fmtDate(e.left_at) })}</span>{del}</li>
  const p = prog.data
  return (
    <li><article className="rounded-2xl border bg-card p-4 sm:p-5">
      <DemoBanner label={e.demonstration ? e.demonstration_label : null} />
      <div className="mt-2 flex flex-wrap items-center gap-2"><Badge variant="secondary">{e.program.category_label}</Badge>
        <Badge variant="outline">{STATUS_TEXT[e.status] && t(STATUS_TEXT[e.status])}</Badge><Badge variant="outline">{e.basis === "eligible"
          ? t("joinedCriteria") : t("joinedChoice")}</Badge></div>
      <h3 className="mt-2 text-lg font-semibold">{e.program.name}</h3>
      {e.evidence_note && <p className="text-sm text-muted-foreground">{e.evidence_note}</p>}
      {prog.isLoading ? <Skeleton className="mt-3 h-24" /> : prog.isError ? <ErrorState error={prog.error} what={t("progressError")} /> : p && <>
        <div className="mt-3 flex flex-col gap-1.5">
          <span id={`prog-${e.id}`} className="text-sm">{t("completed", { done: p.summary.activities_completed,
            total: p.summary.activities_total, percent: p.summary.activity_completion_percent })}</span>
          <Progress aria-labelledby={`prog-${e.id}`} value={p.summary.activity_completion_percent} />
          <p className="text-xs text-muted-foreground">{p.note}</p>
        </div>
        {!!p.goals.length && <><SubLabel>{t("yourGoals")}</SubLabel><Bullets items={p.goals} /></>}
        <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[32rem] text-sm">
          <caption className="sr-only">{t("activityCaption")}</caption>
          <thead><tr className="border-b text-left text-xs text-muted-foreground"><th className="py-1.5 pr-3 font-medium">{t("activity")}</th>
            <th className="py-1.5 pr-3 font-medium">{t("done")}</th><th className="py-1.5 pr-3 font-medium">{t("schedule")}</th>
            <th className="py-1.5 font-medium"><span className="sr-only">{t("action")}</span></th></tr></thead>
          <tbody>{p.activities.map((a) => (
            <tr key={a.activity_id} className="border-b last:border-0">
              <td className="py-2 pr-3">{a.kind_label}: {a.title}</td><td className="py-2 pr-3 tabular-nums">{a.completions}</td>
              <td className="py-2 pr-3">{a.next_reminder_date ? t("nextReminder", { date: fmtDate(a.next_reminder_date) }) : ""}</td>
              <td className="py-2">{e.status === "active" && (a.kind === "goal_check_in" ? (
                <div className="flex gap-2"><select aria-label={t("goalStatus")} className={sel} value={goalSel[a.activity_id] ?? "not_started"}
                  onChange={(ev) => setGoalSel((s) => ({ ...s, [a.activity_id]: ev.target.value }))}>
                  {Object.entries(GOAL_STATUS).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select>
                  <Button variant="outline" className="min-h-11" onClick={() => act.mutate({ method: "POST", path: `${base}/activities`,
                    body: { activity_id: a.activity_id, goal_status: goalSel[a.activity_id] ?? "not_started" } })}>{t("checkIn")}</Button></div>
              ) : <Button variant="outline" className="min-h-11" onClick={() => act.mutate({ method: "POST",
                path: `${base}/activities`, body: { activity_id: a.activity_id } })}>{t("markDone")}</Button>)}</td>
            </tr>))}</tbody></table></div>
        {!!p.goal_check_ins.length && <><SubLabel>{t("checkIns")}</SubLabel><Bullets items={p.goal_check_ins.map((c) =>
          `${fmtDate(c.at)}: ${t(GOAL_STATUS[c.goal_status ?? ""] ?? "goalNoted")}${c.note ? " — " + c.note : ""}`)} /></>}
        {!!p.lab_history?.length && <details className="mt-2 text-sm"><summary className="min-h-11 cursor-pointer py-2 font-medium
          text-primary">{t("labResults")}</summary><p className="text-sm text-muted-foreground">{p.lab_history_note}</p>
          <Bullets items={p.lab_history.map((o) => `${o.test_name || o.test_id}: ${o.comparator ?? ""}${o.value} ${o.unit ?? ""} (${fmtDate(o.sample_date)})`)} />
        </details>}
      </>}
      {act.isError && <p role="alert" className="text-sm text-status-critical">{(act.error as Error).message}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {e.status === "active" && <Button variant="outline" className="min-h-11" onClick={() => act.mutate({ method: "PATCH", path: base, body: { action: "pause" } })}>{t("pause")}</Button>}
        {e.status === "paused" && <Button variant="outline" className="min-h-11" onClick={() => act.mutate({ method: "PATCH", path: base, body: { action: "resume" } })}>{t("resume")}</Button>}
        <Confirm title={t("leaveTitle")} action={t("leave")} body={t("leaveText")}
          onConfirm={() => act.mutate({ method: "PATCH", path: base, body: { action: "leave" } })}
          trigger={<Button variant="outline" className="min-h-11">{t("leave")}</Button>} />
        {del}
      </div>
    </article></li>
  )
}

function MyPrograms() {
  const { t } = useTexts(programs)
  const q = useQuery({ queryKey: ["programs", "enrollments"], queryFn: () =>
    api<{ enrollments: Enrollment[]; note: string }>("GET", "/programs/enrollments") })
  if (q.isLoading) return <Skeleton className="h-32" />
  if (q.isError) return <p className="text-sm text-muted-foreground">{q.error instanceof ApiError && q.error.status === 403
    ? t("allowStoring") : (q.error as Error).message}</p>
  const open = q.data!.enrollments.filter((e) => e.status !== "left")
  const left = q.data!.enrollments.filter((e) => e.status === "left")
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">{q.data!.note}</p>
      {!q.data!.enrollments.length && <p className="text-sm">{t("notJoined")}</p>}
      <ul className="flex flex-col gap-3">{open.map((e) => <EnrollmentCard key={e.id} e={e} />)}</ul>
      {left.length > 0 && <details className="text-sm"><summary className="min-h-11 cursor-pointer py-2 font-medium text-primary">
        {t("leftPrograms", { count: left.length })}</summary><ul className="flex flex-col gap-1">{left.map((e) => <EnrollmentCard key={e.id} e={e} />)}</ul></details>}
    </div>
  )
}

function Interests({ list, chosen, onChange }: { list: Program[]; chosen: string[]; onChange: (x: string[]) => void }) {
  const { t } = useTexts(programs)
  const topics = Array.from(new Set(list.flatMap((p) => p.interest_topics ?? []))).sort()
  const [picked, setPicked] = React.useState<string[]>(chosen)
  if (!topics.length) return null
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="text-sm font-semibold">{t("interestsTitle")}</h3>
      <div className="flex flex-wrap gap-x-4 gap-y-2">{topics.map((topic) => (
        <div key={topic} className="flex min-h-11 items-center gap-2"><Checkbox id={`interest-${topic}`} checked={picked.includes(topic)}
          onCheckedChange={(v) => setPicked((s) => v === true ? [...s, topic] : s.filter((x) => x !== topic))} />
          <Label htmlFor={`interest-${topic}`} className="font-normal">{topic.replace(/_/g, " ")}</Label></div>))}</div>
      <div className="flex flex-wrap items-center gap-3"><Button variant="outline" className="min-h-11" onClick={() => onChange(picked)}>
        {t("showInterests")}</Button><span className="text-sm text-muted-foreground">{t("interestsNote")}</span></div>
    </Panel>
  )
}

const CLOSED = { capability_not_released: "programs.lockedRelease", service_suspended: "programs.lockedSuspended",
  pilot_participants_only: "programs.lockedPilot" } as const

/** Switched off: one line with the reason. Programs joined before stay reachable, so that they can be left. */
function ProgramsLocked({ reason }: { reason: keyof typeof CLOSED | null }) {
  const { t: word } = useI18n()
  const { t } = useTexts(programs)
  const joined = useQuery({ queryKey: ["programs", "enrollments"], retry: false, queryFn: () =>
    api<{ enrollments: Enrollment[]; note: string }>("GET", "/programs/enrollments") })
  return (
    <div className="flex flex-col gap-6">
      <Locked name={word("programs.name")} reason={<MedicalText k={reason ? CLOSED[reason] : "programs.locked"} />} as="h2" />
      {!!joined.data?.enrollments.length && <Section title={t("mine")} id="mine"><MyPrograms /></Section>}
    </div>
  )
}

function ProgramsView() {
  const { t } = useTexts(programs)
  const [interests, setInterests] = React.useState<string[]>([])
  const [cat, recs] = useQueries({ queries: [
    { queryKey: ["programs", "catalogue"], queryFn: () => api<Catalogue>("GET", "/programs") },
    { queryKey: ["programs", "recs", interests], queryFn: () => api<Recs>("GET", "/programs/recommendations" +
      (interests.length ? "?interests=" + encodeURIComponent(interests.join(",")) : "")), retry: false },
  ] })
  if (cat.isLoading || recs.isLoading) return <Skeleton className="h-72" />
  if (cat.isError && recs.isError) {
    const code = cat.error instanceof ApiError ? cat.error.code : undefined
    return code && code in CLOSED ? <ProgramsLocked reason={code as keyof typeof CLOSED} /> : <ErrorState error={cat.error} what={t("errorName")} />
  }
  const data = recs.data?.status === "evaluated" ? recs.data : null
  const shown = data ?? cat.data
  const demo = shown?.demonstration ? shown.demonstration_label : null
  const recNote = recs.error instanceof ApiError && recs.error.status === 403
    ? t("allowForEligibility")
    : recs.isError ? (recs.error as Error).message : null
  const list = (shown?.programs ?? []).slice().sort((a, b) => Number(!!b.is_primary) - Number(!!a.is_primary))
  return (
    <div className="flex flex-col gap-6">
      <DemoBanner label={demo} />
      <CriticalNotices notices={recs.data?.critical_notices} text={recs.data?.critical_notice_text} />
      {recNote && <p className="rounded-xl bg-status-info-soft p-3 text-sm">{recNote}</p>}
      {!list.length ? <ProgramsLocked reason={null} /> : <>
        <p className="text-sm text-muted-foreground">{shown!.note}</p>
        {data ? <>
          <Interests list={list} chosen={interests} onChange={setInterests} />
          {data.selection && <Panel><h3 className="text-sm font-semibold">{data.selection.primary ? t("primary") : t("suggestions")}</h3>
            <p className="mt-1 text-sm">{data.selection.explanation}</p>
            {data.selection.policy && <p className="mt-1 text-xs text-muted-foreground">{t("policy", { title: data.selection.policy.title,
              id: data.selection.policy.policy_id, version: data.selection.policy.version })} {data.selection.policy.tie_break_text}</p>}
          </Panel>}
          <p className="text-xs text-muted-foreground">{t("evaluated", { date: fmtDate(data.evaluated_at), engine: data.engine_version ?? "" })}</p>
        </> : <p className="text-sm text-muted-foreground">{t("generalOnly")}</p>}
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">{list.map((p) =>
          <ProgramCard key={`${p.program_id}-${p.version}`} p={p} canEnroll />)}</div>
        <Section title={t("mine")} id="mine"><MyPrograms /></Section>
      </>}
      <DemoBanner label={demo} />
    </div>
  )
}

export function ProgramsPage({ user }: { user: User }) {
  const { t } = useTexts(programs)
  return (
    <AppShell current="programs" title={t("title")} user={user}>
      <Page>
        <PageHeader eyebrow={t("eyebrow")} title={t("heading")} description={t("page")} />
        <StudyParticipation />
        <ProgramsView />
      </Page>
    </AppShell>
  )
}

