// Help that needs no recognition (AI-04, RB-1). VITA misses some crisis messages, so both numbers are always on the
// page and never depend on what was typed. `lasting`: this conversation has shown emergency or crisis help once; it then
// stays prominent until the conversation ends (CAND-01) and cannot be closed. The same after a message that got no answer:
// nothing has checked it.
import { Phone } from "lucide-react"
import { useTexts } from "@/i18n/page"
import { shell } from "@/i18n/pages/shell"
import { cn } from "@/lib/utils"

const LINK = "inline-flex min-h-[44px] items-center justify-center gap-1.5 whitespace-nowrap rounded-full px-2 text-sm sm:px-3 font-bold"

export function HelpNow({ lasting, className }: { lasting?: boolean; className?: string }) {
  const { t } = useTexts(shell)
  return (
    <section aria-label={t("helpRegion")} data-testid="help-now" data-lasting={lasting ? "true" : undefined}
      className={cn("@container flex flex-wrap items-center justify-center gap-x-3 gap-y-0.5 px-2 py-1 sm:px-3 text-sm text-emergency-strong",
        lasting ? "rounded-xl border-2 border-emergency-strong bg-emergency-soft py-1.5" : "bg-emergency-soft", className)}>
      <span className="font-semibold">{t("needHelp")}{lasting && <span className="@max-lg:hidden"> {t("notExplain")}</span>}</span>
      <span className="flex flex-wrap justify-center gap-1 sm:gap-2">
        <a href="tel:112" className={cn(LINK, lasting ? "bg-emergency text-emergency-foreground" : "underline")}>
          {lasting && <Phone className="size-4 @max-lg:hidden" aria-hidden="true" />}{t("call112")}</a>
        <a href="tel:14416" className={cn(LINK, lasting ? "border-2 border-emergency-strong bg-card" : "underline")}>
          {t("teleManas")}</a>
      </span>
    </section>
  )
}

/** True from the first message of a conversation that got emergency or crisis help, or no answer at all. */
export const helpStays = (messages: { response?: { mode?: string; emergency?: unknown }; error?: string }[]) =>
  messages.some((m) => !!m.error || m.response?.mode === "emergency" || !!m.response?.emergency)
