import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { AlertCircle, History, Lock, PanelRight, PanelRightClose, RotateCcw, Sparkles } from "lucide-react"
import { AppShell } from "@/components/shell/AppShell"
import { HelpNow, helpStays } from "@/components/HelpNow"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { stateOf, STATES } from "@/components/vita/AnswerState"
import { AssistantMessage } from "@/components/vita/AssistantMessage"
import { Composer, MAX_CHARS } from "@/components/vita/Composer"
import { ContextPanel } from "@/components/vita/ContextPanel"
import { ConversationList } from "@/components/vita/ConversationList"
import { api, ApiError } from "@/lib/api"
import { useI18n } from "@/lib/i18n"
import type { ContextPanel as Ctx, Conversation, StoredMessage, User, VitaResponse, VitaStatus, VitaTool }
  from "@/lib/types"
import { cn } from "@/lib/utils"

interface Msg { key: string; role: "user" | "assistant"; text?: string; response?: VitaResponse; error?: string
  pending?: boolean; question?: string }

// PO-07: says what this server really uses. Unreviewed sources are possible in development only.
const sourcesText = (s?: VitaStatus["sources"]) => s?.unreviewed_allowed
  ? "Development: answers may quote sources that no clinician has reviewed; these are labelled."
  : s?.approved === 0 ? "No source has been clinically reviewed yet, so general questions are not answered."
    : "Answers quote only sources that a clinician has approved."

let seq = 0
// Contextual actions link here as /vita?ask=<question> (?q= means the same). The text is only placed in the composer: the person
// sends it, and from there it takes the same path as a typed question. It is not cut shorter than a typed one may be (UX-06):
// a cut could drop the words that make it an emergency. One character over the limit keeps "too long" visible.
const askParam = () => {
  try {
    const p = new URLSearchParams(window.location.search)
    return (p.get("ask") ?? p.get("q") ?? "").slice(0, MAX_CHARS + 1)
  } catch { return "" }
}
// "Use my records" switched off stays off on this browser until switched on again, so a link (a new page load) never turns it
// back on by itself (UX-06). Only the choice is kept, never a question or a value.
const offKey = (id: string) => `pv-vita-records-off:${id}`
const recordsOn = (id: string) => { try { return localStorage.getItem(offKey(id)) !== "1" } catch { return true } }
const key = () => `m${++seq}`

function UserBubble({ text }: { text: string }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[85%] rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-[15px] whitespace-pre-wrap
        text-primary-foreground break-words">{text}</p>
    </div>
  )
}

function Thinking() {
  return (
    <div className="flex items-center gap-3 text-sm text-muted-foreground" role="status">
      <span className="flex size-8 items-center justify-center rounded-full bg-brand-gradient text-white" aria-hidden="true">
        <Sparkles className="size-4" /></span>
      <span className="flex gap-1" aria-hidden="true">
        <span className="size-2 animate-pulse rounded-full bg-primary/60" />
        <span className="size-2 animate-pulse rounded-full bg-primary/60 [animation-delay:150ms]" />
        <span className="size-2 animate-pulse rounded-full bg-primary/60 [animation-delay:300ms]" />
      </span>
      <span>VITA is checking safety and sources…</span>
    </div>
  )
}

function Welcome({ status, onPick }: { status?: VitaStatus; onPick: (t: string) => void }) {
  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center px-2 py-8 text-center sm:py-14">
      <span className="flex size-14 items-center justify-center rounded-2xl bg-brand-gradient text-white shadow-lg"
        aria-hidden="true"><Sparkles className="size-7" /></span>
      <h1 className="mt-4 text-2xl font-bold tracking-tight sm:text-3xl">Ask <span className="text-brand-gradient">VITA</span></h1>
      <p className="mt-2 max-w-lg text-sm text-muted-foreground">
        General health information quoted from {status?.sources?.unreviewed_allowed ? "stored sources that are not yet clinically reviewed"
          : "clinically reviewed sources"}, with citations, and explanations of your own records
        exactly as you recorded them. VITA does not diagnose, prescribe or decide whether a result is normal.</p>
      {status && !status.personal.available && (
        <p className="mt-3 flex items-start gap-2 rounded-lg bg-muted px-3 py-2 text-left text-xs text-muted-foreground">
          <Lock className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />{status.personal.message}</p>
      )}
      <div className="mt-6 grid w-full grid-cols-1 gap-2 sm:grid-cols-2">
        {(status?.suggestions ?? []).map((s) => (
          <button key={s.text} type="button" onClick={() => onPick(s.text)}
            className="flex min-h-14 items-center gap-2 rounded-xl border bg-card px-4 py-3 text-left text-sm font-medium
              transition-colors hover:border-primary/50 hover:bg-accent">
            {s.personal && <Lock className="size-4 shrink-0 text-primary" aria-label="Uses your records" />}
            <span>{s.text}</span>
          </button>
        ))}
      </div>
    </div>
  )
}

export function VitaPage({ user }: { user: User }) {
  const qc = useQueryClient()
  const { t } = useI18n()
  const status = useQuery({ queryKey: ["vita-status"], queryFn: () => api<VitaStatus>("GET", "/vita/status") })
  const memory = status.data?.memory.available ?? false
  const personalAvailable = status.data?.personal.available ?? false
  const convs = useQuery({ queryKey: ["vita-conversations"], enabled: memory,
    queryFn: () => api<{ conversations: Conversation[] }>("GET", "/vita/conversations") })
  const [ctxOpen, setCtxOpen] = React.useState(() => {
    try { return localStorage.getItem("pv-vita-context") !== "0" } catch { return true }
  })
  const ctx = useQuery({ queryKey: ["vita-context"], queryFn: () => api<Ctx>("GET", "/vita/context") })
  const toolList = useQuery({ queryKey: ["vita-tools"],
    queryFn: () => api<{ tools: VitaTool[] }>("GET", "/vita/tools") })
  const [messages, setMessages] = React.useState<Msg[]>([])
  const [active, setActive] = React.useState<string | null>(null)
  const [personal, setPersonalState] = React.useState(() => recordsOn(user.id))
  const setPersonal = (on: boolean) => {
    setPersonalState(on)
    try {
      if (on) localStorage.removeItem(offKey(user.id))
      else localStorage.setItem(offKey(user.id), "1")
    } catch { /* storage unavailable: the choice lasts as long as the page */ }
  }
  const [historyDrawer, setHistoryDrawer] = React.useState(false)
  const [ctxDrawer, setCtxDrawer] = React.useState(false)
  const [announce, setAnnounce] = React.useState("")
  const lastRef = React.useRef<HTMLDivElement>(null)

  // Scroll the page itself to the newest message. Not scrollIntoView: while a drawer's scroll lock is active, mobile
  // browsers satisfy scrollIntoView by panning the visual viewport, which pushes the sticky header off-screen.
  // Runs again once the history drawer has closed and the lock is released.
  React.useEffect(() => {
    if (historyDrawer || !messages.length) return      // an empty chat opens at its top
    const last = messages[messages.length - 1]
    // PO-03: emergency guidance is shown from its start, so "Call 112" is visible however long the text below it is.
    const urgent = !!(last?.response?.emergency || last?.response?.emergency_banner)
    const id = window.setTimeout(() => {
      const start = urgent ? lastRef.current : null
      if (!start) { window.scrollTo({ top: document.documentElement.scrollHeight }); return }
      const header = document.querySelector("header")?.getBoundingClientRect().height ?? 0
      window.scrollTo({ top: Math.max(0, start.getBoundingClientRect().top + window.scrollY - header - 12) })
      if (last?.response?.emergency) start.querySelector<HTMLElement>("[data-testid=emergency-panel]")?.focus({ preventScroll: true })
    }, 50)
    return () => window.clearTimeout(id)
  }, [messages, historyDrawer])

  const send = useMutation({
    mutationFn: (q: { text: string; pendingKey: string }) => api<VitaResponse>("POST", "/vita/messages", {
      // before the status has arrived, the person's own choice is sent; the server checks consent and gates in any case
      message: q.text, use_personal_context: personal && (status.data ? personalAvailable : true),
      ...(active ? { conversation_id: active } : {}),
    }),
    onSuccess: (r, q) => {
      setMessages((m) => m.map((x) => x.key === q.pendingKey ? { key: x.key, role: "assistant", response: r,
        question: q.text } : x))
      if (r.conversation) {
        setActive(r.conversation.id)
        qc.invalidateQueries({ queryKey: ["vita-conversations"] })
      }
      const state = stateOf(r.answer_state)
      setAnnounce(r.mode === "emergency" ? "Emergency information shown. Call 112."
        : state ? t("vita.announce", { state: t(STATES[state].key) }) : "VITA answered.")
    },
    onError: (e, q) => {
      const msg = e instanceof ApiError && e.status === 429 ? "Too many messages. Please wait a moment. In an emergency call 112."
        : e instanceof ApiError && e.status === 401 ? "Your session has ended. Please sign in again. In an emergency call 112."
        : e instanceof ApiError && e.code === "knowledge_loading" ? "VITA is preparing its library. Try again in a minute. In an emergency call 112."
        : "VITA could not answer just now. In an emergency call 112."
      setMessages((m) => m.map((x) => x.key === q.pendingKey ? { key: x.key, role: "assistant", error: msg,
        question: q.text } : x))
      setAnnounce(msg)
    },
  })

  const ask = (text: string) => {
    const pendingKey = key()
    setMessages((m) => [...m, { key: key(), role: "user", text }, { key: pendingKey, role: "assistant", pending: true }])
    setAnnounce("VITA is answering.")
    send.mutate({ text, pendingKey })
  }

  const retry = (q?: string) => { if (q) ask(q) }

  const openConversation = async (id: string) => {
    setHistoryDrawer(false)
    try {
      const c = await api<{ messages: StoredMessage[] }>("GET", `/vita/conversations/${id}`)
      setActive(id)
      let lastQ: string | undefined
      setMessages(c.messages.map((m) => {
        if (m.role === "user") { lastQ = m.text; return { key: key(), role: "user", text: m.text } }
        return { key: key(), role: "assistant", response: m.response, question: lastQ }
      }))
    } catch {
      setAnnounce("That conversation could not be opened.")
    }
  }
  const newChat = () => { setActive(null); setMessages([]); setHistoryDrawer(false) }
  const rename = async (id: string, title: string) => {
    await api("PATCH", `/vita/conversations/${id}`, { title })
    qc.invalidateQueries({ queryKey: ["vita-conversations"] })
  }
  const remove = async (id: string) => {
    await api("DELETE", `/vita/conversations/${id}`)
    if (id === active) newChat()
    qc.invalidateQueries({ queryKey: ["vita-conversations"] })
  }
  const removeAll = async () => {
    await api("DELETE", "/vita/conversations")
    newChat()
    qc.invalidateQueries({ queryKey: ["vita-conversations"] })
  }
  const toggleCtx = () => setCtxOpen((o) => {
    try { localStorage.setItem("pv-vita-context", o ? "0" : "1") } catch { /* ignore */ }
    return !o
  })

  const list = (
    <ConversationList items={convs.data?.conversations ?? []} activeId={active} memory={memory}
      retentionDays={status.data?.memory.retention_days ?? 90} loading={convs.isLoading}
      onSelect={openConversation} onNew={newChat} onRename={rename} onDelete={remove} onDeleteAll={removeAll} />
  )

  const actions = (
    <>
      <Button variant="ghost" size="icon" className="size-11 lg:hidden" aria-label="Conversation history"
        onClick={() => setHistoryDrawer(true)}><History aria-hidden="true" /></Button>
      <Button variant="ghost" size="icon" className="size-11 xl:hidden" aria-label="Show your health context"
        onClick={() => setCtxDrawer(true)}><PanelRight aria-hidden="true" /></Button>
      <Button variant="ghost" size="icon" className="hidden size-11 xl:inline-flex" aria-expanded={ctxOpen}
        aria-controls="vita-context" aria-label={ctxOpen ? "Hide your health context" : "Show your health context"}
        onClick={toggleCtx}>{ctxOpen ? <PanelRightClose aria-hidden="true" /> : <PanelRight aria-hidden="true" />}</Button>
    </>
  )

  const busy = send.isPending
  return (
    <AppShell current="vita" title="VITA AI" user={user} actions={actions} fullHeight>
      <div className="flex min-h-0 flex-1">
        <aside aria-label="Conversations" className="hidden w-72 shrink-0 border-r bg-card/40 lg:block">
          <div className="sticky top-16 h-[calc(100dvh-4rem)]">{list}</div>
        </aside>
        <section aria-label="Chat with VITA" className="flex min-w-0 flex-1 flex-col">
          <div className="flex-1 px-3 py-4 sm:px-6">
            <div className="mx-auto flex max-w-3xl flex-col gap-6">
              {messages.length === 0 ? <Welcome status={status.data} onPick={ask} /> : messages.map((m, i) => {
                if (m.role === "user") return <UserBubble key={m.key} text={m.text ?? ""} />
                if (m.pending) return <Thinking key={m.key} />
                if (m.error) return (
                  <div key={m.key} className="flex items-start gap-2 rounded-lg border border-caution-foreground/30
                    bg-caution p-3 text-sm text-caution-foreground" role="alert">
                    <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                    <div className="flex-1">{m.error}</div>
                    <Button size="sm" variant="outline" onClick={() => retry(m.question)}><RotateCcw aria-hidden="true" />
                      Retry</Button>
                  </div>
                )
                return m.response ? <div key={m.key} ref={i === messages.length - 1 ? lastRef : undefined}><AssistantMessage
                  r={m.response} idPrefix={m.key} onRetry={m.question ? () => retry(m.question) : undefined}
                  onAsk={busy ? undefined : ask} /></div> : null
              })}
            </div>
          </div>
          <div className="sticky bottom-14 border-t bg-background/95 px-3 pt-3 pb-3 backdrop-blur lg:bottom-0 sm:px-6">
            <div className="mx-auto max-w-3xl">
              <HelpNow lasting={helpStays(messages)} className="mb-2 rounded-xl" />
              <Composer onSend={ask} busy={busy} personal={personal} setPersonal={setPersonal}
                personalAvailable={personalAvailable} offReason={status.data?.personal.reason} initialText={askParam()} />
              <p className="mt-2 text-center text-sm text-muted-foreground">
                {status.data?.generation.mode === "extractive"
                  ? `${sourcesText(status.data.sources)} No generative model writes medical text. `
                  : ""}{memory ? "This conversation is saved (encrypted)." : "Not saved: conversation memory is off."}
              </p>
            </div>
          </div>
        </section>
        <aside id="vita-context" aria-label="Your health context" className={cn("hidden w-80 shrink-0 border-l bg-card/40",
          ctxOpen && "xl:block")}>
          <div className="sticky top-16 h-[calc(100dvh-4rem)] overflow-y-auto">
            <h2 className="border-b px-4 py-3 text-sm font-semibold">Your health context</h2>
            <ContextPanel data={ctx.data} loading={ctx.isLoading} tools={toolList.data?.tools} />
          </div>
        </aside>
      </div>
      <div className="sr-only" aria-live="polite" role="status">{announce}</div>

      <Sheet open={historyDrawer} onOpenChange={setHistoryDrawer}>
        <SheetContent side="left" className="w-[85vw] max-w-xs p-0">
          <SheetHeader className="border-b"><SheetTitle>Conversations</SheetTitle>
            <SheetDescription className="sr-only">Saved VITA conversations</SheetDescription></SheetHeader>
          {list}
        </SheetContent>
      </Sheet>
      <Sheet open={ctxDrawer} onOpenChange={setCtxDrawer}>
        <SheetContent side="right" className="w-[90vw] max-w-sm overflow-y-auto p-0">
          <SheetHeader className="border-b"><SheetTitle>Your health context</SheetTitle>
            <SheetDescription>What VITA could use from your own records</SheetDescription></SheetHeader>
          <ContextPanel data={ctx.data} loading={ctx.isLoading} tools={toolList.data?.tools} />
        </SheetContent>
      </Sheet>
    </AppShell>
  )
}
