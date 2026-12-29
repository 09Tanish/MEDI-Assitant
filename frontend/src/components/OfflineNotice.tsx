// UX-09: every menu entry is a new page load, and without a connection the browser would replace this page, with its 112, by an
// error page of its own. So while there is no connection a link to another page of the application stays here and this
// notice takes the focus. Nothing of a page is stored on the device for this.
import * as React from "react"
import { useTexts } from "@/i18n/page"
import { shell } from "@/i18n/pages/shell"

const subscribe = (f: () => void) => {
  window.addEventListener("online", f); window.addEventListener("offline", f)
  return () => { window.removeEventListener("online", f); window.removeEventListener("offline", f) }
}

export function OfflineNotice() {
  const { t, rich } = useTexts(shell)
  const online = React.useSyncExternalStore(subscribe, () => navigator.onLine !== false)
  const box = React.useRef<HTMLDivElement>(null)
  React.useEffect(() => {
    if (online) return
    const stay = (e: MouseEvent) => {
      const a = e.target instanceof Element ? e.target.closest<HTMLAnchorElement>("a[href]") : null
      const href = a?.getAttribute("href") ?? ""
      if (!a || !href.startsWith("/") || href.startsWith("//")) return      // tel: and links inside the page still work
      e.preventDefault(); box.current?.focus(); box.current?.scrollIntoView?.({ block: "nearest" })
    }
    document.addEventListener("click", stay, true)
    return () => document.removeEventListener("click", stay, true)
  }, [online])
  if (online) return null
  const tel = (n: string) => <a className="inline-block py-1 font-bold underline" href={`tel:${n}`}>{n}</a>
  return (
    <div ref={box} role="alert" tabIndex={-1} data-testid="offline" className="sticky top-0 z-50 border-b-2 border-status-high bg-card px-4 py-2 text-center text-sm text-foreground">
      <p className="font-semibold">{t("offline")}</p>
      <p>{rich("offlineHelp", { call: tel("112"), manas: tel("14416") })}</p>
    </div>
  )
}
