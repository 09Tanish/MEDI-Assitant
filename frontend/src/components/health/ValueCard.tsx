// One result of one report (UX-01): name, value, unit, the printed range as a line, words, date, source, confirmation,
// and more on click. It shows recorded facts and the server's comparison only; it grades nothing.
import * as React from "react"
import { CircleCheck, CircleDashed } from "lucide-react"
import { useI18n, MedicalText } from "@/lib/i18n"
import { Disclosure } from "./Disclosure"
import { RangeLine, type RangeLineProps } from "./RangeLine"
import { StatusBadge, fmtDate, fmtValue } from "./status"

export interface ValueCardProps extends Omit<RangeLineProps, "label" | "className"> {
  name: string
  date: string | null
  /** Where the value comes from, for example the laboratory and page, or "Entered by you". */
  source: React.ReactNode
  confirmed: boolean
  /** The laboratory's own critical flag. */
  labCritical?: boolean
  /** Shown under "Details". Without children there is no button. */
  children?: React.ReactNode
  as?: "h2" | "h3" | "h4"
}

export function ValueCard({ name, date, source, confirmed, labCritical, children, as: Heading = "h3", ...line }: ValueCardProps) {
  const { t } = useI18n()
  const Mark = confirmed ? CircleCheck : CircleDashed
  const words = line.comparison ? t(`health.bucket.${line.comparison}`) : null
  return (
    <article className="flex min-w-0 flex-col gap-2 rounded-2xl border bg-card p-4 break-words">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <Heading className="min-w-0 font-semibold">{name}</Heading>
        {labCritical && <StatusBadge bucket={line.comparison ?? "unavailable"} critical />}
      </div>
      <p className="text-2xl font-bold tracking-tight tabular-nums">{fmtValue(line.value, line.comparator, line.unit)}</p>
      {words && <p className="text-sm font-medium">{words}</p>}
      <RangeLine {...line} label={name} wordsShownElsewhere />
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-0.5 text-sm">
        <dt className="text-muted-foreground">{t("value.date")}</dt><dd>{fmtDate(date)}</dd>
        <dt className="text-muted-foreground">{t("value.source")}</dt><dd>{source}</dd>
        <dt className="text-muted-foreground">{t("value.confirmation")}</dt>
        <dd className="flex items-center gap-1.5"><Mark className="size-4 shrink-0" aria-hidden="true" />
          <span><MedicalText k={confirmed ? "health.value.confirmed" : "health.value.unconfirmed"} /></span></dd>
      </dl>
      {children && <Disclosure name={t("value.name", { name })}>{children}</Disclosure>}
    </article>
  )
}
