// UX-06: a link to the original source says, before it leaves the application, where it goes. The notice is part of the page (not a
// dialog), so 112 and 14416 stay reachable while it is open. Only http(s) addresses are ever offered.
import * as React from "react"
import { ExternalLink } from "lucide-react"
import { useI18n } from "@/lib/i18n"

export const webUrl = (u?: string | null) => (u && /^https?:\/\//i.test(u) ? u : null)

export function ExternalSource({ url, title }: { url?: string | null; title: string }) {
  const { t } = useI18n()
  const id = React.useId()
  const [open, setOpen] = React.useState(false)
  const safe = webUrl(url)
  if (!safe) return null
  return (
    <div className="min-w-0 text-sm">
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)}
        className="inline-flex min-h-11 items-center gap-1.5 text-left font-medium text-primary underline-offset-2 hover:underline">
        {t("source.original")}<span className="sr-only">: {title}</span><ExternalLink className="size-3.5 shrink-0" aria-hidden="true" />
      </button>
      <div id={id} hidden={!open} className="rounded-lg border bg-muted p-3">
        {open && <>
          <p>{t("source.leaving", { host: new URL(safe).host })}</p>
          <a href={safe} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center font-semibold
            text-primary underline break-all">{t("source.continue")}<span className="sr-only">: {title}</span></a>
        </>}
      </div>
    </div>
  )
}
