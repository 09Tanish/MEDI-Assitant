// Shared page building blocks (Phase 12): header, empty/error states and the consent gate.
import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { AlertTriangle, Lock } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { useTexts } from "@/i18n/page"
import { pageFrame } from "@/i18n/pages/pageFrame"
import { api } from "@/lib/api"
import { cn } from "@/lib/utils"

export function PageHeader({ title, description, actions, eyebrow }: { title: string; description?: React.ReactNode
  actions?: React.ReactNode; eyebrow?: string }) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow && <p className="text-xs font-semibold tracking-wide text-primary uppercase">{eyebrow}</p>}
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
        {description && <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

export function Page({ children, className, wide }: { children: React.ReactNode; className?: string; wide?: boolean }) {
  return <div className={cn("mx-auto flex w-full flex-col gap-6 px-3 py-6 sm:px-6", wide ? "max-w-7xl" : "max-w-6xl",
    className)}>{children}</div>
}

export function Section({ title, description, children, actions, id }: { title: string; description?: React.ReactNode
  children: React.ReactNode; actions?: React.ReactNode; id?: string }) {
  const hid = id ? `${id}-title` : undefined
  return (
    <section aria-labelledby={hid} id={id} className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div className="min-w-0">
          <h2 id={hid} className="text-lg font-semibold">{title}</h2>
          {description && <p className="text-sm text-muted-foreground">{description}</p>}
        </div>
        {actions}
      </div>
      {children}
    </section>
  )
}

export function Panel({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn("min-w-0 rounded-2xl border bg-card p-4 sm:p-5", className)}>{children}</div>
}

export function EmptyState({ title, children, icon: Icon, action }: { title: string; children?: React.ReactNode
  icon?: typeof Lock; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-2xl border border-dashed bg-card px-4 py-10 text-center">
      {Icon && <span className="flex size-12 items-center justify-center rounded-2xl bg-brand-lavender text-primary">
        <Icon className="size-6" aria-hidden="true" /></span>}
      <h2 className="text-base font-semibold">{title}</h2>
      {children && <div className="max-w-md text-sm text-muted-foreground">{children}</div>}
      {action}
    </div>
  )
}

export function ErrorState({ error, what }: { error: unknown; what: string }) {
  const { t, rich } = useTexts(pageFrame)
  const msg = error instanceof Error ? error.message : t("requestFailed")
  return (
    <div role="alert" className="flex gap-3 rounded-xl border border-status-critical/30 bg-status-critical-soft p-4 text-sm">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-status-critical" aria-hidden="true" />
      <div><p className="font-semibold">{t("notLoaded", { what })}</p><p className="text-muted-foreground">{rich("tryLater", {
        error: msg, phone: <a className="font-semibold underline" href="tel:112">112</a> })}</p></div>
    </div>
  )
}

export interface Purpose { purpose: string; title: string; notice: string; notice_version: string; requires?: string[] }
export interface ConsentStatus { status: Record<string, { granted: boolean; current_notice_version: string }> }

export function useConsents() {
  return useQuery({ queryKey: ["consents"], queryFn: () => api<ConsentStatus>("GET", "/me/consents") })
}

/** Shows `children` only when every purpose in `need` is granted; otherwise asks, with nothing preselected. */
export function ConsentGate({ need, children, what }: { need: string[]; children: React.ReactNode; what: string }) {
  const { t } = useTexts(pageFrame)
  const qc = useQueryClient()
  const status = useConsents()
  const purposes = useQuery({ queryKey: ["consent-purposes"],
    queryFn: () => api<{ purposes: Purpose[] }>("GET", "/consents/purposes") })
  const [picked, setPicked] = React.useState<Record<string, boolean>>({})
  const missing = need.filter((p) => !status.data?.status[p]?.granted)
  const grant = useMutation({
    mutationFn: async () => {
      // Granted in the listed order (storage before processing), one explicit choice per purpose.
      for (const p of need.filter((x) => picked[x] && missing.includes(x))) {
        const v = purposes.data!.purposes.find((x) => x.purpose === p)!.notice_version
        await api("POST", "/me/consents", { purpose: p, notice_version: v, granted: true })
      }
    },
    onSuccess: () => qc.invalidateQueries(),
  })
  if (status.isLoading || purposes.isLoading) return <div className="h-40 animate-pulse rounded-2xl bg-muted" />
  if (status.isError) return <ErrorState error={status.error} what={t("consentWhat")} />
  if (missing.length === 0) return <>{children}</>
  return (
    <Panel className="flex flex-col gap-4">
      <div className="flex items-start gap-3">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-brand-lavender text-primary">
          <Lock className="size-5" aria-hidden="true" /></span>
        <div>
          <h2 className="text-lg font-semibold">{t("consentNeeded", { what })}</h2>
          <p className="text-sm text-muted-foreground">{t("consentNothing")}</p>
        </div>
      </div>
      <ul className="flex flex-col gap-3">
        {missing.map((p) => {
          const info = purposes.data?.purposes.find((x) => x.purpose === p)
          return (
            <li key={p} className="flex gap-3 rounded-xl border p-3">
              <Checkbox id={`consent-${p}`} checked={!!picked[p]} className="mt-1 size-5"
                onCheckedChange={(v) => setPicked((s) => ({ ...s, [p]: v === true }))} />
              <Label htmlFor={`consent-${p}`} className="flex flex-col items-start gap-1 font-normal">
                <span className="font-semibold">{info?.title ?? p}</span>
                <span className="text-sm text-muted-foreground">{info?.notice}</span>
                <span className="text-sm text-muted-foreground">{t("noticeVersion", { version: info?.notice_version ?? "" })}</span>
              </Label>
            </li>
          )
        })}
      </ul>
      {grant.isError && <p role="alert" className="text-sm text-status-critical">{(grant.error as Error).message}</p>}
      <div><Button className="min-h-11" disabled={!missing.every((p) => picked[p]) || grant.isPending}
        onClick={() => grant.mutate()}>{grant.isPending ? t("saving") : t("givePermission")}</Button></div>
    </Panel>
  )
}
