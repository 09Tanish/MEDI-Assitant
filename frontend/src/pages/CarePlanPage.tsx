// Care Plan (Phase 22, UX-15; UX-08): first the next appointment and the questions for the doctor, then the rest of the
// person's own entries. Add, mark done, cancel (asked twice, with undo), edit and delete (asked twice). PreventVital
// suggests no check-up, target, exercise or date, and sends no alerts; a passed date is said, not judged.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CalendarDays, CircleHelp, ListChecks, BellRing, Target, Trash2 } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { Disclosure } from "@/components/health/Disclosure"
import { HealthCategoryCard } from "@/components/health/HealthCategoryCard"
import { ToneNote, fmtDate } from "@/components/health/status"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import { useI18n, type Key } from "@/lib/i18n"
import type { User } from "@/lib/types"
import { useTexts } from "@/i18n/page"
import { care } from "@/i18n/pages/care"

export interface CareItem { id: string; kind: "appointment" | "reminder" | "question"; status: "planned" | "done" | "cancelled"; due_at: string | null
  title: string; place: string | null; notes: string | null; past_due: boolean }
export interface CareChange { title?: string; due_at?: string | null; place?: string | null; notes?: string | null }
type Emergency = { title?: string; message?: string } | null | undefined
const KIND: Record<CareItem["kind"], { label: Key; icon: typeof CalendarDays }> = { appointment: { label: "care.kind.appointment", icon: CalendarDays },
  reminder: { label: "care.kind.reminder", icon: BellRing }, question: { label: "care.kind.question", icon: CircleHelp } }

/** The value of a date-and-time field: the person's own local time, without seconds. */
export function localInput(iso: string | null): string {
  if (!iso) return ""
  const d = new Date(iso), two = (n: number) => String(n).padStart(2, "0")
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}T${two(d.getHours())}:${two(d.getMinutes())}`
}

/** The fields of an entry, for adding and for changing one. */
function Fields({ kind, item, prefix }: { kind: CareItem["kind"]; item?: CareItem; prefix: string }) {
  const { t } = useI18n()
  return (
    <>
      <div className="grid gap-1"><Label htmlFor={`${prefix}-title`}>{t(kind === "question" ? "care.question" : "care.titleField")}</Label>
        <Input id={`${prefix}-title`} name="title" required maxLength={160} defaultValue={item?.title} className="min-h-11" /></div>
      <div className="grid gap-1"><Label htmlFor={`${prefix}-due`}>{t(kind === "question" ? "care.whenOptional" : "care.when")}</Label>
        <Input id={`${prefix}-due`} name="due" type="datetime-local" required={kind !== "question"} defaultValue={localInput(item?.due_at ?? null)} className="min-h-11" /></div>
      {kind === "appointment" && <div className="grid gap-1"><Label htmlFor={`${prefix}-place`}>{t("care.place")}</Label>
        <Input id={`${prefix}-place`} name="place" maxLength={160} defaultValue={item?.place ?? ""} className="min-h-11" /></div>}
      <div className="grid gap-1 sm:col-span-2"><Label htmlFor={`${prefix}-notes`}>{t("care.notes")}</Label>
        <Textarea id={`${prefix}-notes`} name="notes" maxLength={1000} defaultValue={item?.notes ?? ""} /></div>
    </>
  )
}

function read(form: HTMLFormElement) {
  const f = new FormData(form), due = String(f.get("due") || "")
  return { title: String(f.get("title")), place: String(f.get("place") ?? "") || null, notes: String(f.get("notes") || "") || null, due }
}

type Ask = { id: string; what: "cancel" | "delete" | "edit" } | null

export function CareList({ items, onStatus, onDelete, onEdit, busy, empty }: { items: CareItem[]; onStatus: (i: CareItem, s: CareItem["status"]) => void
  onDelete: (i: CareItem) => void; onEdit?: (i: CareItem, change: CareChange) => void; busy: boolean; empty?: string }) {
  const { t } = useI18n()
  const [ask, setAsk] = React.useState<Ask>(null)
  const [back, setBack] = React.useState<Ask>(null)        // the button that gets the focus again after a step is left
  const leave = () => { setBack(ask); setAsk(null) }
  const returns = (i: CareItem, what: NonNullable<Ask>["what"]) => back?.id === i.id && back.what === what
  if (!items.length) return <p className="rounded-xl border border-dashed bg-card p-4 text-sm text-muted-foreground">{empty}</p>
  return (
    <ul className="flex flex-col gap-3">{items.map((i) => {
      const k = KIND[i.kind], step = ask?.id === i.id ? ask.what : null, name = { title: i.title }
      const edit = (e: React.FormEvent<HTMLFormElement>) => {
        e.preventDefault()
        const v = read(e.currentTarget)
        // A date that was not touched is not sent: it keeps its seconds and is not checked again.
        onEdit!(i, { title: v.title, notes: v.notes, ...(i.kind === "appointment" ? { place: v.place } : {}),
          ...(v.due === localInput(i.due_at) ? {} : { due_at: v.due ? new Date(v.due).toISOString() : null }) })
        leave()
      }
      return (
        <li key={i.id} className="rounded-xl border bg-card p-4">
          <div className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-3">
            <k.icon className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
            <div className="min-w-0">
              <p className="text-xs text-muted-foreground">{t(k.label)}{i.status !== "planned" ? ` · ${t(`care.status.${i.status}`)}` : i.past_due ? ` · ${t("care.passed")}` : ""}</p>
              <h3 className="font-semibold break-words">{i.title}</h3>
              {i.due_at && <p className="text-sm">{fmtDate(i.due_at, true)}</p>}
              {i.place && <p className="text-sm break-words text-muted-foreground">{i.place}</p>}
              {i.notes && <p className="mt-1 text-sm whitespace-pre-wrap break-words">{i.notes}</p>}
            </div>
          </div>
          {step === "edit" ? (
            <form onSubmit={edit} className="mt-3 grid gap-3 sm:grid-cols-2" aria-label={t("care.editName", name)}
              onKeyDown={(e) => { if (e.key === "Escape") leave() }}
              ref={(el) => { if (el && !el.contains(document.activeElement)) el.querySelector("input")?.focus() }}>
              <Fields kind={i.kind} item={i} prefix={`e-${i.id}`} />
              <div className="flex flex-wrap gap-2 sm:col-span-2"><Button type="submit" className="min-h-11" disabled={busy}>{t("care.save")}</Button>
                <Button type="button" variant="outline" className="min-h-11" onClick={leave}>{t("care.discard")}</Button></div>
            </form>
          ) : step === "cancel" ? (
            <div className="mt-3 flex flex-col gap-2" role="group" aria-label={t("care.cancelName", name)}>
              <p className="text-sm font-medium">{t("care.cancelAsk")}</p>
              <div className="flex flex-wrap gap-2">
                <Button className="min-h-11" autoFocus disabled={busy} onClick={() => { setAsk(null); onStatus(i, "cancelled") }}>{t("care.cancelYes")}</Button>
                <Button variant="outline" className="min-h-11" onClick={leave}>{t("care.keep")}</Button></div>
            </div>
          ) : (
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {i.status === "planned" ? <>
                <Button variant="outline" className="min-h-11" disabled={busy} onClick={() => onStatus(i, "done")} aria-label={t("care.doneName", name)}>{t("care.done")}</Button>
                {i.kind !== "question" && <Button variant="outline" className="min-h-11" disabled={busy} autoFocus={returns(i, "cancel")}
                  onClick={() => setAsk({ id: i.id, what: "cancel" })} aria-label={t("care.cancelName", name)}>{t("care.cancel")}</Button>}
              </> : <Button variant="outline" className="min-h-11" disabled={busy} onClick={() => onStatus(i, "planned")} aria-label={t("care.reopenName", name)}>{t("care.reopen")}</Button>}
              {onEdit && <Button variant="outline" className="min-h-11" autoFocus={returns(i, "edit")} onClick={() => setAsk({ id: i.id, what: "edit" })}
                aria-label={t("care.editName", name)}>{t("care.edit")}</Button>}
              {step === "delete" ? <>
                <Button variant="destructive" className="min-h-11" autoFocus disabled={busy} onClick={() => onDelete(i)} aria-label={t("care.deleteYesName", name)}>{t("care.deleteYes")}</Button>
                <Button variant="outline" className="min-h-11" onClick={leave}>{t("care.keep")}</Button>
              </> : <Button variant="ghost" size="icon" className="size-11" autoFocus={returns(i, "delete")} onClick={() => setAsk({ id: i.id, what: "delete" })}
                aria-label={t("care.delete", name)}><Trash2 aria-hidden="true" /></Button>}
            </div>
          )}
        </li>)
    })}</ul>
  )
}

function Notebook() {
  const { t } = useI18n()
  const { t: word, rich } = useTexts(care)
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ["care"], queryFn: () => api<{ items: CareItem[]; note: string }>("GET", "/experience/care") })
  const asked = new URLSearchParams(window.location.search).get("add") === "question"                    // link from VITA
  const [open, setOpen] = React.useState(asked)
  const [kind, setKind] = React.useState<CareItem["kind"]>(asked ? "question" : "appointment")
  const [emergency, setEmergency] = React.useState<Emergency>(null)
  const [said, setSaid] = React.useState<{ text: string; undo?: CareItem } | null>(null)
  const status_ = React.useRef<HTMLDivElement>(null)
  React.useEffect(() => { if (said) status_.current?.focus() }, [said])
  const run = useMutation({ mutationFn: (f: () => Promise<unknown>) => f(),
    onSuccess: (r) => { setEmergency((r as { emergency?: Emergency })?.emergency ?? null); qc.invalidateQueries({ queryKey: ["care"] }) } })
  const send = (method: string, path: string, body: unknown, done: { text: string; undo?: CareItem }, then?: () => void) => {
    setSaid(null)
    run.mutate(async () => { const r = await api(method, path, body); then?.(); setSaid(done); return r })
  }
  const add = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget, v = read(form)
    send("POST", "/experience/care", { kind, title: v.title, place: v.place, notes: v.notes, due_at: v.due ? new Date(v.due).toISOString() : null },
      { text: t("care.added") }, () => form.reset())
  }
  const status = (i: CareItem, s: CareItem["status"]) => send("PATCH", `/experience/care/${i.id}`, { status: s },
    { text: t(s === "done" ? "care.saidDone" : s === "cancelled" ? "care.saidCancelled" : "care.saidPlanned", { title: i.title }),
      undo: s === "planned" ? undefined : i })
  const list = { onStatus: status, busy: run.isPending,
    onDelete: (i: CareItem) => send("DELETE", `/experience/care/${i.id}`, undefined, { text: t("care.deleted") }),
    onEdit: (i: CareItem, change: CareChange) => send("PATCH", `/experience/care/${i.id}`, change, { text: t("care.saved") }) }
  const items = q.data?.items ?? []
  const planned = items.filter((i) => i.status === "planned"), closed = items.filter((i) => i.status !== "planned")
  const next = planned.find((i) => i.kind === "appointment" && !i.past_due)                             // the server sorts by date
  const questions = planned.filter((i) => i.kind === "question")
  const others = planned.filter((i) => i.kind !== "question" && i !== next)
  return (
    <div className="flex flex-col gap-6">
      {emergency && <ToneNote tone="critical" role="alert" title={emergency.title ?? word("emergencyTitle")}>{emergency.message ?? word("getHelp")}{" "}
        {rich("call", { number: <a className="font-bold underline" href="tel:112">112</a> })}</ToneNote>}
      <p className="text-sm text-muted-foreground">{q.data?.note}</p>
      <div ref={status_} role="status" tabIndex={-1} className={said ? "flex flex-wrap items-center gap-3 rounded-xl border bg-card p-3 text-sm" : "sr-only"}>
        {said && <><span>{said.text}</span>{said.undo && <Button variant="outline" className="min-h-11" disabled={run.isPending}
          onClick={() => status(said.undo!, "planned")}>{t("care.undo")}</Button>}</>}
      </div>
      {run.isError && <p role="alert" className="text-sm text-status-critical">{(run.error as Error).message}</p>}
      {q.isLoading ? <Skeleton className="h-40" /> : q.isError ? <ErrorState error={q.error} what={word("entriesError")} /> : <>
        <Section title={t("care.next")} id="next"><CareList items={next ? [next] : []} {...list} empty={t("care.noNext")} /></Section>
        <Section title={t("care.questions")} id="questions"><CareList items={questions} {...list} empty={t("care.noQuestions")} /></Section>
      </>}
      <div className="flex flex-col gap-3">
        <Button className="min-h-11 self-start" variant={open ? "outline" : "default"} aria-expanded={open} aria-controls="care-add"
          onClick={() => setOpen((o) => !o)}>{t(open ? "care.hideForm" : "care.add")}</Button>
        <div id="care-add" hidden={!open}>{open && <Panel>
          <form onSubmit={add} className="grid gap-3 sm:grid-cols-2" aria-label={t("care.add")}>
            <div className="grid gap-1"><Label htmlFor="c-kind">{t("care.what")}</Label>
              <select id="c-kind" autoFocus value={kind} onChange={(e) => setKind(e.target.value as CareItem["kind"])} className="min-h-11 rounded-md border
                border-input bg-transparent px-3 text-sm">{Object.entries(KIND).map(([k, v]) => <option key={k} value={k}>{t(v.label)}</option>)}</select></div>
            <Fields kind={kind} prefix="c" />
            <div className="sm:col-span-2"><Button type="submit" className="min-h-11" disabled={run.isPending}>{t("care.submit")}</Button></div>
          </form>
        </Panel>}</div>
      </div>
      {!q.isLoading && !q.isError && <Section title={t("care.others")} id="planned"><CareList items={others} {...list} empty={t("care.noOthers")} /></Section>}
      {closed.length > 0 && <Disclosure label={t("care.closed", { count: closed.length })}><CareList items={closed} {...list} /></Disclosure>}
    </div>
  )
}

export function CarePlanPage({ user }: { user: User }) {
  const { t } = useI18n()
  const { t: word } = useTexts(care)
  return (
    <AppShell current="care-plan" title={t("care.title")} user={user}>
      <Page>
        <PageHeader title={t("care.title")} description={t("care.page")} />
        <ConsentGate need={["health_data_storage", "care_planning"]} what={word("yourPlan")}><Notebook /></ConsentGate>
        <Section title={t("care.more")} id="more"><div className="grid gap-4 sm:grid-cols-2">
          <HealthCategoryCard title={word("goalsTitle")} icon={Target} href="/health-profile" detail={word("goalsDetail")} />
          <HealthCategoryCard title={word("programsTitle")} icon={ListChecks} href="/programs" detail={word("programsDetail")} />
        </div></Section>
      </Page>
    </AppShell>
  )
}
