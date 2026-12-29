// What VITA could use from the person's own records, at a glance (VITA remediation): one tile for each group with how much of it
// is recorded, and the details on request. It counts entries. It never says whether a value or an amount is good.
import * as React from "react"
import { Activity, ChevronDown, ClipboardList, Dumbbell, FileText, ListPlus, Lock, ShieldCheck } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"
import type { ContextPanel as Ctx, VitaTool } from "@/lib/types"
import { cn } from "@/lib/utils"
import { ToolAccessList } from "./RecordsUsed"
import { useTexts } from "@/i18n/page"
import { vitaChat } from "@/i18n/pages/vita"

const VERIFY: Record<string, keyof typeof vitaChat.texts> = {
  not_verified: "verifyNot", user_reported_not_a_confirmed_diagnosis: "verifyReported",
  copied_from_report_confirmed_by_user: "verifyConfirmed", clinician_recorded: "verifyClinician",
}
const VITAL_KINDS = 6         // the measurements the server looks for (vita/context.py PANEL_KINDS)
const EMPTY = new Set(["missing", "no_consent"])

/** Filled marks for what is recorded. The number beside it says the same to screen readers. */
function Marks({ done, of }: { done: number; of: number }) {
  return <span className="flex gap-1" aria-hidden="true">{Array.from({ length: of }, (_x, i) => (
    <span key={i} className={cn("h-1.5 flex-1 rounded-full", i < done ? "bg-primary" : "bg-muted-foreground/25")} />))}</span>
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return <li className="flex items-baseline justify-between gap-2"><span className="min-w-0">{label}</span>
    <span className="shrink-0 text-right text-xs text-muted-foreground">{value}</span></li>
}

function More({ icon: Icon, title, children }: { icon: typeof Lock; title: string; children: React.ReactNode }) {
  return (
    <details className="group rounded-xl border bg-card px-3">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 text-sm font-medium [&::-webkit-details-marker]:hidden">
        <Icon className="size-4 shrink-0 text-primary" aria-hidden="true" /><span className="flex-1">{title}</span>
        <ChevronDown className="size-4 shrink-0 transition-transform group-open:rotate-180" aria-hidden="true" /></summary>
      <div className="pb-3">{children}</div>
    </details>
  )
}

export function ContextPanel({ data, loading, tools }: { data?: Ctx; loading: boolean; tools?: VitaTool[] }) {
  const { t } = useTexts(vitaChat)
  const id = React.useId()
  const [open, setOpen] = React.useState<string | null>(null)
  if (loading) return <div className="flex flex-col gap-2 p-4">{[1, 2, 3].map((k) => <Skeleton key={k} className="h-16" />)}</div>
  if (!data) return <p className="p-4 text-sm text-muted-foreground">{t("contextUnavailable")}</p>
  if (data.status !== "ok")
    return (
      <div className="p-4 text-sm">
        <p className="rounded-lg bg-muted p-3">{data.message}</p>
        <a href="/settings" className="mt-3 inline-flex min-h-11 items-center text-sm font-medium text-primary underline">
          {t("reviewPrivacy")}</a>
      </div>
    )
  const vitals = data.vitals ?? [], reports = data.lab_reports ?? [], history = data.history ?? [], lifestyle = data.lifestyle ?? []
  const missing = data.missing ?? []
  const filled = (rows: { state: string }[]) => rows.filter((x) => !EMPTY.has(x.state)).length
  const latest = (dates: (string | null | undefined)[]) => dates.filter(Boolean).map((x) => x!.slice(0, 10)).sort().at(-1)
  const lastVital = latest(vitals.map((v) => v.date)), lastReport = latest(reports.map((r) => r.sample_date))
  const groups = [
    { id: "vitals", icon: Activity, title: t("vitalSigns"), done: vitals.length, of: VITAL_KINDS, note: lastVital && t("latest", { date: lastVital }),
      detail: vitals.map((v, k) => <Row key={k} label={v.label} value={`${v.date?.slice(0, 10) ?? t("noDate")} · ${VERIFY[v.verification_status]
        ? t(VERIFY[v.verification_status]) : v.verification_status}`} />), none: t("noReadings") },
    { id: "labs", icon: FileText, title: t("labReports"), done: reports.length, of: 0, note: lastReport && t("latest", { date: lastReport }),
      detail: reports.map((r) => <Row key={r.report_id} label={r.sample_date ?? t("dateNotPrinted")} value={t("resultCount", { count: r.confirmed_results })} />),
      none: t("noReport") },
    { id: "history", icon: ClipboardList, title: t("historyGroup"), done: filled(history), of: history.length, note: t("verifyReported"),
      detail: history.map((h) => <Row key={h.id} label={h.label} value={h.state_text} />), none: t("nothingRecorded") },
    { id: "lifestyle", icon: Dumbbell, title: t("lifestyle"), done: filled(lifestyle), of: lifestyle.length, note: t("verifyReported"),
      detail: lifestyle.map((h) => <Row key={h.id} label={h.label} value={h.value ? String(h.value).replace(/_/g, " ") : h.state_text} />),
      none: t("nothingRecorded") },
  ]
  const shown = groups.find((g) => g.id === open)
  return (
    <div className="flex flex-col gap-3 p-3 text-sm" data-testid="context-panel">
      <ul className="grid grid-cols-2 gap-2">
        {groups.map((g) => (
          <li key={g.id}>
            <button type="button" aria-expanded={g.id === open} aria-controls={`${id}-detail`} onClick={() => setOpen(g.id === open ? null : g.id)}
              className={cn("flex h-full min-h-28 w-full flex-col gap-1.5 rounded-xl border p-3 text-left hover:border-primary/60",
                g.id === open ? "border-primary bg-accent text-accent-foreground" : "bg-card")}>
              <span className="flex items-center justify-between"><g.icon className="size-5 text-primary" aria-hidden="true" />
                <ChevronDown className={cn("size-4 transition-transform", g.id === open && "rotate-180")} aria-hidden="true" /></span>
              <span className="font-semibold">{g.title}</span>
              <span className="text-xs text-muted-foreground">{g.of ? t("countRecorded", { done: g.done, total: g.of }) : t("countConfirmed", { done: g.done })}</span>
              {g.of > 0 && <Marks done={g.done} of={g.of} />}
              {g.note && g.done > 0 && <span className="text-xs text-muted-foreground">{g.note}</span>}
            </button>
          </li>))}
      </ul>
      <div id={`${id}-detail`} role="region" aria-live="polite" aria-label={shown ? shown.title : t("details")}
        className={cn(shown && "rounded-xl border bg-card p-3")}>
        {shown && (shown.detail.length ? <ul className="flex flex-col gap-2">{shown.detail}</ul>
          : <p className="text-xs text-muted-foreground">{shown.none}</p>)}
      </div>
      <More icon={ListPlus} title={missing.length ? t("notRecorded", { count: missing.length }) : t("nothingMissing")}>
        {missing.length > 0 && <ul className="flex flex-wrap gap-1.5">{missing.map((m, k) => <li key={k}><Badge variant="outline">
          {m.state === "no_consent" ? t("noConsent", { label: m.label }) : m.label}</Badge></li>)}</ul>}
        <a href="/health-profile" className="mt-2 inline-flex min-h-9 items-center text-xs font-medium text-primary underline">
          {t("updateProfile")}</a>
      </More>
      <More icon={Lock} title={t("privacyAccess")}>
        <ul className="mb-3 flex flex-col gap-1.5 text-sm text-muted-foreground">
          {data.notes?.map((n, k) => <li key={k} className="flex gap-1.5"><ShieldCheck className="size-3.5 shrink-0
            text-primary" aria-hidden="true" />{n}</li>)}
        </ul>
        {tools?.length ? <><h4 className="mb-1.5 text-xs font-semibold">{t("canAccess")}</h4><ToolAccessList tools={tools} /></> : null}
      </More>
    </div>
  )
}
