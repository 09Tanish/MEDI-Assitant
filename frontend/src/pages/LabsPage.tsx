// My Reports (Phase 12, §12/§18): upload, review and correct, confirm, delete, and "Understand Your Report in
// 2 Minutes" for confirmed reports. The upload, extraction, correction and confirmation workflow is unchanged: the
// same API endpoints as the earlier page. Photo (camera) extraction stays disabled unless the
// server enables it, and production never does.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  AlertTriangle, CheckCircle2, ClipboardList, Clock, FileText, FileUp, Loader2, ListChecks, MessageSquareText,
  Trash2, Download, XCircle,
} from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { ConsentGate, EmptyState, ErrorState, Page, PageHeader, Panel, Section } from "@/components/page"
import { Locked } from "@/components/health"
import { MedicalGlossaryTooltip } from "@/components/health/MedicalGlossaryTooltip"
import { MedicalInfographic } from "@/components/health/MedicalInfographic"
import { ReportDistributionDonut } from "@/components/health/ReportDistributionDonut"
import { ReportSummaryCards } from "@/components/health/ReportSummaryCards"
import { StatusBadge, ToneNote, fmtDate, fmtDelta, fmtValue } from "@/components/health/status"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { CheckReport } from "@/components/labs/CheckReport"
import { ResultsByTopic } from "@/components/labs/ResultsByTopic"
import { api, ApiError } from "@/lib/api"
import type { LabReport, ReportSummary, ResultCard } from "@/lib/health"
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
        : d.notices.includes("duplicate_upload") ? { tone: "info", text: "You uploaded this file before. Both copies are kept; the same results are counted once." } : null)
      onUploaded(d.report, d.notices)
    },
    onError: (e) => setMsg({ tone: "error", text: (e as Error).message }) })
  return (
    <Panel className="flex flex-col gap-3 bg-brand-lavender">
      <div className="flex items-center gap-3">
        <span className="flex size-10 items-center justify-center rounded-xl bg-card text-primary">
          <FileUp className="size-5" aria-hidden="true" /></span>
        <div><h2 className="font-semibold">Upload a lab report</h2>
          <p className="text-sm text-muted-foreground">Read on this server. <strong className="font-semibold text-foreground">You
            check every value first</strong>, before it is saved.</p></div>
      </div>
      <form className="flex flex-col gap-2" onSubmit={(e) => { e.preventDefault()
        const f = ref.current?.files?.[0]
        if (f) up.mutate(f) }}>
        <Label htmlFor="lab-file" className="sr-only">Report file</Label>
        <Input id="lab-file" ref={ref} type="file" required className="min-h-11 bg-card"
          accept={photos ? ".pdf,.jpg,.jpeg,.png,.heic,application/pdf,image/jpeg,image/png,image/heic"
            : ".pdf,.png,application/pdf,image/png"} />
        <p className="text-sm text-muted-foreground">{photos ? "PDF, JPG, PNG or HEIC, up to 20 MB."
          : "PDF or PNG, up to 20 MB."}</p>
        <Button type="submit" className="min-h-11" disabled={up.isPending}>
          {up.isPending ? <><Loader2 className="animate-spin" aria-hidden="true" />Reading the report…</> : "Upload and read"}
        </Button>
      </form>
      {msg && <p role={msg.tone === "error" ? "alert" : "status"} className={cn("text-sm", msg.tone === "error"
        ? "text-status-critical" : "text-muted-foreground")}>{msg.text}</p>}
      {!photos && <Locked as="h3" name="Reading photos of reports" reason="Photos (JPG, HEIC) are not read reliably
        enough yet. Ask your laboratory for the PDF." />}
    </Panel>
  )
}

/** Which of several uploads of one file counts. Nothing is deleted. */
function sameFileText(r: LabReport, all: LabReport[]): string | null {
  if (!r.same_file) return null
  const counted = all.find((x) => x.id === r.same_file!.counted_report_id)
  return `This file was uploaded ${r.same_file.copies} times. The same results are counted once, from ` +
    (r.same_file.counted_report_id === r.id ? "this copy." : `the copy uploaded ${fmtDate(counted?.created_at, true)}.`)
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
                {r.same_file && <span className="block text-sm">{r.same_file.counted_report_id === r.id
                  ? "Same file uploaded again elsewhere: this copy counts" : "Same file again: counted once, not from this copy"}</span>}
              </span>
              <Badge variant="outline" className="shrink-0">{STATUS_TEXT[r.status] ?? r.status}</Badge>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

// ---------------------------------------------------------------- "Understand Your Report in 2 Minutes"
export function UnderstandReport({ s, cards, report }: { s: ReportSummary; cards?: ResultCard[]; report: LabReport }) {
  const byId = new Map(s.observations.map((o) => [o.observation_id, o]))
  const outside = s.outside_range.map((id) => byId.get(id)!).filter(Boolean)
  const changes = s.observations.filter((o) => o.previous_compatible?.status === "available" && o.previous_compatible.change)
  const critical = s.lab_critical.map((id) => byId.get(id)!).filter(Boolean)
  return (
    <div className="flex flex-col gap-6">
      {critical.length > 0 && (
        <ToneNote tone="critical" role="alert" title={`The laboratory marked ${critical.length} result${critical.length > 1
          ? "s" : ""} as critical`}>
          {critical.map((o) => o.name).join(", ")}. Contact your doctor or the laboratory promptly. If you feel unwell,
          call <a className="font-semibold underline" href="tel:112">112</a>.</ToneNote>
      )}
      <ResultsByTopic s={s} cards={cards} report={report} />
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
            <p className="text-sm text-muted-foreground"><MedicalGlossaryTooltip id="numerical_change">Arithmetic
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
        <p className="rounded-xl bg-muted/50 p-3 text-sm text-muted-foreground">{s.notice} {s.method}</p>
      </section>

      <MedicalInfographic />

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
  return <UnderstandReport s={summary.data!} cards={cards.data?.cards} report={report} />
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

function ReportView({ id, reports, onDeleted, onChanged }: { id: string; reports: LabReport[]; onDeleted: () => void
  onChanged: () => void }) {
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
      {report.same_file && <p className="rounded-lg border p-3 text-sm">{sameFileText(report, reports)} No copy is deleted.</p>}
      {report.status === "failed" && <ToneNote tone="missing" title="This report could not be read">{report.error_message}</ToneNote>}
      {["uploaded", "processing"].includes(report.status) && <p role="status" className="flex items-center gap-2 text-sm">
        <Loader2 className="size-4 animate-spin" aria-hidden="true" />Reading the report…</p>}
      {["uploaded", "processing", "failed"].includes(report.status) &&
        <ProcessingControls id={id} status={report.status} onChanged={() => { r.refetch(); onChanged() }} />}
      {report.status === "review_required" && <CheckReport report={report} onChanged={onChanged} />}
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
        {current ? <ReportView key={current} id={current} reports={list} onDeleted={() => { setCurrent(null); refresh() }} onChanged={refresh} />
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
