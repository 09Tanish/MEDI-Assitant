// My Reports (Phase 12, §12/§18): upload, review and correct, confirm, delete, and "Understand Your Report in
// 2 Minutes" for confirmed reports. The upload, extraction, correction and confirmation workflow is unchanged: the
// same API endpoints as the earlier page. Photo (camera) extraction stays disabled unless the
// server enables it, and production never does.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  AlertTriangle, CheckCircle2, ClipboardList, Clock, Eye, FileText, FileUp, Loader2, ListChecks, MessageSquareText,
  Pencil, Trash2, Download, XCircle,
} from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, EmptyState, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { BiomarkerEducationCard } from "@/components/health/BiomarkerEducationCard"
import { MedicalGlossaryTooltip } from "@/components/health/MedicalGlossaryTooltip"
import { MedicalInfographic } from "@/components/health/MedicalInfographic"
import { ReportDistributionDonut } from "@/components/health/ReportDistributionDonut"
import { ReportSummaryCards } from "@/components/health/ReportSummaryCards"
import { StatusBadge, ToneNote, fmtDate, fmtDelta, fmtValue } from "@/components/health/status"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { DocumentFindings, SourcePage, VerifyFields, verificationProgress } from "@/components/labs/SourceVerification"
import { UnreadLines } from "@/components/labs/UnreadLines"
import { api, ApiError } from "@/lib/api"
import type { LabReport, ReportSummary, ResultCard, ReviewObservation } from "@/lib/health"
import type { User } from "@/lib/types"
import { cn } from "@/lib/utils"

const photosEnabled = () => document.getElementById("root")?.dataset.photoUploads === "1"
const STATUS_TEXT: Record<string, string> = {
  uploaded: "Uploaded", processing: "Reading", review_required: "Needs your review", confirmed: "Confirmed",
  failed: "Could not be read", deleted: "Deleted",
}

function useReportParam(): [string | null, (id: string | null) => void] {
  const [id, setId] = React.useState<string | null>(() => new URLSearchParams(window.location.search).get("report"))
  const set = React.useCallback((v: string | null) => {
    const u = new URL(window.location.href)
    if (v) u.searchParams.set("report", v)
    else u.searchParams.delete("report")
    window.history.replaceState(null, "", u.toString())
    setId(v)
  }, [])
  return [id, set]
}

async function uploadFile(file: File) {
  // Same-origin multipart upload; the CSRF token comes from the shared client.
  const { csrf_token } = await api<{ csrf_token: string }>("GET", "/auth/csrf")
  const form = new FormData()
  form.append("file", file)
  const res = await fetch("/api/v1/labs/reports", { method: "POST", body: form, credentials: "same-origin",
    headers: { "X-CSRF-Token": csrf_token, Accept: "application/json" } })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(data.error || data.message || "Upload failed", res.status, data.code)
  return data as { report: LabReport; notices: string[] }
}

function UploadPanel({ onUploaded }: { onUploaded: (r: LabReport, notices: string[]) => void }) {
  const photos = photosEnabled()
  const ref = React.useRef<HTMLInputElement>(null)
  const [msg, setMsg] = React.useState<{ tone: "info" | "error"; text: string } | null>(null)
  const up = useMutation({ mutationFn: uploadFile,
    onSuccess: (d) => {
      if (ref.current) ref.current.value = ""
      setMsg(d.report.status === "failed" ? { tone: "error", text: d.report.error_message ?? "The report could not be read." }
        : d.notices.includes("duplicate_upload") ? { tone: "info", text: "You uploaded this file before." } : null)
      onUploaded(d.report, d.notices)
    },
    onError: (e) => setMsg({ tone: "error", text: (e as Error).message }) })
  return (
    <Panel className="flex flex-col gap-3 bg-brand-lavender">
      <div className="flex items-center gap-3">
        <span className="flex size-10 items-center justify-center rounded-xl bg-card text-primary">
          <FileUp className="size-5" aria-hidden="true" /></span>
        <div><h2 className="font-semibold">Upload a lab report</h2>
          <p className="text-xs text-muted-foreground">Read on this server. You check every value before it is saved.</p></div>
      </div>
      <form className="flex flex-col gap-2" onSubmit={(e) => { e.preventDefault()
        const f = ref.current?.files?.[0]
        if (f) up.mutate(f) }}>
        <Label htmlFor="lab-file" className="sr-only">Report file</Label>
        <Input id="lab-file" ref={ref} type="file" required className="min-h-11 bg-card"
          accept={photos ? ".pdf,.jpg,.jpeg,.png,.heic,application/pdf,image/jpeg,image/png,image/heic"
            : ".pdf,.png,application/pdf,image/png"} />
        <p className="text-xs text-muted-foreground">{photos ? "PDF, JPG, PNG or HEIC, up to 20 MB."
          : "PDF or PNG, up to 20 MB. Photos of reports (JPG, HEIC) are not supported yet: ask your laboratory for the PDF."}</p>
        <Button type="submit" className="min-h-11" disabled={up.isPending}>
          {up.isPending ? <><Loader2 className="animate-spin" aria-hidden="true" />Reading the report…</> : "Upload and read"}
        </Button>
      </form>
      {msg && <p role={msg.tone === "error" ? "alert" : "status"} className={cn("text-sm", msg.tone === "error"
        ? "text-status-critical" : "text-muted-foreground")}>{msg.text}</p>}
    </Panel>
  )
}

function ReportList({ reports, current, onOpen }: { reports: LabReport[]; current: string | null
  onOpen: (id: string) => void }) {
  if (!reports.length) return <p className="text-sm text-muted-foreground">No reports yet.</p>
  return (
    <ul className="flex flex-col gap-2" aria-label="Your reports, newest first">
      {reports.map((r) => {
        const Icon = r.status === "confirmed" ? CheckCircle2 : r.status === "failed" ? XCircle
          : r.status === "review_required" ? ClipboardList : Clock
        return (
          <li key={r.id}>
            <button type="button" onClick={() => onOpen(r.id)} aria-current={current === r.id ? "true" : undefined}
              className={cn("flex w-full min-w-0 items-start gap-3 rounded-xl border bg-card p-3 text-left transition-colors",
                "hover:border-primary/50", current === r.id && "border-primary ring-1 ring-primary")}>
              <Icon className={cn("mt-0.5 size-5 shrink-0", r.status === "confirmed" ? "text-primary"
                : r.status === "failed" ? "text-status-critical" : "text-status-outside")} aria-hidden="true" />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{r.lab_name || r.original_filename || "Report"}</span>
                <span className="block text-xs text-muted-foreground">{r.sample_date ? `Sample ${fmtDate(r.sample_date)}`
                  : `Uploaded ${fmtDate(r.created_at)}`} · {r.observation_count} result{r.observation_count === 1 ? "" : "s"}</span>
              </span>
              <Badge variant="outline" className="shrink-0">{STATUS_TEXT[r.status] ?? r.status}</Badge>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

// ---------------------------------------------------------------- review (unchanged workflow, new presentation)
function CorrectionDialog({ o, reportId, catalogue, onClose }: { o: ReviewObservation | null; reportId: string
  catalogue: { id: string; name: string }[]; onClose: () => void }) {
  const qc = useQueryClient()
  const cur = (f: "value" | "unit" | "reference_range", fb: string | null) => ((o && f in o.corrections ? o.corrections[f] : fb) ?? "")
  const [form, setForm] = React.useState({ test_id: "", value: "", unit: "", reference_range: "" })
  React.useEffect(() => {
    if (o) setForm({ test_id: o.effective.test_id ?? "", value: cur("value", o.raw.value_text),
      unit: cur("unit", o.raw.unit_text), reference_range: cur("reference_range", o.raw.reference_range_text) })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [o])
  const save = useMutation({
    mutationFn: () => {
      const body: Record<string, string | null> = {}
      if ((form.test_id || null) !== (o!.effective.test_id || null)) body.test_id = form.test_id || null
      if (form.value !== cur("value", o!.raw.value_text)) body.value = form.value
      if (form.unit !== cur("unit", o!.raw.unit_text)) body.unit = form.unit
      if (form.reference_range !== cur("reference_range", o!.raw.reference_range_text))
        body.reference_range = form.reference_range
      if (!Object.keys(body).length) throw new Error("Nothing changed.")
      return api("PATCH", `/labs/reports/${reportId}/observations/${o!.id}`, body)
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["lab-obs", reportId] }); onClose() },
  })
  return (
    <Dialog open={!!o} onOpenChange={(v) => { if (!v) onClose() }}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Correct this result</DialogTitle>
          <DialogDescription>The value read from the report is kept; your correction is stored next to it.</DialogDescription>
        </DialogHeader>
        {o && <p className="rounded-lg bg-muted p-2 font-mono text-xs break-words">Page {o.source_page}: {o.raw.source_text}</p>}
        <form id="correct-form" className="grid gap-3" onSubmit={(e) => { e.preventDefault(); save.mutate() }}>
          <div className="grid gap-1"><Label htmlFor="c-test">Test</Label>
            <select id="c-test" value={form.test_id} onChange={(e) => setForm({ ...form, test_id: e.target.value })}
              className="min-h-11 rounded-md border border-input bg-transparent px-3 text-sm">
              <option value="">Not in the catalogue</option>
              {catalogue.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select></div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-1"><Label htmlFor="c-value">Value</Label>
              <Input id="c-value" className="min-h-11" value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} /></div>
            <div className="grid gap-1"><Label htmlFor="c-unit">Unit</Label>
              <Input id="c-unit" className="min-h-11" value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} /></div>
          </div>
          <div className="grid gap-1"><Label htmlFor="c-range">Printed range</Label>
            <Input id="c-range" className="min-h-11" value={form.reference_range}
              onChange={(e) => setForm({ ...form, reference_range: e.target.value })} /></div>
          {save.isError && <p role="alert" className="text-sm text-status-critical">{(save.error as Error).message}</p>}
        </form>
        <DialogFooter>
          <Button variant="outline" className="min-h-11" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="correct-form" className="min-h-11" disabled={save.isPending}>Save correction</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ReviewReport({ report, onChanged }: { report: LabReport; onChanged: () => void }) {
  const qc = useQueryClient()
  const editable = report.status === "review_required"
  const obs = useQuery({ queryKey: ["lab-obs", report.id],
    queryFn: () => api<{ observations: ReviewObservation[] }>("GET", `/labs/reports/${report.id}/observations`) })
  const cat = useQuery({ queryKey: ["lab-catalogue"],
    queryFn: () => api<{ tests: { id: string; name: string }[] }>("GET", "/labs/catalogue") })
  const meta = report.metadata?.effective ?? {}
  const [sampleDate, setSampleDate] = React.useState(String(meta.sample_date ?? ""))
  const [labName, setLabName] = React.useState(String(meta.lab_name ?? ""))
  const [excluded, setExcluded] = React.useState<Set<string>>(new Set())
  const [editing, setEditing] = React.useState<ReviewObservation | null>(null)
  const [viewing, setViewing] = React.useState<string | null>(null)
  const [note, setNote] = React.useState<string | null>(null)
  const list = obs.data?.observations ?? []
  const shown = list.find((o) => o.id === viewing) ?? list.find((o) => o.provenance?.bbox) ?? null
  const hasSource = list.some((o) => o.provenance?.bbox)
  const progress = verificationProgress(list, excluded)
  const linesOpen = editable ? report.unread_lines?.open ?? 0 : 0
  const saveMeta = useMutation({
    mutationFn: () => api("PATCH", `/labs/reports/${report.id}/metadata`, { ...(sampleDate ? { sample_date: sampleDate } : {}),
      lab_name: labName }),
    onSuccess: () => { setNote("Details saved."); qc.invalidateQueries({ queryKey: ["lab-report", report.id] }) },
    onError: (e) => setNote(e instanceof ApiError && e.code === "no_changes" ? "Nothing changed." : (e as Error).message),
  })
  const confirm = useMutation({
    mutationFn: () => api("POST", `/labs/reports/${report.id}/confirm`, { exclude: [...excluded] }),
    onSuccess: () => { setNote(null); onChanged() },
    onError: (e) => setNote(e instanceof ApiError && e.code === "unresolved_warnings"
      ? "Some results still need a fix or a check (marked “Required” or “Must check”). Correct, verify or untick them, check the lines that were not read, and enter the sample date."
      : (e as Error).message),
  })
  return (
    <div className="flex flex-col gap-4">
      <ToneNote tone="info" title="Check every value against your report">
        Values were read automatically and can be wrong. Correct anything that differs from the paper or PDF, untick results
        you do not want saved, then confirm. <a className="font-medium underline" href={`/api/v1/labs/reports/${report.id}/file`}
          target="_blank" rel="noopener noreferrer">Open the original file</a></ToneNote>
      <Panel>
        <form className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={(e) => { e.preventDefault(); saveMeta.mutate() }}>
          <div className="grid gap-1"><Label htmlFor="r-date">Sample date</Label>
            <Input id="r-date" type="date" className="min-h-11" value={sampleDate} disabled={!editable}
              onChange={(e) => setSampleDate(e.target.value)} /></div>
          <div className="grid gap-1"><Label htmlFor="r-lab">Laboratory</Label>
            <Input id="r-lab" className="min-h-11" value={labName} disabled={!editable} onChange={(e) => setLabName(e.target.value)} /></div>
          <Button type="submit" variant="outline" className="min-h-11" disabled={!editable || saveMeta.isPending}>Save details</Button>
        </form>
        {(report.warnings ?? []).length > 0 && (
          <ul className="mt-3 flex flex-col gap-1 text-sm">{report.warnings!.map((w) => (
            <li key={w.code} className="flex items-center gap-2"><AlertTriangle className="size-4 text-status-outside" aria-hidden="true" />
              {w.message}{w.blocking && <Badge variant="outline">Required</Badge>}</li>))}</ul>
        )}
        {report.document && <div className="mt-3 border-t pt-3"><DocumentFindings doc={report.document} /></div>}
      </Panel>
      {obs.isLoading ? <Skeleton className="h-48" /> : obs.isError ? <ErrorState error={obs.error} what="The results" /> : (
        <div className={cn("grid gap-4", hasSource && "lg:grid-cols-[minmax(0,1fr)_minmax(0,0.9fr)] lg:items-start")}>
        <div className="flex flex-col gap-2">
        <p className="text-sm" role="status" aria-live="polite" data-testid="verify-progress">
          {progress.open === 0 ? (linesOpen ? `All ${progress.total} included results are checked.` : `All ${progress.total} included results are ready to confirm.`)
            : `${progress.done} of ${progress.total} included results ready; ${progress.open} still need a fix or a check.`}
          {linesOpen > 0 && ` ${linesOpen} ${linesOpen === 1 ? "line that was not read needs" : "lines that were not read need"} a check below.`}</p>
        <ul className="flex flex-col gap-2" aria-label="Results read from the report">
          {obs.data!.observations.map((o) => {
            const on = !excluded.has(o.id) && o.status !== "rejected"
            const blocking = o.blocking_warnings.length > 0
            return (
              <li key={o.id} className={cn("@container flex flex-col gap-2 rounded-xl border bg-card p-3",
                blocking && on && "border-status-outside", !on && "opacity-60", shown?.id === o.id && hasSource && "ring-2 ring-primary/40")}>
                <div className="flex flex-col gap-2 @2xl:flex-row @2xl:items-center">
                <div className="flex min-w-0 items-center gap-3 @2xl:w-56 @2xl:shrink-0">
                  <Checkbox id={`inc-${o.id}`} checked={on} disabled={!editable} className="size-5"
                    aria-label={`Include ${o.effective.test_name ?? o.raw.printed_name}`}
                    onCheckedChange={(v) => setExcluded((s) => { const n = new Set(s); if (v) n.delete(o.id); else n.add(o.id); return n })} />
                  <label htmlFor={`inc-${o.id}`} className="min-w-0">
                    <span className="block truncate font-medium">{o.effective.test_name ?? o.raw.printed_name}</span>
                    <span className="block truncate text-xs text-muted-foreground">Printed: {o.raw.printed_name}</span>
                    {o.raw.source === "user_entered" && <Badge variant="outline" className="mt-1">Typed by you</Badge>}
                  </label>
                </div>
                <div className="grid flex-1 grid-cols-3 gap-2 text-sm">
                  <div><span className="block text-xs text-muted-foreground">Value</span>
                    <span className="tabular-nums">{fmtValue(o.effective.value, o.effective.comparator, o.effective.unit)}</span>
                    {"value" in o.corrections && <span className="block text-xs text-muted-foreground">read as {o.raw.value_text}</span>}</div>
                  <div><span className="block text-xs text-muted-foreground">Printed range</span>
                    {o.effective.reference_range?.text ?? o.raw.reference_range_text ?? "—"}</div>
                  <div><span className="block text-xs text-muted-foreground">Lab flag</span>{o.raw.flag_text || "—"}</div>
                </div>
                <div className="flex flex-wrap items-center gap-2 @2xl:shrink-0">
                  {o.provenance?.bbox && <Button variant="ghost" size="sm" className="min-h-11" aria-pressed={shown?.id === o.id}
                    onClick={() => setViewing(o.id)} aria-label={`Source: where ${o.raw.printed_name} was read`}>
                    <Eye aria-hidden="true" />Source</Button>}
                  <Button variant="outline" size="sm" className="min-h-11" disabled={!editable} onClick={() => setEditing(o)}>
                    <Pencil aria-hidden="true" />Correct</Button>
                </div>
                </div>
                {o.warnings.length > 0 && <p className="text-xs text-status-outside">{o.warnings.map((w) => w.message).join(" ")}
                  {blocking && " (Required)"}</p>}
                {on && <VerifyFields reportId={report.id} o={o} editable={editable} onCorrect={() => setEditing(o)} />}
              </li>
            )
          })}
        </ul>
        </div>
        {hasSource && <aside aria-label="Original report" className="lg:sticky lg:top-4"><Panel><SourcePage reportId={report.id} o={shown} /></Panel></aside>}
        </div>
      )}
      <UnreadLines report={report} editable={editable} />
      {note && <p role="status" className="text-sm">{note}</p>}
      {editable && <div className="flex flex-wrap gap-2">
        <Button className="min-h-11" onClick={() => confirm.mutate()} disabled={confirm.isPending}>
          <CheckCircle2 aria-hidden="true" />Confirm and save {obs.data ? obs.data.observations.filter((o) => !excluded.has(o.id)
            && o.status !== "rejected").length : ""} results</Button>
      </div>}
      <CorrectionDialog o={editing} reportId={report.id} catalogue={cat.data?.tests ?? []} onClose={() => setEditing(null)} />
    </div>
  )
}

// ---------------------------------------------------------------- "Understand Your Report in 2 Minutes"
export function UnderstandReport({ s, cards }: { s: ReportSummary; cards?: ResultCard[] }) {
  const byId = new Map(s.observations.map((o) => [o.observation_id, o]))
  const cardById = new Map((cards ?? []).map((c) => [c.observation_id, c]))
  const discuss = new Map(s.discussion_points.map((d) => [d.observation_id, d.text]))
  const outside = s.outside_range.map((id) => byId.get(id)!).filter(Boolean)
  const changes = s.observations.filter((o) => o.previous_compatible?.status === "available" && o.previous_compatible.change)
  const critical = s.lab_critical.map((id) => byId.get(id)!).filter(Boolean)
  return (
    <div className="flex flex-col gap-6">
      <section aria-labelledby="u2m" className="flex flex-col gap-4 rounded-2xl border bg-card p-4 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold tracking-wide text-primary uppercase">Report summary</p>
            <h2 id="u2m" className="text-xl font-bold tracking-tight sm:text-2xl">Understand Your Report in 2 Minutes</h2>
            <p className="mt-1 text-sm text-muted-foreground">{s.report.lab_name ?? "Laboratory not recorded"} · Sample{" "}
              {fmtDate(s.report.sample_date)} · <span className="inline-flex items-center gap-1"><CheckCircle2
                className="size-3.5 text-primary" aria-hidden="true" /><MedicalGlossaryTooltip id="confirmed">
                Confirmed by you</MedicalGlossaryTooltip> {fmtDate(s.report.confirmed_at)}</span></p>
          </div>
        </div>
        {critical.length > 0 && (
          <ToneNote tone="critical" role="alert" title={`The laboratory marked ${critical.length} result${critical.length > 1
            ? "s" : ""} as critical`}>
            {critical.map((o) => o.name).join(", ")}. Contact your doctor or the laboratory promptly. If you feel unwell,
            call <a className="font-semibold underline" href="tel:112">112</a>.</ToneNote>
        )}
        <ReportSummaryCards s={s} />
        <div className="grid gap-6 lg:grid-cols-2">
          <div><h3 className="mb-2 font-semibold">Your results against the <MedicalGlossaryTooltip id="printed_range">printed
            range</MedicalGlossaryTooltip></h3><ReportDistributionDonut s={s} /></div>
          <div className="flex flex-col gap-3">
            <h3 className="font-semibold">Outside the printed range ({outside.length})</h3>
            {outside.length === 0 ? <p className="text-sm text-muted-foreground">No confirmed result was outside its printed
              range.</p> : (
              <ul className="flex flex-col gap-2">{outside.map((o) => (
                <li key={o.observation_id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3">
                  <span className="min-w-0"><a href={`#bm-${o.observation_id}`} className="font-medium hover:underline">{o.name}</a>
                    <span className="block text-sm tabular-nums">{fmtValue(o.value, o.comparator, o.unit)}
                      <span className="text-muted-foreground"> · printed range {o.reported_range}</span></span></span>
                  <StatusBadge bucket={o.comparison} critical={o.lab_critical} short />
                </li>))}</ul>
            )}
            <p className="text-xs text-muted-foreground">{s.lab_flagged.length} result{s.lab_flagged.length === 1 ? " was" : "s were"}{" "}
              flagged by the laboratory. Distance from the range is not a measure of severity.</p>
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="flex flex-col gap-2 rounded-xl border p-4">
            <h3 className="flex items-center gap-2 font-semibold"><ListChecks className="size-4 text-primary" aria-hidden="true" />
              Changes since earlier reports</h3>
            {changes.length === 0 ? <p className="text-sm text-muted-foreground">No earlier <MedicalGlossaryTooltip
              id="compatible">compatible results</MedicalGlossaryTooltip> to compare with.</p> : (
              <ul className="flex flex-col gap-1.5 text-sm">{changes.map((o) => (
                <li key={o.observation_id} className="flex justify-between gap-2"><span>{o.name}</span>
                  <span className="tabular-nums font-medium">{fmtDelta(o.previous_compatible!.change!.delta,
                    o.previous_compatible!.change!.unit)}</span></li>))}</ul>
            )}
            <p className="text-xs text-muted-foreground"><MedicalGlossaryTooltip id="numerical_change">Arithmetic
              only</MedicalGlossaryTooltip>; not a judgement of better or worse.</p>
          </div>
          <div className="flex flex-col gap-2 rounded-xl border p-4">
            <h3 className="flex items-center gap-2 font-semibold"><AlertTriangle className="size-4 text-status-missing" aria-hidden="true" />
              What is missing</h3>
            {s.missing_information.length === 0 ? <p className="text-sm text-muted-foreground">Nothing missing: every result had
              a usable printed range, and the date and laboratory are recorded.</p> : (
              <ul className="flex list-disc flex-col gap-1 pl-4 text-sm">{s.missing_information.map((m, i) => <li key={i}>{m.text}</li>)}</ul>
            )}
          </div>
          <div className="flex flex-col gap-2 rounded-xl border p-4">
            <h3 className="flex items-center gap-2 font-semibold"><MessageSquareText className="size-4 text-primary" aria-hidden="true" />
              Points to discuss with your doctor</h3>
            {s.discussion_points.length === 0 ? <p className="text-sm text-muted-foreground">You may still want to go through
              this report with your doctor.</p> : (
              <ul className="flex list-disc flex-col gap-1 pl-4 text-sm">{s.discussion_points.map((d) => <li key={d.observation_id + d.kind}>{d.text}</li>)}</ul>
            )}
          </div>
        </div>
        <p className="rounded-xl bg-muted/50 p-3 text-xs text-muted-foreground">{s.notice} {s.method}</p>
      </section>

      <MedicalInfographic />

      <Section id="results" title="Every result, explained" description="What each test measures, what your recorded value
        means against the printed range, and what to discuss with your doctor.">
        <div className="grid gap-4 xl:grid-cols-2">
          {s.observations.map((o) => <div key={o.observation_id} id={`bm-${o.observation_id}`} className="scroll-mt-20">
            <BiomarkerEducationCard o={o} card={cardById.get(o.observation_id)} discuss={discuss.get(o.observation_id)} /></div>)}
        </div>
      </Section>
    </div>
  )
}

function ConfirmedReport({ report }: { report: LabReport }) {
  const summary = useQuery({ queryKey: ["lab-summary", report.id],
    queryFn: () => api<ReportSummary>("GET", `/labs/reports/${report.id}/summary`) })
  const cards = useQuery({ queryKey: ["lab-cards", report.id],
    queryFn: () => api<{ cards: ResultCard[] }>("GET", `/labs/reports/${report.id}/cards`) })
  if (summary.isLoading) return <Skeleton className="h-96" />
  if (summary.isError) return <ErrorState error={summary.error} what="The report summary" />
  return <UnderstandReport s={summary.data!} cards={cards.data?.cards} />
}

export type Processing = { job_status: string; attempt: number; max_attempts: number; cancel_requested: boolean
  can_cancel: boolean; can_retry: boolean } | null

/** Phase 21B: cancel a report that is still being read, or try again after a failure that can be transient. */
function ProcessingControls({ id, status, onChanged }: { id: string; status: string; onChanged: () => void }) {
  const st = useQuery({ queryKey: ["lab-report-status", id, status],
    queryFn: () => api<{ processing: Processing }>("GET", `/labs/reports/${id}/status`) })
  const cancel = useMutation({ mutationFn: () => api("POST", `/labs/reports/${id}/cancel`, {}),
    onSuccess: () => { st.refetch(); onChanged() } })
  const retry = useMutation({ mutationFn: () => api("POST", `/labs/reports/${id}/retry`, {}),
    onSuccess: () => { st.refetch(); onChanged() } })
  const p = st.data?.processing
  if (!p) return null
  const err = (cancel.error || retry.error) as Error | null
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {p.attempt > 1 && <span className="text-muted-foreground">Attempt {p.attempt} of {p.max_attempts}</span>}
      {p.cancel_requested && <span role="status">Stopping… nothing read so far will be kept.</span>}
      {p.can_cancel && !p.cancel_requested &&
        <Button variant="outline" className="min-h-11" onClick={() => cancel.mutate()} disabled={cancel.isPending}>
          Stop reading</Button>}
      {p.can_retry && <Button className="min-h-11" onClick={() => retry.mutate()} disabled={retry.isPending}>
        Try again</Button>}
      {err && <p role="alert" className="text-status-critical">{err.message}</p>}
    </div>
  )
}

function ReportView({ id, onDeleted, onChanged }: { id: string; onDeleted: () => void; onChanged: () => void }) {
  const r = useQuery({ queryKey: ["lab-report", id], queryFn: () => api<{ report: LabReport }>("GET", `/labs/reports/${id}`),
    refetchInterval: (q) => (["uploaded", "processing"].includes(q.state.data?.report.status ?? "") ? 2000 : false) })
  const [ask, setAsk] = React.useState(false)
  const del = useMutation({ mutationFn: () => api("DELETE", `/labs/reports/${id}`), onSuccess: () => { setAsk(false); onDeleted() } })
  if (r.isLoading) return <Skeleton className="h-96" />
  if (r.isError) return <ErrorState error={r.error} what="This report" />
  const report = r.data!.report
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <h2 className="truncate text-lg font-semibold">{report.lab_name || report.original_filename || "Report"}</h2>
          <p className="text-sm text-muted-foreground">{STATUS_TEXT[report.status] ?? report.status} · uploaded {fmtDate(report.created_at, true)}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {report.status === "confirmed" && <Button asChild variant="outline" className="min-h-11">
            <a href={`/api/v1/experience/reports/${id}/export.pdf`} download><Download aria-hidden="true" />Save as PDF</a></Button>}
          <Button variant="outline" className="min-h-11 text-status-critical" onClick={() => setAsk(true)}>
            <Trash2 aria-hidden="true" />Delete report</Button></div>
      </div>
      {report.status === "failed" && <ToneNote tone="missing" title="This report could not be read">{report.error_message}</ToneNote>}
      {["uploaded", "processing"].includes(report.status) && <p role="status" className="flex items-center gap-2 text-sm">
        <Loader2 className="size-4 animate-spin" aria-hidden="true" />Reading the report…</p>}
      {["uploaded", "processing", "failed"].includes(report.status) &&
        <ProcessingControls id={id} status={report.status} onChanged={() => { r.refetch(); onChanged() }} />}
      {report.status === "review_required" && <ReviewReport report={report} onChanged={onChanged} />}
      {report.status === "confirmed" && <ConfirmedReport report={report} />}
      <Dialog open={ask} onOpenChange={setAsk}>
        <DialogContent>
          <DialogHeader><DialogTitle>Delete this report?</DialogTitle>
            <DialogDescription>The file, its results and everything calculated from them are deleted. This cannot be
              undone.</DialogDescription></DialogHeader>
          {del.isError && <p role="alert" className="text-sm text-status-critical">{(del.error as Error).message}</p>}
          <DialogFooter>
            <Button variant="outline" className="min-h-11" onClick={() => setAsk(false)}>Keep it</Button>
            <Button variant="destructive" className="min-h-11" onClick={() => del.mutate()} disabled={del.isPending}>Delete</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function Reports() {
  const qc = useQueryClient()
  const [current, setCurrent] = useReportParam()
  const reports = useQuery({ queryKey: ["lab-reports"], queryFn: () => api<{ reports: LabReport[] }>("GET", "/labs/reports") })
  const list = reports.data?.reports ?? []
  React.useEffect(() => {
    if (!current && list.length) setCurrent((list.find((r) => r.status === "review_required") ?? list[0]).id)
  }, [current, list, setCurrent])
  const refresh = () => qc.invalidateQueries()
  return (
    <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
      <div className="flex min-w-0 flex-col gap-4">
        <UploadPanel onUploaded={(r) => { refresh(); setCurrent(r.id) }} />
        <Section title="Your reports">
          {reports.isLoading ? <Skeleton className="h-32" /> : reports.isError ? <ErrorState error={reports.error} what="Your reports" />
            : <ReportList reports={list} current={current} onOpen={setCurrent} />}
        </Section>
      </div>
      <div className="min-w-0">
        {current ? <ReportView key={current} id={current} onDeleted={() => { setCurrent(null); refresh() }} onChanged={refresh} />
          : !reports.isLoading && <EmptyState icon={FileText} title="No reports yet">Upload a PDF of a laboratory report. You
            will check each value before anything is saved.</EmptyState>}
      </div>
    </div>
  )
}

export function LabsPage({ user }: { user: User }) {
  return (
    <AppShell current="labs" title="My Reports" user={user}>
      <Page wide>
        <PageHeader title="My Reports" description="Upload a laboratory report, check what was read, and see your
          confirmed results explained against the range your laboratory printed. PreventVital does not diagnose." />
        <ConsentGate need={["health_data_storage", "lab_report_processing"]} what="lab reports"><Reports /></ConsentGate>
      </Page>
    </AppShell>
  )
}
