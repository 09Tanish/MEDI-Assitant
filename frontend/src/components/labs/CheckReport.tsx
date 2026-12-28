// Checking a report before it is saved (UX-03; the workflow of Phase 12 and 21): unsure results first, each beside its
// line of the page, with a count of how many are checked. Correct, set aside or add a missed line; the value as read is
// always kept. There is no saving while an unsure value is open, and the server refuses it too.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { AlertTriangle, CheckCircle2, Eye, Pencil } from "lucide-react"
import { ErrorState, Panel } from "@/components/page"
import { ToneNote, fmtValue } from "@/components/health/status"
import { DocumentFindings, SourcePage, VerifyFields, isOpen, verificationProgress, wasUnsure } from "@/components/labs/SourceVerification"
import { UnreadLines } from "@/components/labs/UnreadLines"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { api, ApiError } from "@/lib/api"
import type { LabReport, ReviewObservation } from "@/lib/health"
import { cn } from "@/lib/utils"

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
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["lab-obs", reportId] })
      qc.invalidateQueries({ queryKey: ["lab-report", reportId] }); onClose() },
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

export function CheckReport({ report, onChanged }: { report: LabReport; onChanged: () => void }) {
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
  // Unsure results first. Checking one does not move it, so the list does not jump under the person's hands.
  const ordered = [...list].sort((a, b) => Number(wasUnsure(b)) - Number(wasUnsure(a)))
  const shown = list.find((o) => o.id === viewing) ?? ordered.find((o) => o.provenance?.bbox) ?? null
  const hasSource = list.some((o) => o.provenance?.bbox)
  const progress = verificationProgress(list, excluded)
  const linesOpen = editable ? report.unread_lines?.open ?? 0 : 0
  const kept = list.filter((o) => !excluded.has(o.id) && o.status !== "rejected").length
  const goToNext = () => {
    const next = ordered.find((o) => !excluded.has(o.id) && o.status !== "rejected" && isOpen(o))
    const el = next && document.getElementById(`check-${next.id}`)
    if (el) { setViewing(next.id); el.focus(); el.scrollIntoView({ block: "start" }) }
  }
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
      ? "Some results still need a fix or a check (marked “Required” or “Must check”). Correct, verify or set them aside, check the lines that were not read, and enter the sample date."
      : (e as Error).message),
  })
  return (
    <div className="flex flex-col gap-4">
      <ToneNote tone="info" title="Check every value against your report">
        Values were read automatically and can be wrong. Correct anything that differs from the paper or PDF, set aside
        results you do not want saved, then save. Values the reader was unsure of come first. <a className="font-medium underline" href={`/api/v1/labs/reports/${report.id}/file`}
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
        <p className="text-sm font-medium" role="status" aria-live="polite" data-testid="verify-progress">
          {progress.total === 0 ? `No value is marked unsure. Compare all ${kept} with your report.`
            : `${progress.done} of ${progress.total} unsure results checked.`}
          {linesOpen > 0 && ` ${linesOpen} ${linesOpen === 1 ? "line that was not read needs" : "lines that were not read need"} a check below.`}</p>
        {editable && progress.open > 0 && <Button variant="outline" className="min-h-11 self-start" onClick={goToNext}>
          Go to the next unsure result</Button>}
        <ul className="flex flex-col gap-2" aria-label="Results read from the report">
          {ordered.map((o) => {
            const on = !excluded.has(o.id) && o.status !== "rejected"
            const blocking = o.blocking_warnings.length > 0
            const name = o.effective.test_name ?? o.raw.printed_name
            return (
              <li key={o.id} id={`check-${o.id}`} tabIndex={-1} aria-label={name}
                className={cn("@container flex scroll-mt-20 flex-col gap-2 rounded-xl border bg-card p-3",
                  isOpen(o) && on && "border-status-outside", !on && "border-dashed bg-muted", shown?.id === o.id && hasSource && "ring-2 ring-primary/40")}>
                <div className="flex flex-col gap-2 @2xl:flex-row @2xl:items-center">
                <div className="min-w-0 @2xl:w-56 @2xl:shrink-0">
                  <span className="block font-medium break-words">{name}</span>
                  <span className="block text-sm break-words text-muted-foreground">Printed: {o.raw.printed_name}</span>
                  {o.raw.source === "user_entered" && <Badge variant="outline" className="mt-1">Typed by you</Badge>}
                  {!on && <Badge variant="outline" className="mt-1">Set aside: not saved</Badge>}
                </div>
                <div className="grid min-w-0 flex-1 grid-cols-3 gap-2 text-sm break-words">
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
                  <Button variant="ghost" size="sm" className="min-h-11" disabled={!editable} aria-label={`${on ? "Set aside" : "Bring back"}: ${name}`}
                    onClick={() => setExcluded((x) => { const n = new Set(x); if (on) n.add(o.id); else n.delete(o.id); return n })}>
                    {on ? "Set aside" : "Bring back"}</Button>
                </div>
                </div>
                {wasUnsure(o) && o.raw.source_text && <p className="rounded-lg bg-muted p-2 font-mono text-xs break-words">
                  Line on page {o.source_page}: {o.raw.source_text}</p>}
                {o.warnings.length > 0 && <p className="text-sm text-status-outside">{o.warnings.map((w) => w.message).join(" ")}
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
      {/* No saving of the whole report while an unsure value is open; the server refuses it as well. */}
      {editable && (progress.open > 0
        ? <p className="rounded-lg border p-3 text-sm">You can save once every unsure result is checked, corrected or set
          aside ({progress.open} open).</p>
        : <Button className="h-auto min-h-11 self-start whitespace-normal" onClick={() => confirm.mutate()} disabled={confirm.isPending || !obs.data}>
          <CheckCircle2 aria-hidden="true" />Confirm and save {obs.data ? kept : ""} results</Button>)}
      <CorrectionDialog o={editing} reportId={report.id} catalogue={cat.data?.tests ?? []} onClose={() => setEditing(null)} />
    </div>
  )
}
