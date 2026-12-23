// Two confirmed reports side by side (Phase 22, UX-05). The server decides which pairs are comparable.
import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { FileText } from "lucide-react"
import { EmptyState, ErrorState, Panel } from "@/components/page"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { Bucket, LabReport } from "@/lib/health"
import { StatusBadge, ToneNote, excludedText, fmtDate, fmtDelta, fmtValue } from "./status"

interface Side { observation_id: string; value: string | null; comparator: string | null; unit: string | null
  reported_range: string | null; printed_flag_text: string | null; lab_critical: boolean; comparison: Bucket }
export interface Comparison {
  first: { id: string; lab_name: string | null; sample_date: string | null }
  second: { id: string; lab_name: string | null; sample_date: string | null }
  rows: { key: string; name: string; first: Side | null; second: Side | null; not_compared_reason: string | null
    ranges_differ: boolean; change: { delta: string; unit: string; percent: { value: string | null; reason: string | null } } | null }[]
  compared: number; total: number; notice: string
  lab_critical: { report_id: string; name: string; value: string | null; unit: string | null; sample_date: string | null }[]
}
const WHY: Record<string, string> = {
  only_in_one_report: "Only in one of the two reports", repeated_in_report: "Listed more than once in a report",
  test_not_in_catalogue: "This test is not in our list, so results are not matched",
}

function Cell({ s }: { s: Side | null }) {
  if (!s) return <span className="text-muted-foreground">Not in this report</span>
  return (
    <div className="flex flex-col gap-1">
      <span className="font-medium tabular-nums">{fmtValue(s.value, s.comparator, s.unit)}</span>
      <span className="text-xs text-muted-foreground">Printed range: {s.reported_range ?? "none"}
        {s.printed_flag_text ? ` · lab flag ${s.printed_flag_text}` : ""}</span>
      <span><StatusBadge bucket={s.comparison} critical={s.lab_critical} short /></span>
    </div>
  )
}

export function ComparisonTable({ d }: { d: Comparison }) {
  return (
    <div className="flex flex-col gap-3">
      {d.lab_critical.length > 0 && <ToneNote tone="critical" role="alert" title="The laboratory marked a result as critical">
        {d.lab_critical.map((c) => `${c.name} ${c.value ?? ""} ${c.unit ?? ""} (${fmtDate(c.sample_date)})`).join("; ")}. Contact your
        doctor or the laboratory promptly. If you feel unwell, call 112.</ToneNote>}
      <p className="text-sm">{d.compared} of {d.total} tests can be compared.</p>
      <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label="Report comparison">
        <table className="w-full min-w-[44rem] text-left text-sm">
          <caption className="sr-only">Two reports side by side, earlier report first</caption>
          <thead className="bg-muted/60 text-xs text-muted-foreground"><tr>
            <th scope="col" className="px-3 py-2">Test</th>
            {[d.first, d.second].map((r) => <th key={r.id} scope="col" className="px-3 py-2">{fmtDate(r.sample_date)}<br />
              <span className="font-normal">{r.lab_name ?? "Laboratory not recorded"}</span></th>)}
            <th scope="col" className="px-3 py-2">Numerical change</th></tr></thead>
          <tbody>{d.rows.map((r) => (
            <tr key={r.key} className="border-t align-top"><th scope="row" className="px-3 py-2 font-medium">{r.name}</th>
              <td className="px-3 py-2"><Cell s={r.first} /></td><td className="px-3 py-2"><Cell s={r.second} /></td>
              <td className="px-3 py-2">{r.change ? <>
                <span className="font-medium tabular-nums">{fmtDelta(r.change.delta, r.change.unit)}</span>
                {r.change.percent.value && <span className="block tabular-nums">{fmtDelta(r.change.percent.value)}%</span>}
                {r.ranges_differ && <span className="block text-xs text-muted-foreground">The two reports printed different ranges.</span>}
              </> : <span className="text-muted-foreground">{WHY[r.not_compared_reason ?? ""] ?? excludedText(r.not_compared_reason)}</span>}</td></tr>))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted-foreground">{d.notice}</p>
    </div>
  )
}

const sel = "min-h-11 w-full rounded-md border border-input bg-transparent px-3 text-sm"
export function ReportCompare() {
  const list = useQuery({ queryKey: ["lab-reports"], queryFn: () => api<{ reports: LabReport[] }>("GET", "/labs/reports") })
  const reports = (list.data?.reports ?? []).filter((r) => r.status === "confirmed")
    .sort((a, b) => (b.sample_date ?? "").localeCompare(a.sample_date ?? ""))
  const [pick, setPick] = React.useState<{ a?: string; b?: string }>({})
  const b = pick.b ?? reports[0]?.id, a = pick.a ?? reports[1]?.id
  const q = useQuery({ queryKey: ["report-compare", a, b], enabled: !!a && !!b && a !== b,
    queryFn: ({ signal }) => api<Comparison>("GET", `/experience/reports/compare?first=${a}&second=${b}`, undefined, signal) })
  if (list.isLoading) return <Skeleton className="h-64" />
  if (list.isError) return <ErrorState error={list.error} what="Your reports" />
  if (reports.length < 2) return <EmptyState icon={FileText} title="Two confirmed reports are needed">Confirm at least two reports to
    see them side by side.</EmptyState>
  const name = (r: LabReport) => `${fmtDate(r.sample_date)}, ${r.lab_name ?? r.original_filename ?? "report"}`
  return (
    <Panel className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2">
        {([["a", "First report", a], ["b", "Second report", b]] as const).map(([k, label, v]) => (
          <div key={k} className="grid gap-1"><label htmlFor={`cmp-${k}`} className="text-sm font-medium">{label}</label>
            <select id={`cmp-${k}`} className={sel} value={v} onChange={(e) => setPick((p) => ({ ...p, [k]: e.target.value }))}>
              {reports.map((r) => <option key={r.id} value={r.id}>{name(r)}</option>)}</select></div>))}
      </div>
      {a === b ? <p role="status" className="text-sm">Choose two different reports.</p>
        : q.isLoading ? <Skeleton className="h-64" /> : q.isError ? <ErrorState error={q.error} what="The comparison" />
        : q.data && <ComparisonTable d={q.data} />}
    </Panel>
  )
}
