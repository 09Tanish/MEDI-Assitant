// Catches a rendering error in one page so the person still sees what to do, and the emergency number (Phase 22, UX-19).
// The error text is not shown or sent anywhere: it could contain values from the record.
import * as React from "react"

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main className="mx-auto flex max-w-lg flex-col gap-3 p-6" role="alert">
        <h1 className="text-xl font-bold">This page could not be shown</h1>
        <p className="text-sm">Something went wrong while drawing the page. Your records were not changed.</p>
        <p className="text-sm">In an emergency call <a className="font-bold underline" href="tel:112">112</a>.
          Mental-health support: Tele-MANAS <a className="font-bold underline" href="tel:14416">14416</a>.</p>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="min-h-11 rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground"
            onClick={() => window.location.reload()}>Load the page again</button>
          <a className="inline-flex min-h-11 items-center rounded-md border px-4 text-sm font-medium" href="/overview">Go to Home</a>
        </div>
      </main>
    )
  }
}
