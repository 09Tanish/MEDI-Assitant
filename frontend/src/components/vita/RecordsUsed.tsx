import { Database, Wrench } from "lucide-react"
import { useI18n } from "@/lib/i18n"
import type { RecordUsed, ToolUse, VitaTool } from "@/lib/types"

const STATUS: Record<string, string> = {
  ok: "used", no_data: "nothing recorded", refused: "not allowed", not_allowed: "not offered for this question",
  invalid_arguments: "rejected request", unknown_tool: "rejected request", unavailable: "not available",
  timeout: "timed out", limit_exceeded: "limit reached", error: "failed",
}

const REASON: Record<string, string> = {
  sign_in_required: "sign in", personal_context_switched_off: "switched off for this message",
  personalized_ai_consent_missing: "needs the personalise-VITA consent",
}

export function reasonText(reason: string | null): string {
  if (!reason) return ""
  if (reason.startsWith("consent_missing:")) return `needs the ${reason.slice(16).replace(/_/g, " ")} consent`
  if (reason.startsWith("release_gate:")) return "switched off in this deployment"
  return REASON[reason] ?? reason.replace(/_/g, " ")
}

/** Which of the user's own records an answer read, and which server-checked tools ran. Shows no values and never
 *  the model's internal reasoning. */
export function RecordsUsed({ records, tools }: { records?: RecordUsed[]; tools?: ToolUse[] }) {
  const { t } = useI18n()
  if (!records?.length && !tools?.length) return null
  return (
    <details className="mt-2 rounded-lg border bg-card px-3 text-sm" data-testid="records-used">
      <summary className="flex min-h-11 cursor-pointer items-center gap-2 font-medium">
        <Database className="size-4 text-primary" aria-hidden="true" />
        {records?.length ? t("vita.records.used", { count: records.length }) : t("vita.records.prepared")}
      </summary>
      {records?.length ? (
        <ul className="mb-2 flex flex-col gap-1.5">
          {records.map((r) => (
            <li key={r.group} className="flex items-baseline justify-between gap-2">
              {r.link ? <a href={r.link} className="min-w-0 truncate text-primary hover:underline">{r.label}</a>
                : <span className="min-w-0 truncate">{r.label}</span>}
              <span className="shrink-0 text-xs text-muted-foreground">{r.count} item{r.count === 1 ? "" : "s"}
                {r.latest_date ? ` · latest ${r.latest_date.slice(0, 10)}` : ""}</span>
            </li>
          ))}
        </ul>
      ) : null}
      {tools?.length ? (
        <ul className="mb-2 flex flex-col gap-1 border-t pt-2 text-xs text-muted-foreground" aria-label="Tools used">
          {tools.map((t) => (
            <li key={t.call_id} className="flex items-center gap-1.5">
              <Wrench className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="text-foreground">{t.title}</span>: {STATUS[t.status] ?? t.status.replace(/_/g, " ")}
              {t.status === "refused" && t.reason ? ` (${reasonText(t.reason)})` : ""}
            </li>
          ))}
        </ul>
      ) : null}
      <p className="mb-2 text-sm text-muted-foreground">Only your own records are read, with your consent, through
        tools checked on the server. Each use is in the audit log without the values.</p>
    </details>
  )
}

/** The tool registry, with whether each tool is authorised for the signed-in user right now. */
export function ToolAccessList({ tools }: { tools?: VitaTool[] }) {
  if (!tools?.length) return null
  return (
    <ul className="flex flex-col gap-1.5" aria-label="What VITA can access">
      {tools.map((t) => (
        <li key={t.name} className="flex items-baseline justify-between gap-2">
          <span className="min-w-0 truncate">{t.title}</span>
          <span className="shrink-0 text-xs text-muted-foreground">
            {t.authorized ? "allowed" : `off · ${reasonText(t.reason)}`}</span>
        </li>
      ))}
    </ul>
  )
}
