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
import { allowedLanguages, LANGUAGES, useI18n } from "@/lib/i18n"
import { type Theme, useTheme } from "@/lib/theme"
import type { User } from "@/lib/types"
import { type ViewMode, usePrefs } from "@/lib/prefs"
import { useTexts } from "@/i18n/page"
import { settings } from "@/i18n/pages/settings"

interface Purpose { purpose: string; title: string; notice: string; notice_version: string; requires: string[]
  available: boolean }
export interface MyConsents { status: Record<string, { granted: boolean; current_notice_version: string }> }

const SHOWN = ["health_data_storage", "personalized_ai", "conversation_memory", "health_tracking",
  "medical_history_storage", "lab_report_processing", "care_planning"]

/** The same choice as in the header menu; here so that it can be found by its heading (U-11). */
function LanguageCard() {
  const { t } = useTexts(settings)
  const { lang, setLang, t: menu } = useI18n()
  const allowed = allowedLanguages()
  return (
    <Card>
      <CardHeader><CardTitle><h2>{t("language")}</h2></CardTitle></CardHeader>
      <CardContent className="text-sm">
        {allowed.length < 2 ? <p className="text-muted-foreground">{t("englishOnly")}</p> : <>
          <fieldset className="flex flex-wrap gap-2">
            <legend className="sr-only">{menu("lang.title")}</legend>
            {allowed.map((l) => <Button key={l} variant={lang === l ? "default" : "outline"} className="min-h-11" aria-pressed={lang === l}
              onClick={() => setLang(l)}><span lang={l}>{LANGUAGES[l].name}</span>
              {l !== "en" && <span className="text-xs">({LANGUAGES[l].english}, {menu("lang.draft")})</span>}</Button>)}
          </fieldset>
          {/* The limits of a translation stay visible, not behind a click. */}
          <p className="mt-2 text-muted-foreground" lang={lang}>{menu("lang.notice")}</p>
        </>}
      </CardContent>
    </Card>
  )
}

export function SettingsPage({ user }: { user: User }) {
  const { t } = useTexts(settings)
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
      setDone(t("consentGiven", { title: p.title }))
      refresh()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("recordFailed"))
    }
  }
  const withdraw = async (p: Purpose) => {
    setError(null)
    try {
      await api("POST", `/me/consents/${p.purpose}/withdraw`)
      setDone(t("consentWithdrawn", { title: p.title }))
      refresh()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("withdrawFailed"))
    }
  }
  const byKey = new Map((purposes.data?.purposes ?? []).map((p) => [p.purpose, p]))
  return (
    <AppShell current="settings" title={t("page")} user={user}>
      <div className="mx-auto flex max-w-3xl flex-col gap-6 px-3 py-6 sm:px-6">
        <h1 className="text-2xl font-bold tracking-tight">{t("title")}</h1>
        <div aria-live="polite" className="empty:hidden">
          {done && <p className="rounded-lg bg-info p-3 text-sm text-info-foreground">{done}</p>}
          {error && <p className="rounded-lg bg-caution p-3 text-sm text-caution-foreground" role="alert">{error}</p>}
        </div>
        <Card>
          <CardHeader><CardTitle><h2>{t("display")}</h2></CardTitle><CardDescription>{t("displayText")}</CardDescription></CardHeader>
          <CardContent>
            <fieldset className="flex flex-wrap gap-2">
              <legend className="sr-only">{t("theme")}</legend>
              {(["light", "dark", "system"] as Theme[]).map((v) => (
                <Button key={v} variant={theme === v ? "default" : "outline"} className="min-h-11 capitalize"
                  aria-pressed={theme === v} onClick={() => setTheme(v)}>{t(v)}</Button>
              ))}
            </fieldset>
            <fieldset className="mt-5 flex flex-col gap-2">
              <legend className="text-sm font-semibold">{t("resultsShown")}</legend>
              <p className="text-xs text-muted-foreground">{t("viewsText")}</p>
              <div className="flex flex-wrap gap-2">
                {(["simple", "detailed"] as ViewMode[]).map((v) => (
                  <Button key={v} variant={view === v ? "default" : "outline"} className="min-h-11 capitalize"
                    aria-pressed={view === v} onClick={() => setView(v)}>{t(`${v}View`)}</Button>))}
              </div>
            </fieldset>
            <div className="mt-5 flex items-center justify-between gap-4">
              <div><Label htmlFor="large-text" className="text-sm font-semibold">{t("largerText")}</Label>
                <p id="large-text-d" className="text-xs text-muted-foreground">{t("largerTextText")}</p></div>
              <Switch id="large-text" aria-describedby="large-text-d" checked={largeText} onCheckedChange={setLargeText} />
            </div>
          </CardContent>
        </Card>
        <LanguageCard />
        <Card>
          <CardHeader>
            <CardTitle><h2>{t("consents")}</h2></CardTitle>
            <CardDescription>{t("consentsText")}</CardDescription>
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
                    {p.requires.length > 0 && <p className="mt-1 text-xs text-muted-foreground">{t("requires", { names: p.requires
                      .map((r) => byKey.get(r)?.title ?? r).join(", ") })}</p>}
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
          <CardHeader><CardTitle><h2>{t("privacyControls")}</h2></CardTitle></CardHeader>
          <CardContent className="text-sm">
            <p className="text-muted-foreground">{t("privacyText")}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button asChild className="min-h-11"><a href="/my-data">{t("myData")}</a></Button>
              <Button asChild variant="outline" className="min-h-11"><a href="/vita">{t("conversations")}</a></Button>
              <Button asChild variant="outline" className="min-h-11"><a href="/health-profile">{t("profile")}</a></Button>
            </div>
          </CardContent>
        </Card>
      </div>
      <Dialog open={!!pendingWithdraw} onOpenChange={(o) => !o && setPendingWithdraw(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("withdrawTitle", { title: pendingWithdraw?.title ?? "" })}</DialogTitle>
            <DialogDescription>{t("withdrawText")}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose asChild><Button variant="outline">{t("keep")}</Button></DialogClose>
            <Button variant="destructive" onClick={() => {
              if (pendingWithdraw) withdraw(pendingWithdraw)
              setPendingWithdraw(null)
            }}>{t("withdrawButton")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </AppShell>
  )
}
