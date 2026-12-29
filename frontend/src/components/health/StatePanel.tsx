// What a part of a page shows when it has no value to show (UX-01). Each state has its own icon, words and border, so
// that "missing" never looks like a result. Loading is announced politely, an error at once.
import * as React from "react"
import { CircleAlert, CircleDashed, CircleHelp, CircleSlash, Inbox, Loader2, Lock, type LucideIcon, ScanEye, WifiOff } from "lucide-react"
import { MedicalText, useI18n, type Key } from "@/lib/i18n"
import type { medical } from "@/i18n/en"
import { cn } from "@/lib/utils"

export type PanelState = "loading" | "empty" | "not_known" | "not_measured" | "not_comparable" | "locked" | "not_reviewed" | "error" | "offline"

type Body = keyof typeof medical
const LOOK: Record<PanelState, { icon: LucideIcon; title: Key; body: Body | null; cls: string }> = {
  loading: { icon: Loader2, title: "state.loading", body: null, cls: "border-transparent bg-muted" },
  empty: { icon: Inbox, title: "state.empty", body: "health.state.empty.body", cls: "border-dashed bg-card" },
  not_known: { icon: CircleHelp, title: "health.state.not_known", body: "health.state.not_known.body", cls: "border-dotted border-2 border-border-strong bg-card" },
  not_measured: { icon: CircleDashed, title: "health.state.not_measured", body: "health.state.not_measured.body", cls: "border-dashed border-2 border-border-strong bg-status-missing-soft" },
  not_comparable: { icon: CircleSlash, title: "health.state.not_comparable", body: "health.state.not_comparable.body", cls: "border-border-strong bg-status-missing-soft" },
  locked: { icon: Lock, title: "health.state.locked", body: "health.state.locked.body", cls: "border-2 border-border-strong bg-muted" },
  not_reviewed: { icon: ScanEye, title: "health.state.not_reviewed", body: "health.state.not_reviewed.body", cls: "border-caution-foreground/40 bg-caution" },
  error: { icon: CircleAlert, title: "state.error", body: "health.state.error.body", cls: "border-status-critical/40 bg-status-critical-soft" },
  offline: { icon: WifiOff, title: "state.offline", body: "health.state.offline.body", cls: "border-2 border-dashed border-status-outside/50 bg-status-outside-soft" },
}

/** `title` and `children` replace the standard words; `action` is one button or link. */
export function StatePanel({ state, title, children, action, className, as: Heading = "h3" }: {
  state: PanelState; title?: React.ReactNode; children?: React.ReactNode; action?: React.ReactNode; className?: string
  as?: "h2" | "h3" | "h4"
}) {
  const { t } = useI18n()
  const look = LOOK[state]
  const Icon = look.icon
  return (
    <div data-state={state} role={state === "error" ? "alert" : state === "loading" || state === "offline" ? "status" : undefined}
      className={cn("flex min-w-0 gap-3 rounded-xl border p-4 text-sm text-foreground", look.cls, className)}>
      <Icon className={cn("mt-0.5 size-5 shrink-0", state === "loading" && "animate-spin motion-reduce:animate-none")} aria-hidden="true" />
      <div className="flex min-w-0 flex-col items-start gap-1">
        <Heading className="font-semibold">{title ?? t(look.title)}</Heading>
        {(children ?? look.body) && <div>{children ?? <MedicalText k={look.body!} />}</div>}
        {action}
      </div>
    </div>
  )
}
