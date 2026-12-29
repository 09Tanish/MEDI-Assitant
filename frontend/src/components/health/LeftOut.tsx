// Every value that is not on the chart, named with its reason (UX-04). Always visible, whatever period or laboratory is
// chosen; the reason is the server's.
import { useTexts } from "@/i18n/page"
import { healthCharts } from "@/i18n/pages/healthCharts"
import { healthStatus } from "@/i18n/pages/healthStatus"
import type { ConfirmedObservation, Trend } from "@/lib/health"
import { excludedText, fmtDate, fmtValue } from "./status"

export function LeftOut({ trend, uncatalogued }: { trend?: Trend; uncatalogued: ConfirmedObservation[] }) {
  const { t } = useTexts(healthCharts)
  const { t: st } = useTexts(healthStatus)
  const out = (trend?.points ?? []).filter((p) => !p.plotted)
  return (
    <section aria-labelledby="left-out" className="flex min-w-0 flex-col gap-2 text-sm break-words">
      <h3 id="left-out" className="font-semibold">{t("leftOut")}</h3>
      {out.length === 0 ? <p className="text-muted-foreground">{trend ? t("nothingLeftOut", { name: trend.test_name }) : t("notKnown")}</p> : (
        <ul className="flex flex-col gap-1.5">{out.map((p) => (
          <li key={p.observation_id} className="rounded-lg border border-dashed p-2">
            <span className="font-medium">{trend!.test_name}: {fmtValue(p.value_as_reported, p.comparator, p.unit_as_reported)}</span>
            {" · "}{p.sample_date ? fmtDate(p.sample_date) : t("noSampleDate")}
            <span className="block">{excludedText(p.excluded_reason, st)}</span>
          </li>))}</ul>
      )}
      {uncatalogued.length > 0 && <>
        <p className="font-medium">{t("uncatalogued")}</p>
        <ul className="flex flex-col gap-1">{uncatalogued.map((o) => (
          <li key={o.observation_id}>{o.test_name}: {fmtValue(o.value, o.comparator, o.unit)} · {o.sample_date ? fmtDate(o.sample_date) : t("noSampleDate")}</li>))}</ul>
      </>}
    </section>
  )
}
