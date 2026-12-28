// A prevention tool that is switched off (UX-02): one clear line (locked, why, and that this says nothing about the
// person's health), then what would be needed. The state comes from the tool's readiness answer; nothing is decided here.
import { useQuery } from "@tanstack/react-query"
import { Panel, useConsents } from "@/components/page"
import { Locked } from "@/components/health/Locked"
import { api, ApiError } from "@/lib/api"

export interface ToolReadiness { status: string }

/** The reason when the tool is closed; null when it is not, or when that is not known (the page then shows its own state). */
export function useToolLock(tool: "vital-score" | "risks"): string | null | undefined {
  const q = useQuery({ queryKey: ["readiness", tool], retry: false, queryFn: () => tool === "risks"
    ? api<ToolReadiness>("GET", "/risks/readiness") : api<ToolReadiness>("GET", "/vital-score/readiness") })
  if (q.isLoading) return undefined
  if (q.data) return q.data.status === "available" ? null
    : "PreventVital has no method for this that a clinician has approved, so it is not available."
  const code = q.error instanceof ApiError ? q.error.code : undefined
  if (code === "capability_not_released") return "It has not been approved for use yet, so it is not available."
  if (code === "service_suspended") return "The service is paused for safety reasons, so it is not available."
  return null
}

export function ToolLock({ name, reason }: { name: string; reason: string }) {
  const consents = useConsents()
  const given = consents.data && ["health_data_storage", "lab_report_processing"].every((p) => consents.data.status[p]?.granted)
  return (
    <div className="flex flex-col gap-3">
      <Locked name={name} reason={reason} as="h2" />
      <Panel className="text-sm">
        <h2 className="font-semibold">What would be needed</h2>
        <ul className="mt-1 list-disc pl-5">
          <li>A method approved by a clinician, released after all checks. You cannot switch this on yourself.</li>
          <li>Your permission to store and process lab reports{consents.data ? given ? ": you have given it." : <>: not given.{" "}
            <a className="font-medium text-primary underline" href="/my-data">See what you allow</a></> : "."}</li>
          <li>Confirmed results that are complete enough for the method.</li>
        </ul>
      </Panel>
    </div>
  )
}
