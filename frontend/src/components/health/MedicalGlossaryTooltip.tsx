// A glossary term with a definition that opens on tap, click or keyboard (a popover, so it also works on touch).
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { GLOSSARY } from "@/lib/glossary"

export function MedicalGlossaryTooltip({ id, children }: { id: keyof typeof GLOSSARY | string; children?: React.ReactNode }) {
  const g = GLOSSARY[id]
  if (!g) return <>{children}</>
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button type="button" className="cursor-help rounded-sm underline decoration-dotted underline-offset-4
          hover:text-primary" aria-label={`${typeof children === "string" ? children : g.term}: what this means`}>
          {children ?? g.term}
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-72 text-sm" align="start">
        <p className="font-semibold">{g.term}</p>
        <p className="mt-1 text-muted-foreground">{g.text}</p>
      </PopoverContent>
    </Popover>
  )
}
