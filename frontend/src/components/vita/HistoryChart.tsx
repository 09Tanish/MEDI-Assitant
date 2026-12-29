import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import type { PersonalItem } from "@/lib/types"
import { useTexts } from "@/i18n/page"
import { vitaAnswer } from "@/i18n/pages/vita"

/** Recorded readings over time. Plots values only: no reference bands, targets or colour-coded zones. */
export function HistoryChart({ items }: { items: PersonalItem[] }) {
  const { t } = useTexts(vitaAnswer)
  const pts = [...items].reverse().map((i) => {
    const [a, b] = String(i.value ?? "").split("/")
    return { date: (i.date ?? "").slice(0, 10), a: Number(a), b: b !== undefined ? Number(b) : undefined }
  }).filter((p) => Number.isFinite(p.a))
  if (pts.length < 2) return null
  const two = pts.some((p) => p.b !== undefined)
  const unit = items[0]?.unit ?? ""
  return (
    <figure className="my-2" aria-label={t("chartLabel", { count: pts.length })}>
      <div className="h-44 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={pts} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
            <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
            <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
            <YAxis tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} domain={["auto", "auto"]} />
            <Tooltip contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8,
              color: "var(--popover-foreground)" }} />
            <Line type="monotone" dataKey="a" name={two ? t("systolic", { unit }) : unit} stroke="var(--primary)"
              strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
            {two && <Line type="monotone" dataKey="b" name={t("diastolic", { unit })} stroke="var(--brand-blue)"
              strokeWidth={2} strokeDasharray="5 3" dot={{ r: 3 }} isAnimationActive={false} />}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="text-sm text-muted-foreground">{two ? `${t("chartLegend")} ` : ""}
        {t("chartValuesOnly")}</figcaption>
    </figure>
  )
}
