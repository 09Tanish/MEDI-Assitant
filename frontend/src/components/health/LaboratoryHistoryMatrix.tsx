// Tests (rows) by sample date (columns): values exactly as confirmed, with the laboratory's own printed flag.
// No colour is applied here: comparison status lives on each report's page, against that report's printed range.
import type { ConfirmedObservation } from "@/lib/health"
import { fmtDate, fmtValue } from "./status"

export function LaboratoryHistoryMatrix({ observations: all }: { observations: ConfirmedObservation[] }) {
  // UX-03: the same file uploaded again is not a second measurement. The server says which copy counts.
  const observations = all.filter((o) => o.counted !== false)
  const repeats = all.length - observations.length
  const dates = [...new Set(observations.map((o) => o.sample_date ?? ""))].sort().reverse()
  const tests = [...new Map(observations.map((o) => [o.test_id ?? o.test_name, o.test_name])).entries()]
    .sort((a, b) => a[1].localeCompare(b[1]))
  const cell = (key: string, d: string) => observations.filter((o) => (o.test_id ?? o.test_name) === key &&
    (o.sample_date ?? "") === d)
  if (observations.length === 0) return <p className="text-sm text-muted-foreground">No confirmed results yet.</p>
  return (
    <div className="flex min-w-0 flex-col gap-2">
    {repeats > 0 && <p className="text-sm">{repeats} {repeats === 1 ? "value from a repeated upload of the same file is" :
      "values from repeated uploads of the same file are"} counted once and not shown again. Nothing was deleted.</p>}
    <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label="Laboratory history table">
      <table className="w-full min-w-max text-sm">
        <caption className="sr-only">Confirmed laboratory values by test and sample date, newest first. Flags are the
          laboratory's own printed flags.</caption>
        <thead className="bg-muted/60 text-xs text-muted-foreground">
          <tr><th scope="col" className="sticky left-0 bg-muted px-3 py-2 text-left font-semibold">Test</th>
            {dates.map((d) => <th key={d} scope="col" className="px-3 py-2 text-left font-semibold">{d ? fmtDate(d) : "No date"}</th>)}</tr>
        </thead>
        <tbody>
          {tests.map(([key, name]) => (
            <tr key={key} className="border-t">
              <th scope="row" className="sticky left-0 bg-card px-3 py-2 text-left font-medium">{name}</th>
              {dates.map((d) => {
                const os = cell(key, d)
                return (
                  <td key={d} className="px-3 py-2 align-top tabular-nums">
                    {os.length === 0 ? <span className="text-muted-foreground" aria-label="not tested">—</span> : os.map((o) => (
                      <div key={o.observation_id}>{fmtValue(o.value, o.comparator, o.unit)}
                        {o.printed_flag_text && <span className="ml-1 rounded border px-1 text-xs"
                          aria-label={`laboratory flag ${o.printed_flag_text}`}>{o.printed_flag_text}</span>}</div>
                    ))}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
    </div>
  )
}
