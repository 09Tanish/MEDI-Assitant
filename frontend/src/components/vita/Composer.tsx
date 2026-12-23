import * as React from "react"
import { ArrowUp, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"

export const MAX_CHARS = 1000

export function Composer({ onSend, busy, personal, setPersonal, personalAvailable, offReason, initialText }: {
  onSend: (text: string) => void; busy: boolean; personal: boolean; setPersonal: (v: boolean) => void
  personalAvailable: boolean; offReason?: string | null; initialText?: string
}) {
  // A contextual "Ask VITA" link (Phase 12) only PRE-FILLS the question; the person reads it and presses Send.
  const [text, setText] = React.useState(initialText ?? "")
  const ref = React.useRef<HTMLTextAreaElement>(null)
  const send = () => {
    const t = text.trim()
    if (!t || busy || t.length > MAX_CHARS) return
    onSend(t)
    setText("")
    ref.current?.focus()
  }
  const over = text.length > MAX_CHARS
  return (
    <form className="rounded-xl border bg-card p-2 shadow-sm focus-within:border-ring" onSubmit={(e) => {
      e.preventDefault()
      send()
    }}>
      <Label htmlFor="vita-input" className="sr-only">Message VITA</Label>
      <Textarea id="vita-input" ref={ref} value={text} onChange={(e) => setText(e.target.value)} rows={2}
        placeholder="Ask about a health topic or your own records…" aria-describedby="vita-input-help"
        aria-invalid={over || undefined}
        className="max-h-48 min-h-12 resize-none border-0 bg-transparent text-base shadow-none focus-visible:ring-0
          dark:bg-transparent"
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault()
            send()
          }
        }} />
      <div className="flex flex-wrap items-center justify-between gap-2 px-1 pt-1">
        {/* the whole label is the touch target (>= 44px), not only the small switch */}
        <label htmlFor="vita-personal" className="flex min-h-11 cursor-pointer items-center gap-2 rounded-md pr-2
          text-xs text-muted-foreground has-[:disabled]:cursor-not-allowed">
          <Switch id="vita-personal" checked={personal && personalAvailable} disabled={!personalAvailable}
            onCheckedChange={setPersonal} aria-describedby="vita-personal-help" />
          <span>Use my records{!personalAvailable && (offReason?.startsWith("release_gate:")
            ? " (not available yet)" : " (off: consent needed)")}</span>
          <span id="vita-personal-help" className="sr-only">When on, VITA may read only the records your question needs.
            When off, it does not read your records.</span>
        </label>
        <div className="ml-auto flex items-center gap-2">
          <span id="vita-input-help" className={over ? "text-xs font-medium text-destructive dark:text-emergency-strong"
            : "sr-only text-xs text-muted-foreground sm:not-sr-only"} aria-live="polite">
            {over ? `${text.length}/${MAX_CHARS} — too long` : "Enter to send · Shift+Enter for a new line"}</span>
          <Button type="submit" size="icon" className="size-11 rounded-full" disabled={busy || !text.trim() || over}
            aria-label={busy ? "VITA is answering" : "Send message"}>
            {busy ? <Loader2 className="animate-spin" aria-hidden="true" /> : <ArrowUp aria-hidden="true" />}
          </Button>
        </div>
      </div>
    </form>
  )
}
