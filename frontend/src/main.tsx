import React from "react"
import ReactDOM from "react-dom/client"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { setNonce } from "get-nonce"
import { App } from "./App"
import { applyTheme, storedTheme, ThemeProvider } from "./lib/theme"
import { applyLargeText, PrefsProvider, storedLargeText } from "./lib/prefs"
import "./styles/index.css"

applyTheme(storedTheme())
applyLargeText(storedLargeText()) // before first paint of React content (no inline script: CSP script-src 'self')

const root = document.getElementById("root")!
const page = root.dataset.page ?? "vita"
// Radix dialogs and menus lock page scroll with a small <style> element. Flask issues a per-request nonce that the
// CSP allows for that element only (style-src 'self' 'nonce-…'); no 'unsafe-inline'.
if (root.dataset.styleNonce) setNonce(root.dataset.styleNonce)
const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } })

ReactDOM.createRoot(root).render(
  <React.StrictMode>
    <QueryClientProvider client={qc}>
      <ThemeProvider><PrefsProvider><App page={page} /></PrefsProvider></ThemeProvider>
    </QueryClientProvider>
  </React.StrictMode>,
)
