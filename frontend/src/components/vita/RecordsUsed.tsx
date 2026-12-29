import { Database, Wrench } from "lucide-react"
import { useI18n } from "@/lib/i18n"
import type { RecordUsed, ToolUse, VitaTool } from "@/lib/types"
import { useTexts } from "@/i18n/page"
import { inEnglish } from "@/i18n/pages/english"
import { vitaAnswer } from "@/i18n/pages/vita"

type Word = keyof typeof vitaAnswer.texts
const STATUS: Record<string, Word> = {
  ok: "statusOk", no_data: "statusNoData", refused: "statusRefused", not_allowed: "statusNotAllowed",
  invalid_arguments: "statusRejected", unknown_tool: "statusRejected", unavailable: "statusUnavailable",
  timeout: "statusTimeout", limit_exceeded: "statusLimit", error: "statusError",
}

const REASON: Record<string, Word> = {
  sign_in_required: "reasonSignIn", personal_context_switched_off: "reasonSwitchedOff",
  personalized_ai_consent_missing: "reasonNoAiConsent",
}

export function reasonText(reason: string | null, say = inEnglish(vitaAnswer)): string {
  if (!reason) return ""
  if (reason.startsWith("consent_missing:")) return say("reasonNeedsConsent", { name: reason.slice(16).replace(/_/g, " ") })
  if (reason.startsWith("release_gate:")) return say("reasonDeployment")
  return REASON[reason] ? say(REASON[reason]) : reason.replace(/_/g, " ")
}

/** Which of the user's own records an answer read, and which server-checked tools ran. Shows no values and never
 *  the model's internal reasoning. */
export function RecordsUsed({ records, tools }: { records?: RecordUsed[]; tools?: ToolUse[] }) {
  const { t: word } = useI18n()
  const { t } = useTexts(vitaAnswer)
  if (!records?.length && !tools?.length) return null
  return (
    <details className="mt-2 rounded-lg border bg-card px-3 text-sm" data-testid="records-used">
      <summary className="flex min-h-11 cursor-pointer items-center gap-2 font-medium">
        <Database className="size-4 text-primary" aria-hidden="true" />
        {records?.length ? word("vita.records.used", { count: records.length }) : word("vita.records.prepared")}
      </summary>
      {records?.length ? (
        <ul className="mb-2 flex flex-col gap-1.5">
          {records.map((r) => (
            <li key={r.group} className="flex items-baseline justify-between gap-2">
              {r.link ? <a href={r.link} className="min-w-0 truncate text-primary hover:underline">{r.label}</a>
                : <span className="min-w-0 truncate">{r.label}</span>}
              <span className="shrink-0 text-xs text-muted-foreground">{t(r.count === 1 ? "oneItem" : "items", { count: r.count })}
                {r.latest_date ? ` · ${t("latest", { date: r.latest_date.slice(0, 10) })}` : ""}</span>
            </li>
          ))}
        </ul>
      ) : null}
      {tools?.length ? (
        <ul className="mb-2 flex flex-col gap-1 border-t pt-2 text-xs text-muted-foreground" aria-label={t("toolsUsed")}>
          {tools.map((x) => (
            <li key={x.call_id} className="flex items-center gap-1.5">
              <Wrench className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="text-foreground">{x.title}</span>: {STATUS[x.status] ? t(STATUS[x.status]) : x.status.replace(/_/g, " ")}
              {x.status === "refused" && x.reason ? ` (${reasonText(x.reason, t)})` : ""}
            </li>
          ))}
        </ul>
      ) : null}
      <p className="mb-2 text-sm text-muted-foreground">{t("onlyOwnRecords")}</p>
    </details>
  )
}

/** The tool registry, with whether each tool is authorised for the signed-in user right now. */
export function ToolAccessList({ tools }: { tools?: VitaTool[] }) {
  const { t } = useTexts(vitaAnswer)
  if (!tools?.length) return null
  return (
    <ul className="flex flex-col gap-1.5" aria-label={t("canAccess")}>
      {tools.map((x) => (
        <li key={x.name} className="flex items-baseline justify-between gap-2">
          <span className="min-w-0 truncate">{x.title}</span>
          <span className="shrink-0 text-xs text-muted-foreground">
            {x.authorized ? t("toolAllowed") : t("toolOff", { reason: reasonText(x.reason, t) })}</span>
        </li>
      ))}
    </ul>
  )
}
