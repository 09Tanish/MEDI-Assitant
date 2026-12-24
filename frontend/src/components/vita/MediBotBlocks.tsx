import type { MediBotBlock } from "@/lib/types"
import { cn } from "@/lib/utils"

/** Renders MediBot's structured safety/emergency/refusal text exactly as provided (no rewording). */
export function MediBotBlocks({ blocks }: { blocks: MediBotBlock[] }) {
  return (
    <div className="flex flex-col gap-3 text-sm leading-relaxed">
      {blocks.map((b, i) => {
        if (b.kind === "paragraph") return <p key={i}>{b.text}</p>
        if (b.kind === "warning")
          return <p key={i} className={cn("rounded-md p-3 font-medium", b.level === "danger"
            ? "bg-emergency-soft text-emergency-strong" : "bg-info text-info-foreground")}>{b.text}</p>
        if (b.kind === "list") {
          const L = b.ordered ? "ol" : "ul"
          return (
            <div key={i}>
              {b.title && <div className="font-semibold">{b.title}</div>}
              <L className={cn("mt-1 space-y-1 pl-5", b.ordered ? "list-decimal" : "list-disc")}>
                {(b.items ?? []).filter((t) => typeof t === "string").map((t, j) => <li key={j}>{t}</li>)}
              </L>
            </div>
          )
        }
        return b.text ? <p key={i}>{b.text}</p> : null
      })}
    </div>
  )
}
