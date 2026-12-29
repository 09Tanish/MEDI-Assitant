// A prevention tool that is switched off (UX-02): one clear line (locked, why, and that this says nothing about the
// person's health), then what would be needed. The state comes from the tool's readiness answer; nothing is decided here.
import { useQuery } from "@tanstack/react-query"
import { Panel, useConsents } from "@/components/page"
import { Locked } from "@/components/health/Locked"
import { api, ApiError } from "@/lib/api"
import { useTexts } from "@/i18n/page"
import { toolLock } from "@/i18n/pages/toolLock"

export interface ToolReadiness { status: string }

/** The reason when the tool is closed; null when it is not, or when that is not known (the page then shows its own state). */
export function useToolLock(tool: "vital-score" | "risks"): string | null | undefined {
  const { t } = useTexts(toolLock)
  const q = useQuery({ queryKey: ["readiness", tool], retry: false, queryFn: () => tool === "risks"
    ? api<ToolReadiness>("GET", "/risks/readiness") : api<ToolReadiness>("GET", "/vital-score/readiness") })
  if (q.isLoading) return undefined
  if (q.data) return q.data.status === "available" ? null
    : t("noMethod")
  const code = q.error instanceof ApiError ? q.error.code : undefined
  if (code === "capability_not_released") return t("notReleased")
  if (code === "service_suspended") return t("suspended")
  return null
}

export function ToolLock({ name, reason }: { name: string; reason: string }) {
  const { t, rich } = useTexts(toolLock)
  const consents = useConsents()
  const given = consents.data && ["health_data_storage", "lab_report_processing"].every((p) => consents.data.status[p]?.granted)
  return (
    <div className="flex flex-col gap-3">
      <Locked name={name} reason={reason} as="h2" />
      <Panel className="text-sm">
        <h2 className="font-semibold">{t("needed")}</h2>
        <ul className="mt-1 list-disc pl-5">
          <li>{t("method")}</li>
          <li>{!consents.data ? t("permission") : given ? t("permissionGiven") : rich("permissionMissing", {
            link: <a className="font-medium text-primary underline" href="/my-data">{t("seeAllowed")}</a> })}</li>
          <li>{t("results")}</li>
        </ul>
      </Panel>
    </div>
  )
}
