// "How to read a laboratory result" (Phase 12): a generic diagram with NO numbers or thresholds. It explains the
// parts of a printed result line that the report pages then show for the person's own confirmed results.
import { useTexts } from "@/i18n/page"
import { resultGuide } from "@/i18n/pages/resultGuide"

export function MedicalInfographic() {
  const { t } = useTexts(resultGuide)
  const parts = [
    { k: t("testName"), d: t("testNameText") },
    { k: t("yourValue"), d: t("yourValueText") },
    { k: t("unit"), d: t("unitText") },
    { k: t("printedRange"), d: t("printedRangeText") },
    { k: t("flag"), d: t("flagText") },
  ]
  return (
    <figure className="rounded-2xl border bg-brand-lavender p-4" aria-labelledby="infographic-title">
      <h3 id="infographic-title" className="text-base font-semibold">{t("heading")}</h3>
      <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl border bg-card p-3 font-mono text-xs sm:grid-cols-5" aria-hidden="true">
        {[t("testName"), t("value"), t("unit"), t("range"), t("flag")].map((h, i) => (
          <span key={h} className="flex items-center gap-1.5"><span className="flex size-5 items-center justify-center
            rounded-full bg-primary text-[10px] font-bold text-primary-foreground">{i + 1}</span>{h}</span>
        ))}
      </div>
      <ol className="mt-3 grid grid-cols-1 gap-2 text-sm sm:grid-cols-2">
        {parts.map((p, i) => (
          <li key={p.k} className="flex gap-2"><span className="flex size-6 shrink-0 items-center justify-center rounded-full
            bg-primary text-xs font-bold text-primary-foreground" aria-hidden="true">{i + 1}</span>
            <span><strong>{p.k}.</strong> {p.d}</span></li>
        ))}
      </ol>
      <figcaption className="mt-3 text-sm text-muted-foreground">{t("caption")}</figcaption>
    </figure>
  )
}
