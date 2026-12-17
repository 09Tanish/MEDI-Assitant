// Display preferences (Phase 12): large-text mode and Simple/Detailed view. Stored on this device only.
// Simple and Detailed views carry the SAME information; Detailed adds method notes, raw values and tables inline.
import * as React from "react"

export type ViewMode = "simple" | "detailed"
const LARGE = "pv-large-text"
const VIEW = "pv-view-mode"

const read = (k: string) => { try { return localStorage.getItem(k) } catch { return null } }
const write = (k: string, v: string) => { try { localStorage.setItem(k, v) } catch { /* storage unavailable */ } }

export function applyLargeText(on: boolean) {
  document.documentElement.classList.toggle("pv-large-text", on)
}
export const storedLargeText = () => read(LARGE) === "1"
export const storedView = (): ViewMode => (read(VIEW) === "detailed" ? "detailed" : "simple")

interface Prefs { largeText: boolean; setLargeText: (v: boolean) => void; view: ViewMode; setView: (v: ViewMode) => void }
const Ctx = React.createContext<Prefs>({ largeText: false, setLargeText: () => {}, view: "simple", setView: () => {} })

export function PrefsProvider({ children }: { children: React.ReactNode }) {
  const [largeText, setL] = React.useState(storedLargeText)
  const [view, setV] = React.useState<ViewMode>(storedView)
  React.useEffect(() => applyLargeText(largeText), [largeText])
  const setLargeText = React.useCallback((v: boolean) => { write(LARGE, v ? "1" : "0"); setL(v) }, [])
  const setView = React.useCallback((v: ViewMode) => { write(VIEW, v); setV(v) }, [])
  return <Ctx.Provider value={{ largeText, setLargeText, view, setView }}>{children}</Ctx.Provider>
}
export const usePrefs = () => React.useContext(Ctx)
