// Tests (rows) by sample date (columns): values exactly as confirmed, with the laboratory's own printed flag.
// No colour is applied here: comparison status lives on each report's page, against that report's printed range.
import { useTexts } from "@/i18n/page"
import { healthCharts } from "@/i18n/pages/healthCharts"
import type { ConfirmedObservation } from "@/lib/health"
import { fmtDate, fmtValue } from "./status"

export function LaboratoryHistoryMatrix({ observations: all }: { observations: ConfirmedObservation[] }) {
  const { t } = useTexts(healthCharts)
  // UX-03: the same file uploaded again is not a second measurement. The server says which copy counts.
  const observations = all.filter((o) => o.counted !== false)
  const repeats = all.length - observations.length
  const dates = [...new Set(observations.map((o) => o.sample_date ?? ""))].sort().reverse()
  const tests = [...new Map(observations.map((o) => [o.test_id ?? o.test_name, o.test_name])).entries()]
    .sort((a, b) => a[1].localeCompare(b[1]))
  const cell = (key: string, d: string) => observations.filter((o) => (o.test_id ?? o.test_name) === key &&
    (o.sample_date ?? "") === d)
  if (observations.length === 0) return <p className="text-sm text-muted-foreground">{t("noConfirmed")}</p>
  return (
    <div className="flex min-w-0 flex-col gap-2">
    {repeats > 0 && <p className="text-sm">{t(repeats === 1 ? "repeatOne" : "repeatMany", { count: repeats })}</p>}
    <div className="overflow-x-auto rounded-xl border" tabIndex={0} role="region" aria-label={t("tableLabel")}>
      <table className="w-full min-w-max text-sm">
        <caption className="sr-only">{t("tableCaption")}</caption>
        <thead className="bg-muted/60 text-xs text-muted-foreground">
          <tr><th scope="col" className="sticky left-0 bg-muted px-3 py-2 text-left font-semibold">{t("test")}</th>
            {dates.map((d) => <th key={d} scope="col" className="px-3 py-2 text-left font-semibold">{d ? fmtDate(d) : t("noDate")}</th>)}</tr>
        </thead>
        <tbody>
          {tests.map(([key, name]) => (
            <tr key={key} className="border-t">
              <th scope="row" className="sticky left-0 bg-card px-3 py-2 text-left font-medium">{name}</th>
              {dates.map((d) => {
                const os = cell(key, d)
                return (
                  <td key={d} className="px-3 py-2 align-top tabular-nums">
                    {os.length === 0 ? <span className="text-muted-foreground" aria-label={t("notTested")}>—</span> : os.map((o) => (
                      <div key={o.observation_id}>{fmtValue(o.value, o.comparator, o.unit)}
                        {o.printed_flag_text && <span className="ml-1 rounded border px-1 text-xs"
                          aria-label={t("flag", { flag: o.printed_flag_text })}>{o.printed_flag_text}</span>}</div>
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
