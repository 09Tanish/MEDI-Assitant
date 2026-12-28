import * as React from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { AccountSecurity } from "@/components/AccountSecurity"
import { AppShell } from "@/components/shell/AppShell"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { api, ApiError } from "@/lib/api"
import { type Theme, useTheme } from "@/lib/theme"
import type { User } from "@/lib/types"
import { type ViewMode, usePrefs } from "@/lib/prefs"

interface Purpose { purpose: string; title: string; notice: string; notice_version: string; requires: string[]
  available: boolean }
export interface MyConsents { status: Record<string, { granted: boolean; current_notice_version: string }> }

const SHOWN = ["health_data_storage", "personalized_ai", "conversation_memory", "health_tracking",
  "medical_history_storage", "lab_report_processing", "care_planning"]

export function SettingsPage({ user }: { user: User }) {
  const qc = useQueryClient()
  const { theme, setTheme } = useTheme()
  const { view, setView, largeText, setLargeText } = usePrefs()
  const purposes = useQuery({ queryKey: ["purposes"], queryFn: () => api<{ purposes: Purpose[] }>("GET", "/consents/purposes") })
  const mine = useQuery({ queryKey: ["my-consents"], queryFn: () => api<MyConsents>("GET", "/me/consents") })
  const [error, setError] = React.useState<string | null>(null)
  const [pendingWithdraw, setPendingWithdraw] = React.useState<Purpose | null>(null)
  const [done, setDone] = React.useState<string | null>(null)
  const refresh = () => {
    for (const k of ["my-consents", "vita-status", "vita-context", "vita-conversations", "completeness"])
      qc.invalidateQueries({ queryKey: [k] })
  }
  const grant = async (p: Purpose) => {
    setError(null)
    try {
      await api("POST", "/me/consents", { purpose: p.purpose, notice_version: p.notice_version, granted: true })
      setDone(`Consent given: ${p.title}.`)
      refresh()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not record consent.")
    }
  }
  const withdraw = async (p: Purpose) => {
    setError(null)
    try {
      await api("POST", `/me/consents/${p.purpose}/withdraw`)
      setDone(`Consent withdrawn: ${p.title}. The information it covered has been deleted.`)
      refresh()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not withdraw consent.")
    }
  }
  const byKey = new Map((purposes.data?.purposes ?? []).map((p) => [p.purpose, p]))
  return (
    <AppShell current="settings" title="Settings" user={user}>
      <div className="mx-auto flex max-w-3xl flex-col gap-6 px-3 py-6 sm:px-6">
        <h1 className="text-2xl font-bold tracking-tight">Settings and privacy</h1>
        <div aria-live="polite" className="empty:hidden">
          {done && <p className="rounded-lg bg-info p-3 text-sm text-info-foreground">{done}</p>}
          {error && <p className="rounded-lg bg-caution p-3 text-sm text-caution-foreground" role="alert">{error}</p>}
        </div>
        <Card>
          <CardHeader><CardTitle>Display</CardTitle><CardDescription>Theme, view and text size. Saved on this device only.</CardDescription></CardHeader>
          <CardContent>
            <fieldset className="flex flex-wrap gap-2">
              <legend className="sr-only">Theme</legend>
              {(["light", "dark", "system"] as Theme[]).map((t) => (
                <Button key={t} variant={theme === t ? "default" : "outline"} className="min-h-11 capitalize"
                  aria-pressed={theme === t} onClick={() => setTheme(t)}>{t}</Button>
              ))}
            </fieldset>
            <fieldset className="mt-5 flex flex-col gap-2">
              <legend className="text-sm font-semibold">How results are shown</legend>
              <p className="text-xs text-muted-foreground">Both views show the same information. Detailed view opens method notes
                and the table behind every chart by default.</p>
              <div className="flex flex-wrap gap-2">
                {(["simple", "detailed"] as ViewMode[]).map((v) => (
                  <Button key={v} variant={view === v ? "default" : "outline"} className="min-h-11 capitalize"
                    aria-pressed={view === v} onClick={() => setView(v)}>{v} view</Button>))}
              </div>
            </fieldset>
            <div className="mt-5 flex items-center justify-between gap-4">
              <div><Label htmlFor="large-text" className="text-sm font-semibold">Larger text</Label>
                <p id="large-text-d" className="text-xs text-muted-foreground">Increases the text size on every page.</p></div>
              <Switch id="large-text" aria-describedby="large-text-d" checked={largeText} onCheckedChange={setLargeText} />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Consents</CardTitle>
            <CardDescription>Nothing is switched on for you. Withdrawing a consent deletes the information it covers,
              and anything that depends on it. Notice wording is a draft pending legal review.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col divide-y">
            {SHOWN.map((k) => {
              const p = byKey.get(k)
              if (!p) return null
              const granted = mine.data?.status[k]?.granted ?? false
              const id = `consent-${k}`
              return (
                <div key={k} className="flex items-start justify-between gap-4 py-4 first:pt-0 last:pb-0">
                  <div className="min-w-0">
                    <Label htmlFor={id} className="text-sm font-semibold">{p.title}</Label>
                    <p id={`${id}-d`} className="mt-1 text-xs leading-relaxed text-muted-foreground">{p.notice}</p>
                    {p.requires.length > 0 && <p className="mt-1 text-xs text-muted-foreground">Requires: {p.requires
                      .map((r) => byKey.get(r)?.title ?? r).join(", ")}</p>}
                  </div>
                  <Switch id={id} className="mt-1" aria-describedby={`${id}-d`} checked={granted}
                    disabled={mine.isLoading || !p.available}
                    onCheckedChange={(on) => (on ? grant(p) : setPendingWithdraw(p))} />
                </div>
              )
            })}
          </CardContent>
        </Card>
        <AccountSecurity user={user} say={(s) => { setError(null); setDone(s) }} />
        <Card>
          <CardHeader><CardTitle>More privacy controls</CardTitle></CardHeader>
          <CardContent className="text-sm">
            <p className="text-muted-foreground">Delete individual VITA conversations from the conversation list on the
              VITA page. To download a copy of your data, or to delete your account, open My Data.</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button asChild className="min-h-11"><a href="/my-data">My Data: download or delete</a></Button>
              <Button asChild variant="outline" className="min-h-11"><a href="/vita">VITA conversations</a></Button>
              <Button asChild variant="outline" className="min-h-11"><a href="/health-profile">Health profile</a></Button>
            </div>
          </CardContent>
        </Card>
      </div>
      <Dialog open={!!pendingWithdraw} onOpenChange={(o) => !o && setPendingWithdraw(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Withdraw “{pendingWithdraw?.title}”?</DialogTitle>
            <DialogDescription>The information this consent covers will be deleted, together with anything that
              depends on it. This cannot be undone.</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose asChild><Button variant="outline">Keep</Button></DialogClose>
            <Button variant="destructive" onClick={() => {
              if (pendingWithdraw) withdraw(pendingWithdraw)
              setPendingWithdraw(null)
            }}>Withdraw and delete</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </AppShell>
  )
}
