// Phase 21 (OCR-13/OCR-14): side-by-side verification of extracted results against the original report.
//
// The page image and the region crop come from authorised, no-store API routes (the owner's own encrypted file,
// rendered on the server); nothing here is cached or given a public URL. Highlights are drawn from the provenance
// boxes, which are in the ORIGINAL document's coordinates, as percentages of the page size, so they scale with the
// image. Uncertain fields are marked with an icon AND text (never colour alone). Verifying a field is an explicit
// action per field; nothing is preselected, and confirmation of the whole report stays a separate step.
import * as React from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { AlertTriangle, Camera, CheckCircle2, Eye, FileWarning, ScanSearch } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"
import type { DocumentAnalysis, Provenance, ReviewObservation, VerifiableField } from "@/lib/health"
import { cn } from "@/lib/utils"

export const FIELD_LABEL: Record<VerifiableField, string> = {
  test: "Test name", value: "Value", unit: "Unit", reference_range: "Printed range", row: "Row belongs together",
}
const CELL_OF_FIELD: Record<VerifiableField, string[]> = {
  test: ["name"], value: ["result"], unit: ["unit"], reference_range: ["range"], row: ["name", "result", "unit", "range"],
}

/** Highlighted fields not yet corrected or verified. */
export function openFields(o: ReviewObservation): VerifiableField[] {
  return o.unsure_fields ?? o.provenance?.open_uncertain_fields ?? []
}
/** The result was marked unsure at some point (also once it has been checked), so it stays at the top of the list. */
export function wasUnsure(o: ReviewObservation): boolean {
  return openFields(o).length > 0 || o.blocking_warnings.length > 0 || (o.provenance?.uncertain_fields.length ?? 0) > 0
    || (o.corrections.verified_fields?.length ?? 0) > 0
}
export const isOpen = (o: ReviewObservation) => openFields(o).length > 0 || o.blocking_warnings.length > 0

/** Of the included unsure results, how many are checked. The server refuses to save while one is open. */
export function verificationProgress(obs: ReviewObservation[], excluded: Set<string>) {
  const unsure = obs.filter((o) => !excluded.has(o.id) && o.status !== "rejected" && wasUnsure(o))
  const open = unsure.filter(isOpen)
  return { total: unsure.length, open: open.length, done: unsure.length - open.length }
}

function pct(v: number, of: number) { return `${Math.max(0, Math.min(100, (v / of) * 100))}%` }

function Box({ bbox, size, tone, label }: { bbox: number[]; size: number[]; tone: "row" | "field"; label: string }) {
  const [x0, y0, x1, y1] = bbox
  return (
    <span aria-hidden="true" title={label} data-testid={`hl-${tone}`}
      className={cn("pointer-events-none absolute rounded-sm",
        tone === "row" ? "border-2 border-primary/70 bg-primary/5" : "border-2 border-status-outside bg-status-outside/10")}
      style={{ left: pct(x0, size[0]), top: pct(y0, size[1]), width: pct(x1 - x0, size[0]), height: pct(y1 - y0, size[1]) }} />
  )
}

/** The page the selected result came from, with the row and its uncertain cells highlighted. */
export function SourcePage({ reportId, o }: { reportId: string; o: ReviewObservation | null }) {
  const p: Provenance | null | undefined = o?.provenance
  const [failed, setFailed] = React.useState(false)
  const page = p?.page ?? o?.source_page ?? 1
  React.useEffect(() => setFailed(false), [reportId, page])
  if (!o) return <p className="text-sm text-muted-foreground">Select a result to see where it was read from.</p>
  const size = p?.page_size && p.page_size.length === 2 ? p.page_size : null
  const open = openFields(o)
  return (
    <figure className="flex flex-col gap-2">
      <figcaption className="text-sm">
        <span className="font-medium">Page {page}</span>
        <span className="text-muted-foreground">: the outlined row is where “{o.raw.printed_name}” was read
          {open.length > 0 ? "; fields to check are outlined in orange" : ""}.</span>
      </figcaption>
      {failed ? <p role="alert" className="text-sm text-status-critical">The page preview could not be shown.</p> : (
        <div className="relative overflow-hidden rounded-lg border bg-white">
          <img src={`/api/v1/labs/reports/${reportId}/pages/${page}/image`} alt={`Page ${page} of your report`}
            className="block h-auto w-full" onError={() => setFailed(true)} />
          {size && p?.bbox && p.bbox.length === 4 && <Box bbox={p.bbox} size={size} tone="row" label="Row" />}
          {size && open.flatMap((f) => CELL_OF_FIELD[f]).filter((c, i, a) => a.indexOf(c) === i).map((c) => {
            const b = p?.cells?.[c]?.bbox
            return b && b.length === 4 ? <Box key={c} bbox={b} size={size} tone="field" label={c} /> : null
          })}
        </div>
      )}
      {!size && <p className="text-sm text-muted-foreground">No position was recorded for this result (it was read
        before source highlighting existed); compare it with the whole page.</p>}
    </figure>
  )
}

/** One region outlined on its page, for a line that belongs to no result. */
export function PageRegion({ reportId, page, size, bbox, label }: { reportId: string; page: number; size: number[]
  bbox: number[]; label: string }) {
  const [failed, setFailed] = React.useState(false)
  if (failed) return <p role="alert" className="text-sm text-status-critical">The page preview could not be shown.</p>
  return (
    <div className="relative overflow-hidden rounded-lg border bg-white">
      <img src={`/api/v1/labs/reports/${reportId}/pages/${page}/image`} alt={`Page ${page} of your report, with this line outlined`}
        className="block h-auto w-full" onError={() => setFailed(true)} />
      <Box bbox={bbox} size={size} tone="field" label={label} />
    </div>
  )
}

/** Close-up of the region a result was read from. */
export function SourceRegion({ reportId, o }: { reportId: string; o: ReviewObservation }) {
  const [failed, setFailed] = React.useState(false)
  if (!o.provenance?.bbox || failed) return null
  return (
    <img src={`/api/v1/labs/reports/${reportId}/observations/${o.id}/source`} onError={() => setFailed(true)}
      alt={`Close-up of the report where ${o.raw.printed_name} was read`}
      className="max-h-28 w-full rounded border bg-white object-contain" />
  )
}

function fieldValue(o: ReviewObservation, f: VerifiableField): { read: string; current: string; corrected: boolean } {
  const map: Record<string, ["printed_name" | "value" | "unit" | "reference_range" | "", string | null]> = {
    test: ["printed_name", o.raw.printed_name], value: ["value", o.raw.value_text], unit: ["unit", o.raw.unit_text],
    reference_range: ["reference_range", o.raw.reference_range_text], row: ["", o.raw.source_text],
  }
  const [key, read] = map[f]
  const corrected = !!key && key in o.corrections
  return { read: read ?? "—", current: (corrected ? o.corrections[key] : read) ?? "—", corrected }
}

/** Per-field check list for one result: what was read, what is current, and an explicit "matches" action. */
export function VerifyFields({ reportId, o, editable, onCorrect }: { reportId: string; o: ReviewObservation
  editable: boolean; onCorrect: () => void }) {
  const qc = useQueryClient()
  const open = openFields(o)
  const verified = new Set<VerifiableField>([...(o.provenance?.verified_fields ?? []),
    ...((o.corrections.verified_fields ?? []) as VerifiableField[])])
  const verify = useMutation({
    mutationFn: (f: VerifiableField) => api("PATCH", `/labs/reports/${reportId}/observations/${o.id}`,
      { verified_fields: [f] }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["lab-obs", reportId] }); qc.invalidateQueries({ queryKey: ["lab-report", reportId] }) },
  })
  const fields: VerifiableField[] = [...new Set<VerifiableField>([...(o.provenance?.uncertain_fields ?? []), ...open,
    ...verified])]
  if (!fields.length) return null
  return (
    <div className="@container flex flex-col gap-2" data-testid="verify-fields">
      <SourceRegion reportId={reportId} o={o} />
      <ul className="flex flex-col gap-2" aria-label={`Fields to check for ${o.raw.printed_name}`}>
        {fields.map((f) => {
          const v = fieldValue(o, f)
          const isOpen = open.includes(f)
          return (
            <li key={f} className={cn("flex flex-col gap-2 rounded-lg border p-2 @md:flex-row @md:items-center",
              isOpen ? "border-status-outside" : "border-border")}>
              <div className="min-w-0 flex-1 text-sm">
                <span className="flex items-center gap-1 font-medium">
                  {isOpen ? <AlertTriangle className="size-4 text-status-outside" aria-hidden="true" />
                    : <CheckCircle2 className="size-4 text-primary" aria-hidden="true" />}
                  {FIELD_LABEL[f]}
                  <span className="sr-only">{isOpen ? ": must be checked before confirming" : ": checked"}</span>
                  {isOpen ? <Badge variant="outline">Must check</Badge>
                    : <Badge variant="secondary">{v.corrected ? "Corrected" : "Matches report"}</Badge>}
                </span>
                <span className="block break-words font-mono text-xs">Read as: {v.read}</span>
                {v.corrected && <span className="block break-words font-mono text-xs">Your correction: {v.current}</span>}
              </div>
              {isOpen && editable && (
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" className="min-h-11" disabled={verify.isPending}
                    onClick={() => verify.mutate(f)} aria-label={`Matches report: ${FIELD_LABEL[f]}`}>
                    <Eye aria-hidden="true" />Matches report</Button>
                  {f !== "row" && <Button size="sm" variant="outline" className="min-h-11" onClick={onCorrect}
                    aria-label={`Correct ${FIELD_LABEL[f]}`}>Correct</Button>}
                </div>
              )}
            </li>
          )
        })}
      </ul>
      {verify.isError && <p role="alert" className="text-sm text-status-critical">{(verify.error as Error).message}</p>}
    </div>
  )
}

const CLASS_LABEL: Record<string, string> = {
  native_text_pdf: "PDF with a text layer", image_only_pdf: "Scanned PDF", mixed_pdf: "PDF with text and scanned pages",
  multi_page_report: "Multi-page report", mobile_photograph: "Phone photo", screenshot: "Screenshot",
  scanned_image: "Scanned image",
}

/** What was found out about the file: kind, per-page photo quality, page problems. */
export function DocumentFindings({ doc }: { doc: DocumentAnalysis | null | undefined }) {
  if (!doc) return null
  const messages = doc.pages.flatMap((p) => p.quality_messages.map((m) => ({ page: p.page, m })))
  const retake = doc.pages.some((p) => p.retake_recommended)
  return (
    <div className="flex flex-col gap-2 text-sm" data-testid="document-findings">
      <p className="flex flex-wrap items-center gap-2">
        <ScanSearch className="size-4" aria-hidden="true" />
        <span>Read as: <span className="font-medium">{CLASS_LABEL[doc.class ?? ""] ?? "Document"}</span></span>
        {doc.pages.some((p) => p.route === "ocr") && <Badge variant="outline">Text recognised from an image</Badge>}
      </p>
      {messages.length > 0 && (
        <ul className="flex flex-col gap-1" aria-label="Photo quality">
          {messages.map(({ page, m }) => (
            <li key={`${page}-${m}`} className="flex items-start gap-2">
              <Camera className="mt-0.5 size-4 shrink-0 text-status-outside" aria-hidden="true" />
              <span>{doc.pages.length > 1 ? `Page ${page}: ` : ""}{m}</span>
            </li>))}
        </ul>
      )}
      {retake && <p className="font-medium">If you can, take the photo again or upload the original PDF: values may be misread.</p>}
      {doc.quarantined_pages.length > 0 && (
        <p className="flex items-start gap-2"><FileWarning className="mt-0.5 size-4 shrink-0 text-status-outside" aria-hidden="true" />
          Page{doc.quarantined_pages.length > 1 ? "s" : ""} {doc.quarantined_pages.join(", ")} may belong to a different
          patient or report. Results from {doc.quarantined_pages.length > 1 ? "them" : "it"} were set aside until you check them.</p>
      )}
    </div>
  )
}
