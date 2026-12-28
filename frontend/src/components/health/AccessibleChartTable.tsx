// Every chart ships with the same numbers as a table (Phase 12, §21). In Detailed view the table is open by default.
import * as React from "react"
import { Table2 } from "lucide-react"
import { useTexts } from "@/i18n/page"
import { chartTable } from "@/i18n/pages/chartTable"
import { usePrefs } from "@/lib/prefs"
import { cn } from "@/lib/utils"

export interface ChartTableProps {
  caption: string; columns: string[]; rows: React.ReactNode[][]; children?: React.ReactNode; summary: string
  className?: string; note?: React.ReactNode
}

let n = 0
export function AccessibleChartTable({ caption, columns, rows, children, summary, className, note }: ChartTableProps) {
  const { t } = useTexts(chartTable)
  const { view } = usePrefs()
  const [open, setOpen] = React.useState(view === "detailed")
  const id = React.useMemo(() => `chart-table-${++n}`, [])
  React.useEffect(() => setOpen(view === "detailed"), [view])
  return (
    <figure className={cn("flex min-w-0 flex-col gap-2", className)}>
      {children && <div role="img" aria-label={summary}>{children}</div>}
      <figcaption className="text-sm text-muted-foreground">{summary}{note ? <> {note}</> : null}</figcaption>
      <div>
        <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)}
          className="inline-flex min-h-11 items-center gap-1.5 rounded-md text-sm font-medium text-primary
            hover:underline">
          <Table2 className="size-4" aria-hidden="true" />{open ? t("hide") : t("show")}
        </button>
        <div id={id} hidden={!open} className="mt-1 overflow-x-auto rounded-lg border" tabIndex={0} role="region" aria-label={caption}>
          <table className="w-full min-w-max text-left text-sm">
            <caption className="sr-only">{caption}</caption>
            <thead className="bg-muted/60 text-xs text-muted-foreground">
              <tr>{columns.map((c) => <th key={c} scope="col" className="px-3 py-2 font-semibold">{c}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i} className="border-t">
                  {r.map((c, j) => j === 0
                    ? <th key={j} scope="row" className="px-3 py-2 font-medium">{c}</th>
                    : <td key={j} className="px-3 py-2 tabular-nums">{c}</td>)}
                </tr>
              ))}
              {rows.length === 0 && (
                <tr><td colSpan={columns.length} className="px-3 py-3 text-muted-foreground">{t("empty")}</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </figure>
  )
}
