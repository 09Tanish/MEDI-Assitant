// Catches a rendering error in one page so the person still sees what to do, and the emergency number (Phase 22, UX-19).
// The error text is not shown or sent anywhere: it could contain values from the record.
import * as React from "react"
import { pageText } from "@/i18n/page"
import { pageFrame } from "@/i18n/pages/pageFrame"

// English and no hooks: this must still draw when anything else, the providers included, has failed.
const text = (key: keyof typeof pageFrame.texts) => pageText(pageFrame, key, "en").text

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() {
    if (!this.state.failed) return this.props.children
    const phones: Record<string, React.ReactNode> = {
      "{emergency}": <a className="font-bold underline" href="tel:112">112</a>,
      "{telemanas}": <a className="font-bold underline" href="tel:14416">14416</a>,
    }
    return (
      <main className="mx-auto flex max-w-lg flex-col gap-3 p-6" role="alert">
        <h1 className="text-xl font-bold">{text("crashTitle")}</h1>
        <p className="text-sm">{text("crashBody")}</p>
        <p className="text-sm">{text("crashHelp").split(/(\{\w+\})/).map((part, i) =>
          <React.Fragment key={i}>{phones[part] ?? part}</React.Fragment>)}</p>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="min-h-11 rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground"
            onClick={() => window.location.reload()}>{text("reload")}</button>
          <a className="inline-flex min-h-11 items-center rounded-md border px-4 text-sm font-medium" href="/overview">{text("home")}</a>
        </div>
      </main>
    )
  }
}
