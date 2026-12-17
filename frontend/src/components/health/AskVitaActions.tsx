// Contextual VITA actions (Phase 12, §17). Each opens VITA with a question PRE-FILLED; the person sends it. VITA then
// runs its existing Phase 11 tools with the usual consent checks, records-used panel and safety rules. Nothing about
// the record is put in the link: only the test name and a question.
import { MessageCircleQuestion, Sparkles } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

export function vitaHref(question: string) {
  return "/vita?ask=" + encodeURIComponent(question)
}

export function askVitaQuestions(name: string) {
  return [
    { key: "test", label: "What this test measures", q: `What does the ${name} test measure?` },
    { key: "value", label: "Explain my recorded value", q: `What was my latest ${name} result?` },
    { key: "history", label: "My previous compatible results", q: `What were my previous ${name} results over time?` },
    { key: "change", label: "Explain the numerical change", q: `How has my ${name} result changed since my previous report?` },
    { key: "missing", label: "What information is missing", q: "What information is missing from my health records?" },
    { key: "doctor", label: "What to discuss with my doctor", q: `What could I ask my doctor about my ${name} result?` },
  ]
}

export function AskVitaActions({ name, compact }: { name: string; compact?: boolean }) {
  const qs = askVitaQuestions(name)
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size={compact ? "sm" : "default"} className="min-h-11 gap-1.5"
          aria-label={`Ask VITA about ${name}`}>
          <Sparkles className="size-4 text-primary" aria-hidden="true" />Ask VITA
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        <DropdownMenuLabel className="text-xs font-normal text-muted-foreground">Opens VITA with this question ready
          to send. VITA uses only records you allowed.</DropdownMenuLabel>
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
