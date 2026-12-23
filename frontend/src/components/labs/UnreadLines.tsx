// Lines of a report that the reader did not use (audit package 3, AUD-03-001), and results typed in by hand.
//
// The server lists every line that holds something which could be a result; this component only shows them. It proposes
// no value, unit or test: the fields start empty and the person types what is printed. "Not a result" is an explicit
// action for one line or for all, and adding a missing result is always possible, also when nothing is listed.
import * as React from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { AlertTriangle, CheckCircle2, Eye, PencilLine, Plus } from "lucide-react"
import { PageRegion } from "@/components/labs/SourceVerification"
import { Panel } from "@/components/page"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api } from "@/lib/api"
import type { LabReport, UnreadLine } from "@/lib/health"
import { cn } from "@/lib/utils"

const REASON: Record<UnreadLine["reason"], string> = {
  not_read: "This line was not read as a result.",
  more_than_one_number: "This line has more numbers than were read. Check that no result is missing.",
  text_result: "This line may hold a result in words.",
}
const DECIDED: Record<string, string> = { added: "Result added", not_a_result: "Not a result" }

function useRefresh(reportId: string) {
  const qc = useQueryClient()
  return () => {
    qc.invalidateQueries({ queryKey: ["lab-obs", reportId] })
    qc.invalidateQueries({ queryKey: ["lab-report", reportId] })
  }
}

/** Type one missing result. `line` is the unread line it is typed from, or null when it was not listed. */
export function AddResultDialog({ report, line, open, onClose }: { report: LabReport; line: UnreadLine | null
  open: boolean; onClose: () => void }) {
  const refresh = useRefresh(report.id)
  const pages = report.page_count ?? 1
  const add = useMutation({
    mutationFn: (body: Record<string, unknown>) => api("POST", `/labs/reports/${report.id}/observations`, body),
    onSuccess: () => { refresh(); onClose() },
  })
  const { reset } = add
  React.useEffect(() => { if (open) reset() }, [open, line, reset])
  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose() }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Add a missing result</DialogTitle>
          <DialogDescription>Type it exactly as your report shows it. Leave the unit or the range empty if none is
            printed. The result will be marked as typed by you.</DialogDescription>
        </DialogHeader>
        {line && <p className="rounded-lg bg-muted p-2 font-mono text-xs break-words">Page {line.page}: {line.text}</p>}
        <form id="add-result" className="grid gap-3" autoComplete="off" onSubmit={(e) => {
          e.preventDefault()
          const g = (n: string) => (e.currentTarget.elements.namedItem(n) as HTMLInputElement | null)?.value.trim() ?? ""
          add.mutate({ printed_name: g("printed_name"), value: g("value"), unit: g("unit") || null,
            reference_range: g("reference_range") || null, ...(line ? { line_id: line.id } : { page: Number(g("page") || 1) }) })
        }}>
          <div className="grid gap-1"><Label htmlFor="a-name">Test name on the report</Label>
            <Input id="a-name" name="printed_name" required minLength={2} maxLength={200} className="min-h-11" /></div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-1"><Label htmlFor="a-value">Value</Label>
              <Input id="a-value" name="value" required maxLength={60} className="min-h-11" /></div>
            <div className="grid gap-1"><Label htmlFor="a-unit">Unit</Label>
              <Input id="a-unit" name="unit" maxLength={40} className="min-h-11" /></div>
          </div>
          <div className="grid gap-1"><Label htmlFor="a-range">Printed range</Label>
            <Input id="a-range" name="reference_range" maxLength={120} className="min-h-11" /></div>
          {!line && pages > 1 && <div className="grid gap-1 sm:max-w-32"><Label htmlFor="a-page">Page</Label>
            <Input id="a-page" name="page" type="number" min={1} max={pages} defaultValue={1} className="min-h-11" /></div>}
          {add.isError && <p role="alert" className="text-sm text-status-critical">{(add.error as Error).message}</p>}
        </form>
        <DialogFooter>
          <Button variant="outline" className="min-h-11" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="add-result" className="min-h-11" disabled={add.isPending}>Add result</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export function UnreadLines({ report, editable }: { report: LabReport; editable: boolean }) {
  const refresh = useRefresh(report.id)
  const u = report.unread_lines
  const [adding, setAdding] = React.useState<{ line: UnreadLine | null } | null>(null)
  const [viewing, setViewing] = React.useState<string | null>(null)
  const settle = useMutation({
    mutationFn: (body: { line_ids?: string[]; all?: boolean }) => api("POST", `/labs/reports/${report.id}/unread-lines`, body),
    onSuccess: refresh,
  })
  if (!u) return null
  const waiting = u.lines.filter((l) => !l.decision)
  const size = (page: number) => report.document?.pages.find((p) => p.page === page)?.size ?? null
  return (
    <Panel className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">Is a result missing?</h3>
        {editable && <Button variant="outline" size="sm" className="min-h-11" onClick={() => setAdding({ line: null })}>
          <Plus aria-hidden="true" />Add a missing result</Button>}
      </div>
      <p className="text-sm" role="status">
        {!u.checked ? "This report was read before missed lines were checked for. Compare it with the original yourself."
          : u.total === 0 ? "Every line with a number was read or recognised as something else. A line the reader could not see at all is not listed, so compare the number of results with your report."
          : u.open === 0 ? "All lines that were not read have been checked."
          : `${u.open} ${u.open === 1 ? "line was" : "lines were"} not read. Compare each with your report before you confirm.`}
      </p>
      {u.lines.length > 0 && (
        <ul className="flex flex-col gap-2" aria-label="Lines that were not read">{u.lines.map((l) => {
          const s = size(l.page)
          return (
            <li key={l.id} className={cn("@container flex flex-col gap-2 rounded-lg border p-3", !l.decision && "border-status-outside")}>
              <div className="flex flex-col gap-2 @xl:flex-row @xl:items-center">
                <div className="min-w-0 flex-1 text-sm">
                  <span className="flex flex-wrap items-center gap-1">
                    {l.decision ? <CheckCircle2 className="size-4 text-status-within" aria-hidden="true" />
                      : <AlertTriangle className="size-4 text-status-outside" aria-hidden="true" />}
                    <Badge variant={l.decision ? "secondary" : "outline"}>{l.decision ? DECIDED[l.decision] ?? "Checked" : "Must check"}</Badge>
                    <span className="text-xs text-muted-foreground">Page {l.page}</span></span>
                  <span className="mt-1 block font-mono text-xs break-words">{l.text}</span>
                  {!l.decision && <span className="block text-xs text-muted-foreground">{REASON[l.reason]}</span>}
                </div>
                <div className="flex flex-wrap gap-2">
                  {s && l.bbox && <Button variant="ghost" size="sm" className="min-h-11" aria-expanded={viewing === l.id}
                    aria-label={`Show on page ${l.page}: ${l.text}`}
                    onClick={() => setViewing(viewing === l.id ? null : l.id)}><Eye aria-hidden="true" />Show</Button>}
                  {editable && !l.decision && <>
                    <Button variant="outline" size="sm" className="min-h-11" aria-label={`Add the result in: ${l.text}`}
                      onClick={() => setAdding({ line: l })}><PencilLine aria-hidden="true" />Add this result</Button>
                    <Button variant="outline" size="sm" className="min-h-11" disabled={settle.isPending}
                      aria-label={`Not a result: ${l.text}`} onClick={() => settle.mutate({ line_ids: [l.id] })}>Not a result</Button></>}
                </div>
              </div>
              {viewing === l.id && s && l.bbox && <PageRegion reportId={report.id} page={l.page} size={s} bbox={l.bbox} label={l.text} />}
            </li>)
        })}</ul>
      )}
      {u.not_shown > 0 && <p className="text-sm">{u.not_shown} more lines are not listed here. Compare them with the original file.</p>}
      {u.pictures.length > 0 && <p className="text-sm text-muted-foreground">Page {[...new Set(u.pictures.map((p) => p.page))].join(", ")}{" "}
        contains a picture. Text inside pictures was not read.</p>}
      {editable && u.open > 1 && (
        <Button variant="outline" className="min-h-11 self-start" disabled={settle.isPending} onClick={() => {
          if (window.confirm(`Did you compare all ${u.open} lines with your report, and is none of them a result?`))
            settle.mutate({ all: true })
        }}>None of the {waiting.length === u.open ? "" : "remaining "}{u.open} lines is a result</Button>)}
      {settle.isError && <p role="alert" className="text-sm text-status-critical">{(settle.error as Error).message}</p>}
      <AddResultDialog report={report} line={adding?.line ?? null} open={!!adding} onClose={() => setAdding(null)} />
    </Panel>
  )
}
