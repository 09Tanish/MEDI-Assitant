// "Details on click" (UX-01): a button that opens and closes the text below it. Keyboard and screen reader support come
// from Radix Collapsible. Do not put cautions or sources only in here: one line of them stays visible outside.
import * as React from "react"
import { ChevronDown } from "lucide-react"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import { useI18n } from "@/lib/i18n"
import { cn } from "@/lib/utils"

export function Disclosure({ label, name, children, defaultOpen, className }: {
  label?: React.ReactNode; name?: string; children: React.ReactNode; defaultOpen?: boolean; className?: string
}) {
  const { t } = useI18n()
  return (
    <Collapsible defaultOpen={defaultOpen} className={cn("min-w-0", className)}>
      <CollapsibleTrigger className="group inline-flex min-h-11 cursor-pointer items-center gap-1.5 rounded-md text-sm font-medium text-primary"
        aria-label={name}>
        {label ?? t("disclosure.details")}
        <ChevronDown className="size-4 shrink-0 transition-transform group-data-[state=open]:rotate-180" aria-hidden="true" />
      </CollapsibleTrigger>
      <CollapsibleContent className="text-sm">{children}</CollapsibleContent>
    </Collapsible>
  )
}
