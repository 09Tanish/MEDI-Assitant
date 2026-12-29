// UX-06: the one visible state of an answer, in short words with an icon (never colour alone). The server decides it
// (preventvital/vita/states.py); this only shows it. A greeting has none.
import { Ban, BookOpenCheck, CircleHelp, FolderOpen, Lock, Siren } from "lucide-react"
import { useI18n, type Key } from "@/lib/i18n"
import { cn } from "@/lib/utils"

export const STATES = {
  answered: { icon: BookOpenCheck, key: "vita.state.answered" },
  own_record: { icon: FolderOpen, key: "vita.state.own_record" },
  not_known: { icon: CircleHelp, key: "vita.state.not_known" },
  refused: { icon: Ban, key: "vita.state.refused" },
  emergency: { icon: Siren, key: "vita.state.emergency" },
  locked: { icon: Lock, key: "vita.state.locked" },
} satisfies Record<string, { icon: typeof Lock; key: Key }>

export const stateOf = (name?: string | null) => (name && name in STATES ? name as keyof typeof STATES : null)

export function AnswerState({ state }: { state?: string | null }) {
  const { t } = useI18n()
  const name = stateOf(state)
  if (!name) return null
  const { icon: Icon, key } = STATES[name]
  return (
    <p data-testid="answer-state" data-state={name} className={cn("flex w-fit max-w-full items-center gap-2 rounded-lg border px-3 py-1.5 text-sm font-semibold",
      name === "emergency" ? "border-emergency-strong text-emergency-strong" : "bg-muted")}>
      <Icon className="size-4 shrink-0" aria-hidden="true" />{t(key)}
    </p>
  )
}
