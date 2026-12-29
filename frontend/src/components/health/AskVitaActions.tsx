// Contextual VITA actions (Phase 12, §17). Each opens VITA with a question PRE-FILLED; the person sends it. VITA then
// runs its existing Phase 11 tools with the usual consent checks, records-used panel and safety rules. Nothing about
// the record is put in the link: only the test name and a question.
import { MessageCircleQuestion, Sparkles } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { useTexts } from "@/i18n/page"
import { askVita } from "@/i18n/pages/askVita"

export function vitaHref(question: string) {
  return "/vita?ask=" + encodeURIComponent(question)
}

const KINDS = ["test", "value", "history", "change", "missing", "doctor"] as const
export function askVitaQuestions(name: string, t: (key: keyof typeof askVita.texts, values?: { name: string }) => string) {
  return KINDS.map((key) => ({ key, label: t(`label.${key}`), q: t(`q.${key}`, { name }) }))
}

export function AskVitaActions({ name, compact }: { name: string; compact?: boolean }) {
  const { t } = useTexts(askVita)
  const qs = askVitaQuestions(name, t)
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size={compact ? "sm" : "default"} className="min-h-11 gap-1.5"
          aria-label={t("askAbout", { name })}>
          <Sparkles className="size-4 text-primary" aria-hidden="true" />{t("ask")}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        <DropdownMenuLabel className="text-sm font-normal text-muted-foreground">{t("intro")}</DropdownMenuLabel>
        <DropdownMenuSeparator />
        {qs.map((x) => (
          <DropdownMenuItem key={x.key} asChild>
            <a href={vitaHref(x.q)} className="min-h-11"><MessageCircleQuestion aria-hidden="true" />{x.label}</a>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
