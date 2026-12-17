import { FileText, ShieldCheck } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Skeleton } from "@/components/ui/skeleton"
import type { ContextPanel as Ctx, VitaTool } from "@/lib/types"
import { ToolAccessList } from "./RecordsUsed"

const VERIFY: Record<string, string> = {
  not_verified: "not verified", user_reported_not_a_confirmed_diagnosis: "reported by you",
  copied_from_report_confirmed_by_user: "confirmed by you", clinician_recorded: "clinician recorded",
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-b px-4 py-3 last:border-b-0">
      <h3 className="mb-2 text-xs font-semibold tracking-wide text-muted-foreground uppercase">{title}</h3>
      {children}
    </section>
  )
}

/** What VITA could use from the user's own records, and what is missing. Shows statuses and dates rather than
 *  every value: values appear only in answers the user asks for and on the records pages. */
export function ContextPanel({ data, loading, tools }: { data?: Ctx; loading: boolean; tools?: VitaTool[] }) {
  if (loading) return <div className="flex flex-col gap-2 p-4">{[1, 2, 3].map((k) => <Skeleton key={k} className="h-16" />)}</div>
  if (!data) return <p className="p-4 text-sm text-muted-foreground">Context is unavailable.</p>
  if (data.status !== "ok")
    return (
      <div className="p-4 text-sm">
        <p className="rounded-lg bg-muted p-3">{data.message}</p>
        <a href="/settings" className="mt-3 inline-flex min-h-11 items-center text-sm font-medium text-primary underline">
          Review privacy settings</a>
      </div>
    )
  return (
    <div className="text-sm">
      <Section title="Vital signs (latest)">
        {data.vitals?.length ? (
          <ul className="flex flex-col gap-1.5">
            {data.vitals.map((v, k) => (
              <li key={k} className="flex items-baseline justify-between gap-2">
                <span className="min-w-0 truncate">{v.label}</span>
                <span className="shrink-0 text-xs text-muted-foreground">{v.date?.slice(0, 10)} · {VERIFY[v.verification_status]
                  ?? v.verification_status}</span>
              </li>
            ))}
          </ul>
        ) : <p className="text-xs text-muted-foreground">No confirmed readings.</p>}
      </Section>
      <Section title="Lab reports">
        {data.lab_reports?.length ? (
          <ul className="flex flex-col gap-1.5">
            {data.lab_reports.map((r) => (
              <li key={r.report_id} className="flex items-center gap-2">
                <FileText className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                <span className="min-w-0 flex-1 truncate">Sample date {r.sample_date ?? "not printed"}</span>
                <span className="shrink-0 text-xs text-muted-foreground">{r.confirmed_results} results</span>
              </li>
            ))}
          </ul>
        ) : <p className="text-xs text-muted-foreground">No confirmed lab report.</p>}
      </Section>
      <Section title="History (reported by you)">
        <ul className="flex flex-col gap-1.5">
          {data.history?.map((h) => (
            <li key={h.id} className="flex items-baseline justify-between gap-2">
              <span className="min-w-0 truncate">{h.label}</span>
              <span className="shrink-0 text-xs text-muted-foreground">{h.state_text}</span>
            </li>
          ))}
        </ul>
      </Section>
      <Section title="Lifestyle">
        <ul className="flex flex-col gap-1.5">
          {data.lifestyle?.map((h) => (
            <li key={h.id} className="flex items-baseline justify-between gap-2">
              <span className="min-w-0 truncate">{h.label}</span>
              <span className="shrink-0 text-xs text-muted-foreground">{h.value ? String(h.value).replace(/_/g, " ")
                : h.state_text}</span>
            </li>
          ))}
        </ul>
      </Section>
      <Section title="Missing information">
        {data.missing?.length ? (
          <ul className="flex flex-wrap gap-1.5">{data.missing.map((m, k) => <li key={k}><Badge variant="outline">
            {m.label}{m.state === "no_consent" ? " (no consent)" : ""}</Badge></li>)}</ul>
        ) : <p className="text-xs text-muted-foreground">Nothing listed as missing.</p>}
        <a href="/health-profile" className="mt-2 inline-flex min-h-9 items-center text-xs font-medium text-primary underline">
          Update your health profile</a>
      </Section>
      {tools?.length ? <Section title="What VITA can access">
        <ToolAccessList tools={tools} />
      </Section> : null}
      <Section title="Privacy">
        <ul className="flex flex-col gap-1.5 text-xs text-muted-foreground">
          {data.notes?.map((n, k) => <li key={k} className="flex gap-1.5"><ShieldCheck className="size-3.5 shrink-0
            text-primary" aria-hidden="true" />{n}</li>)}
        </ul>
      </Section>
    </div>
  )
}
