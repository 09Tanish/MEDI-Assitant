// A participant's own study participation (UX-08): what this system itself stores about it, the contact the operator set
// and how to end it, in two steps and without a reason. Nothing is shown to people without a participation, nobody can
// join from here, and no study information or consent text is written here (those need an ethics committee).
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ErrorState, Panel } from "@/components/page"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"
import { useI18n } from "@/lib/i18n"
import { fmtDate } from "./status"

export interface PilotStatus { mode: string; participation: string | null; study_number: string | null; contact?: string | null
  record?: { enrolled_at: string; ended_at: string | null; ended_by: string | null; consent_version: string; criteria_version: string } }

export function StudyParticipation() {
  const { t } = useI18n()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ["pilot", "status"], queryFn: () => api<PilotStatus>("GET", "/pilot/status") })
  const [asked, setAsked] = React.useState(false)
  const [kept, setKept] = React.useState(false)
  const said = React.useRef<HTMLDivElement>(null)
  const end = useMutation({ mutationFn: () => api<{ participation: string; message: string }>("POST", "/pilot/withdrawal", {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["pilot"] }) })
  React.useEffect(() => { if (end.data) said.current?.focus() }, [end.data])
  if (q.isError) return <ErrorState error={q.error} what={t("study.check")} />
  const d = q.data, r = d?.record
  if (!d?.participation || !r) return null
  const on = d.participation === "enrolled"
  const state = on ? t("study.taking", { date: fmtDate(r.enrolled_at) })
    : t(r.ended_by === "participant" ? "study.withdrawn" : r.ended_by === "staff" ? "study.excluded" : "study.ended", { date: fmtDate(r.ended_at) })
  return (
    <section aria-labelledby="study-title">
      <Panel className="flex flex-col gap-3 text-sm">
        <h2 id="study-title" className="text-lg font-semibold">{t("study.title")}</h2>
        <p className="font-medium">{state}</p>
        <div ref={said} role="status" tabIndex={-1} className={end.data ? "rounded-xl border bg-muted p-3" : "sr-only"}>{end.data?.message}</div>
        <p>{t("study.what")} {t(d.mode === "off" ? "study.off" : "study.testMode")}</p>
        <div>
          <h3 className="font-semibold">{t("study.stored")}</h3>
          <ul className="mt-1 list-disc pl-5 break-words">
            <li>{t("study.number", { value: d.study_number ?? "" })}</li>
            <li>{t("study.joined", { date: fmtDate(r.enrolled_at) })}</li>
            {r.ended_at && <li>{t("study.endDate", { date: fmtDate(r.ended_at) })}</li>}
            <li>{t("study.versions", { consent: r.consent_version, criteria: r.criteria_version })}</li>
            <li>{t("study.invitation")}</li>
            <li>{t("study.log")}</li>
          </ul>
          <p className="mt-1">{t("study.notStored")} {t("study.erase")}</p>
          <a className="inline-flex min-h-11 items-center font-medium text-primary underline" href="/my-data">{t("study.data")}</a>
        </div>
        <div><h3 className="font-semibold">{t("study.contact")}</h3><p className="break-words">{d.contact || t("study.noContact")}</p></div>
        {on && (!asked ? <Button variant="outline" className="min-h-11 self-start" autoFocus={kept} onClick={() => setAsked(true)}>{t("study.end")}</Button>
          : <div role="group" aria-label={t("study.end")} className="flex flex-col gap-2 rounded-xl border p-3">
              <p className="font-medium">{t("study.ask")}</p>
              <div className="flex flex-wrap gap-2">
                <Button className="min-h-11" autoFocus disabled={end.isPending} onClick={() => end.mutate()}>{t("study.yes")}</Button>
                <Button variant="outline" className="min-h-11" disabled={end.isPending} onClick={() => { setAsked(false); setKept(true) }}>{t("study.keep")}</Button>
              </div>
            </div>)}
        {end.isError && <p role="alert" className="text-status-critical">{(end.error as Error).message}</p>}
      </Panel>
    </section>
  )
}
