import * as React from "react"

export type Theme = "light" | "dark" | "system"
const KEY = "pv-theme"

function resolve(t: Theme): "light" | "dark" {
  if (t !== "system") return t
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light"
}

export function applyTheme(t: Theme) {
  const root = document.documentElement
  const r = resolve(t)
  root.classList.toggle("dark", r === "dark")
  root.style.colorScheme = r
}

export function storedTheme(): Theme {
  try {
    const v = localStorage.getItem(KEY)
    return v === "light" || v === "dark" || v === "system" ? v : "system"
  } catch {
    return "system"
  }
}

const Ctx = React.createContext<{ theme: Theme; setTheme: (t: Theme) => void }>({ theme: "system", setTheme: () => {} })

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, set] = React.useState<Theme>(storedTheme)
  React.useEffect(() => {
    applyTheme(theme)
    if (theme !== "system") return
    const mq = window.matchMedia?.("(prefers-color-scheme: dark)")
    const on = () => applyTheme("system")
    mq?.addEventListener?.("change", on)
    return () => mq?.removeEventListener?.("change", on)
  }, [theme])
  const setTheme = React.useCallback((t: Theme) => {
    try { localStorage.setItem(KEY, t) } catch { /* storage unavailable */ }
    set(t)
  }, [])
  return <Ctx.Provider value={{ theme, setTheme }}>{children}</Ctx.Provider>
}

export const useTheme = () => React.useContext(Ctx)
