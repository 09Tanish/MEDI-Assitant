// Whether a reviewer has approved a content (UX-01). Never a statement about a person. Words and icon, no green.
import { CircleCheck, CircleDashed, PencilLine } from "lucide-react"
import { useI18n } from "@/lib/i18n"
import { cn } from "@/lib/utils"

export type Review = "reviewed" | "draft" | "not_reviewed"
const LOOK = {
  reviewed: { icon: CircleCheck, cls: "border-status-info/40 bg-status-info-soft text-status-info" },
  draft: { icon: PencilLine, cls: "border-dashed border-border-strong bg-muted text-foreground" },
  not_reviewed: { icon: CircleDashed, cls: "border-caution-foreground/40 bg-caution text-caution-foreground" },
}

export function ReviewState({ state, className }: { state: Review; className?: string }) {
  const { t } = useI18n()
  const { icon: Icon, cls } = LOOK[state]
  return (
    <span data-review={state} className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-sm font-medium", cls, className)}>
      <Icon className="size-4 shrink-0" aria-hidden="true" />{t(`health.review.${state}`)}
    </span>
  )
}
