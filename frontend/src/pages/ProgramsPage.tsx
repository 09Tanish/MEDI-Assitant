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

const STATE: Record<string, { text: string; tone: Tone; icon: typeof Star }> = {
  eligible: { text: "Matches approved criteria", tone: "info", icon: CheckCircle2 },
  not_eligible: { text: "Criteria not met", tone: "missing", icon: MinusCircle },
  insufficient_information: { text: "Not enough information", tone: "missing", icon: CircleHelp },
  not_applicable: { text: "Does not apply to your profile", tone: "missing", icon: Slash },
  configuration_unavailable: { text: "General education (no personal assessment)", tone: "info", icon: BookOpenText },
}
const STATUS_TEXT: Record<string, string> = { active: "Taking part", paused: "Paused", left: "Left" }
const GOAL_STATUS: Record<string, string> = { not_started: "Not started", in_progress: "In progress",
  achieved: "Achieved (your report)", not_achieved: "Not achieved (your report)" }
const sel = "min-h-11 rounded-md border border-input bg-transparent px-3 text-sm"

function Confirm({ trigger, title, body, action, onConfirm }: { trigger: React.ReactNode; title: string; body: string
  action: string; onConfirm: () => void }) {
  return (
    <Dialog>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent>
        <DialogHeader><DialogTitle>{title}</DialogTitle><DialogDescription>{body}</DialogDescription></DialogHeader>
        <DialogFooter><DialogClose asChild><Button variant="outline" className="min-h-11">Cancel</Button></DialogClose>
          <DialogClose asChild><Button className="min-h-11" variant="destructive" onClick={onConfirm}>{action}</Button></DialogClose>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function JoinControl({ p }: { p: Program }) {
  const qc = useQueryClient()
  const [ok, setOk] = React.useState(false)
  const [goal, setGoal] = React.useState("")
  const join = useMutation({
    mutationFn: () => api("POST", "/programs/enrollments", { program_id: p.program_id, confirm: true,
      ...(goal.trim() ? { goals: [goal.trim()] } : {}) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["programs"] }),
  })
  if (p.enrollment) return <p className="mt-3 text-sm text-muted-foreground">You joined this program (status:
    {" "}{(STATUS_TEXT[p.enrollment.status] ?? p.enrollment.status).toLowerCase()}). Manage it under My programs.</p>
  const id = `join-${p.program_id}`
  return (
    <div className="mt-4 flex flex-col gap-3 rounded-xl border bg-muted/30 p-3">
      <div className="flex items-start gap-3"><Checkbox id={id} className="mt-0.5 size-5" checked={ok}
        onCheckedChange={(v) => setOk(v === true)} />
        <Label htmlFor={id} className="font-normal leading-snug">I want to join this educational program. I understand it
          is not treatment.</Label></div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input className="min-h-11" maxLength={200} value={goal} onChange={(e) => setGoal(e.target.value)}
          placeholder="Optional: a goal of your own" aria-label={`Your goal for ${p.name}`} />
        <Button className="min-h-11" disabled={!ok || join.isPending} onClick={() => join.mutate()}>Join program</Button>
      </div>
      {join.isError && <p role="alert" className="text-sm text-status-critical">{(join.error as Error).message}</p>}
    </div>
  )
}

function ProgramCard({ p, canEnroll }: { p: Program; canEnroll: boolean }) {
  const e = p.eligibility
  const s = e ? STATE[e.state] ?? { text: e.state, tone: "missing" as Tone, icon: CircleHelp } : null
  return (
    <article className={cn("rounded-2xl border bg-card p-4 sm:p-5", p.is_primary && "border-primary/50 ring-1 ring-primary/30")}>
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary">{p.category_label}</Badge>
        {p.is_primary && <Badge className="gap-1"><Star className="size-3" aria-hidden="true" />Primary suggestion</Badge>}
        {s && <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold",
          TONE_CLASS[s.tone])}><s.icon className="size-3.5" aria-hidden="true" />{s.text}</span>}
        {p.interest?.matches_stated_interest && <Badge variant="outline">Matches your interest</Badge>}
      </div>
      <h3 className="mt-2 text-lg font-semibold">{p.name}</h3>
      <p className="text-sm text-muted-foreground">{p.description}</p>
      {p.interest?.note && <p className="text-sm text-muted-foreground">{p.interest.note}</p>}
      {e && <>
        {p.why_shown && <p className="mt-2 text-sm">{p.why_shown}</p>}
        {e.note && e.state !== "eligible" && e.note !== p.why_shown && <p className="text-sm text-muted-foreground">{e.note}</p>}
        {!!e.matched_conditions?.length && <><SubLabel>Approved criteria met</SubLabel><Bullets items={e.matched_conditions} /></>}
        {!!e.matched_exclusions?.length && <><SubLabel>Exclusion that applies</SubLabel><Bullets items={e.matched_exclusions} /></>}
        <SupportingTable rows={e.supporting_observations} caption="Confirmed results read" />
        {!!e.risk_evidence?.length && <><SubLabel>Risk rules read</SubLabel><Bullets items={e.risk_evidence.map((r) =>
          `${r.rule_id}${r.rule_version ? " v" + r.rule_version : ""}: ${r.risk_state ? r.risk_state.replace(/_/g, " ")
            : "not available"}${r.usable ? "" : " (not usable)"}`)} /></>}
        <MissingList items={e.missing_information} />
        {!!e.follow_up_guidance?.length && <><SubLabel>Follow-up guidance (from the approved program)</SubLabel>
          <Bullets items={e.follow_up_guidance} /></>}
      </>}
      <SubLabel>Educational goals</SubLabel><Bullets items={p.educational_goals} />
      <details className="mt-2 text-sm"><summary className="min-h-11 cursor-pointer py-2 font-medium text-primary">
        Activities ({p.activities.length}){p.duration ? ` · ${p.duration.weeks} weeks, as specified by the source` : ""}</summary>
        <Bullets items={p.activities.map((a) => `${a.kind_label}: ${a.title}${a.repeat_interval_days ? ` (every ${
          a.repeat_interval_days} days${a.interval_source ? ", interval from " + a.interval_source.title : ""})` : ""}`)} />
      </details>
      <SubLabel>Sources</SubLabel><References refs={p.clinical_references} />
      <details className="text-sm"><summary className="min-h-11 cursor-pointer py-2 font-medium text-primary">Limitations</summary>
        <Bullets muted items={p.limitations} /></details>
      <p className="text-sm text-muted-foreground">Review status: {p.review_status.status === "synthetic_demonstration"
        ? "synthetic demonstration, not clinically reviewed." : `approved by ${p.review_status.approved_by} on ${
          fmtDate(p.review_status.approval_date)}.`}</p>
      {canEnroll && <JoinControl p={p} />}
    </article>
  )
}

function EnrollmentCard({ e }: { e: Enrollment }) {
  const qc = useQueryClient()
  const prog = useQuery({ queryKey: ["programs", "progress", e.id], enabled: e.status !== "left",
    queryFn: () => api<ProgressData>("GET", `/programs/enrollments/${e.id}/progress`) })
  const [goalSel, setGoalSel] = React.useState<Record<string, string>>({})
  const act = useMutation({
    mutationFn: (x: { method: string; path: string; body?: unknown }) => api(x.method, x.path, x.body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["programs"] }),
  })
  const base = `/programs/enrollments/${e.id}`
  const del = <Confirm title="Delete participation data?" action="Delete" onConfirm={() => act.mutate({ method: "DELETE", path: base })}
    body="This deletes this participation and all its activity records. It cannot be undone."
    trigger={<Button variant="ghost" className="min-h-11 text-status-critical">Delete participation data</Button>} />
  if (e.status === "left") return <li className="flex flex-wrap items-center justify-between gap-2 text-sm">
    <span>{e.program.name} — left {fmtDate(e.left_at)}</span>{del}</li>
  const p = prog.data
  return (
    <li><article className="rounded-2xl border bg-card p-4 sm:p-5">
      <DemoBanner label={e.demonstration ? e.demonstration_label : null} />
      <div className="mt-2 flex flex-wrap items-center gap-2"><Badge variant="secondary">{e.program.category_label}</Badge>
        <Badge variant="outline">{STATUS_TEXT[e.status]}</Badge><Badge variant="outline">{e.basis === "eligible"
          ? "Joined: matched approved criteria" : "Joined by your choice"}</Badge></div>
      <h3 className="mt-2 text-lg font-semibold">{e.program.name}</h3>
      {e.evidence_note && <p className="text-sm text-muted-foreground">{e.evidence_note}</p>}
      {prog.isLoading ? <Skeleton className="mt-3 h-24" /> : prog.isError ? <ErrorState error={prog.error} what="Progress" /> : p && <>
        <div className="mt-3 flex flex-col gap-1.5">
          <span id={`prog-${e.id}`} className="text-sm">Activities completed: {p.summary.activities_completed} of
            {" "}{p.summary.activities_total} ({p.summary.activity_completion_percent}%)</span>
          <Progress aria-labelledby={`prog-${e.id}`} value={p.summary.activity_completion_percent} />
          <p className="text-xs text-muted-foreground">{p.note}</p>
        </div>
        {!!p.goals.length && <><SubLabel>Your goals</SubLabel><Bullets items={p.goals} /></>}
        <div className="mt-3 overflow-x-auto"><table className="w-full min-w-[32rem] text-sm">
          <caption className="sr-only">Program activities</caption>
          <thead><tr className="border-b text-left text-xs text-muted-foreground"><th className="py-1.5 pr-3 font-medium">Activity</th>
            <th className="py-1.5 pr-3 font-medium">Done</th><th className="py-1.5 pr-3 font-medium">Schedule</th>
            <th className="py-1.5 font-medium"><span className="sr-only">Action</span></th></tr></thead>
          <tbody>{p.activities.map((a) => (
            <tr key={a.activity_id} className="border-b last:border-0">
              <td className="py-2 pr-3">{a.kind_label}: {a.title}</td><td className="py-2 pr-3 tabular-nums">{a.completions}</td>
              <td className="py-2 pr-3">{a.next_reminder_date ? `next reminder ${fmtDate(a.next_reminder_date)}` : ""}</td>
              <td className="py-2">{e.status === "active" && (a.kind === "goal_check_in" ? (
                <div className="flex gap-2"><select aria-label="Goal status" className={sel} value={goalSel[a.activity_id] ?? "not_started"}
                  onChange={(ev) => setGoalSel((s) => ({ ...s, [a.activity_id]: ev.target.value }))}>
                  {Object.entries(GOAL_STATUS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
                  <Button variant="outline" className="min-h-11" onClick={() => act.mutate({ method: "POST", path: `${base}/activities`,
                    body: { activity_id: a.activity_id, goal_status: goalSel[a.activity_id] ?? "not_started" } })}>Check in</Button></div>
              ) : <Button variant="outline" className="min-h-11" onClick={() => act.mutate({ method: "POST",
                path: `${base}/activities`, body: { activity_id: a.activity_id } })}>Mark done</Button>)}</td>
            </tr>))}</tbody></table></div>
        {!!p.goal_check_ins.length && <><SubLabel>Your check-ins (self-reported)</SubLabel><Bullets items={p.goal_check_ins.map((c) =>
          `${fmtDate(c.at)}: ${GOAL_STATUS[c.goal_status ?? ""] ?? "noted"}${c.note ? " — " + c.note : ""}`)} /></>}
        {!!p.lab_history?.length && <details className="mt-2 text-sm"><summary className="min-h-11 cursor-pointer py-2 font-medium
          text-primary">Related lab results</summary><p className="text-sm text-muted-foreground">{p.lab_history_note}</p>
          <Bullets items={p.lab_history.map((o) => `${o.test_name || o.test_id}: ${o.comparator ?? ""}${o.value} ${o.unit ?? ""} (${fmtDate(o.sample_date)})`)} />
        </details>}
      </>}
      {act.isError && <p role="alert" className="text-sm text-status-critical">{(act.error as Error).message}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {e.status === "active" && <Button variant="outline" className="min-h-11" onClick={() => act.mutate({ method: "PATCH", path: base, body: { action: "pause" } })}>Pause</Button>}
        {e.status === "paused" && <Button variant="outline" className="min-h-11" onClick={() => act.mutate({ method: "PATCH", path: base, body: { action: "resume" } })}>Resume</Button>}
        <Confirm title="Leave this program?" action="Leave program" body="Your progress stays until you delete it."
          onConfirm={() => act.mutate({ method: "PATCH", path: base, body: { action: "leave" } })}
          trigger={<Button variant="outline" className="min-h-11">Leave program</Button>} />
        {del}
      </div>
    </article></li>
  )
}

function MyPrograms() {
  const q = useQuery({ queryKey: ["programs", "enrollments"], queryFn: () =>
    api<{ enrollments: Enrollment[]; note: string }>("GET", "/programs/enrollments") })
  if (q.isLoading) return <Skeleton className="h-32" />
  if (q.isError) return <p className="text-sm text-muted-foreground">{q.error instanceof ApiError && q.error.status === 403
    ? "Allow storing health information to take part in programs." : (q.error as Error).message}</p>
  const open = q.data!.enrollments.filter((e) => e.status !== "left")
  const left = q.data!.enrollments.filter((e) => e.status === "left")
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">{q.data!.note}</p>
      {!q.data!.enrollments.length && <p className="text-sm">You have not joined any program.</p>}
      <ul className="flex flex-col gap-3">{open.map((e) => <EnrollmentCard key={e.id} e={e} />)}</ul>
      {left.length > 0 && <details className="text-sm"><summary className="min-h-11 cursor-pointer py-2 font-medium text-primary">
        Programs you left ({left.length})</summary><ul className="flex flex-col gap-1">{left.map((e) => <EnrollmentCard key={e.id} e={e} />)}</ul></details>}
    </div>
  )
}

function Interests({ programs, chosen, onChange }: { programs: Program[]; chosen: string[]; onChange: (x: string[]) => void }) {
  const topics = Array.from(new Set(programs.flatMap((p) => p.interest_topics ?? []))).sort()
  const [picked, setPicked] = React.useState<string[]>(chosen)
  if (!topics.length) return null
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="text-sm font-semibold">Topics you are interested in (optional, not stored)</h3>
      <div className="flex flex-wrap gap-x-4 gap-y-2">{topics.map((t) => (
        <div key={t} className="flex min-h-11 items-center gap-2"><Checkbox id={`interest-${t}`} checked={picked.includes(t)}
          onCheckedChange={(v) => setPicked((s) => v === true ? [...s, t] : s.filter((x) => x !== t))} />
          <Label htmlFor={`interest-${t}`} className="font-normal">{t.replace(/_/g, " ")}</Label></div>))}</div>
      <div className="flex flex-wrap items-center gap-3"><Button variant="outline" className="min-h-11" onClick={() => onChange(picked)}>
        Show my interests</Button><span className="text-sm text-muted-foreground">Interests only highlight programs. They
        never change eligibility.</span></div>
    </Panel>
  )
}

const CLOSED = { capability_not_released: "programs.lockedRelease", service_suspended: "programs.lockedSuspended",
  pilot_participants_only: "programs.lockedPilot" } as const

/** Switched off: one line with the reason. Programs joined before stay reachable, so that they can be left. */
function ProgramsLocked({ reason }: { reason: keyof typeof CLOSED | null }) {
  const { t } = useI18n()
  const joined = useQuery({ queryKey: ["programs", "enrollments"], retry: false, queryFn: () =>
    api<{ enrollments: Enrollment[]; note: string }>("GET", "/programs/enrollments") })
  return (
    <div className="flex flex-col gap-6">
      <Locked name={t("programs.name")} reason={<MedicalText k={reason ? CLOSED[reason] : "programs.locked"} />} as="h2" />
      {!!joined.data?.enrollments.length && <Section title="My programs" id="mine"><MyPrograms /></Section>}
    </div>
  )
}

function ProgramsView() {
  const [interests, setInterests] = React.useState<string[]>([])
  const [cat, recs] = useQueries({ queries: [
    { queryKey: ["programs", "catalogue"], queryFn: () => api<Catalogue>("GET", "/programs") },
    { queryKey: ["programs", "recs", interests], queryFn: () => api<Recs>("GET", "/programs/recommendations" +
      (interests.length ? "?interests=" + encodeURIComponent(interests.join(",")) : "")), retry: false },
  ] })
  if (cat.isLoading || recs.isLoading) return <Skeleton className="h-72" />
  if (cat.isError && recs.isError) {
    const code = cat.error instanceof ApiError ? cat.error.code : undefined
    return code && code in CLOSED ? <ProgramsLocked reason={code as keyof typeof CLOSED} /> : <ErrorState error={cat.error} what="Programs" />
  }
  const data = recs.data?.status === "evaluated" ? recs.data : null
  const shown = data ?? cat.data
  const demo = shown?.demonstration ? shown.demonstration_label : null
  const recNote = recs.error instanceof ApiError && recs.error.status === 403
    ? "Allow storing health information and lab report processing (Settings or My Reports) to see whether approved eligibility criteria apply to you. Browsing never uses your health data."
    : recs.isError ? (recs.error as Error).message : null
  const programs = (shown?.programs ?? []).slice().sort((a, b) => Number(!!b.is_primary) - Number(!!a.is_primary))
  return (
    <div className="flex flex-col gap-6">
      <DemoBanner label={demo} />
      <CriticalNotices notices={recs.data?.critical_notices} text={recs.data?.critical_notice_text} />
      {recNote && <p className="rounded-xl bg-status-info-soft p-3 text-sm">{recNote}</p>}
      {!programs.length ? <ProgramsLocked reason={null} /> : <>
        <p className="text-sm text-muted-foreground">{shown!.note}</p>
        {data ? <>
          <Interests programs={programs} chosen={interests} onChange={setInterests} />
          {data.selection && <Panel><h3 className="text-sm font-semibold">{data.selection.primary ? "Primary suggestion" : "Suggestions"}</h3>
            <p className="mt-1 text-sm">{data.selection.explanation}</p>
            {data.selection.policy && <p className="mt-1 text-xs text-muted-foreground">Policy: {data.selection.policy.title}
              {" "}({data.selection.policy.policy_id} v{data.selection.policy.version}). {data.selection.policy.tie_break_text}</p>}
          </Panel>}
          <p className="text-xs text-muted-foreground">Evaluated {fmtDate(data.evaluated_at)} · engine {data.engine_version}</p>
        </> : <p className="text-sm text-muted-foreground">General information only: no personal eligibility is shown.</p>}
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">{programs.map((p) =>
          <ProgramCard key={`${p.program_id}-${p.version}`} p={p} canEnroll />)}</div>
        <Section title="My programs" id="mine"><MyPrograms /></Section>
      </>}
      <DemoBanner label={demo} />
    </div>
  )
}

export function ProgramsPage({ user }: { user: User }) {
  return (
    <AppShell current="programs" title="Programs" user={user}>
      <Page>
        <PageHeader eyebrow="Prevention" title="Preventive programs" description="Educational programs that a clinician
          has approved. You are never enrolled automatically, and a program is not treatment." />
        <StudyParticipation />
        <ProgramsView />
      </Page>
    </AppShell>
  )
}

