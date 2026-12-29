// Second sign-in step of staff accounts: a code from an authenticator app. Used during sign-in and in Settings.
import * as React from "react"
import { AccountFrame, CodeField, FormError, useSubmit } from "@/components/AccountFrame"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"
import { useTexts } from "@/i18n/page"
import { account } from "@/i18n/pages/account"

export interface Setup { secret: string; uri: string; qr_png: string | null }

export function EnterCode({ onDone, button }: { onDone: () => void; button?: string }) {
  const { t } = useTexts(account)
  const [recovery, setRecovery] = React.useState(false)
  const [code, setCode] = React.useState("")
  const form = useSubmit(async () => {
    try { await api("POST", "/auth/second-factor/verify", { [recovery ? "recovery_code" : "code"]: code }) } finally { setCode("") }
    onDone()
  })
  return (
    <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
      {recovery
        ? <CodeField key="r" id="recovery-code" label={t("recoveryCode")} hint={t("recoveryHint")} value={code} onChange={setCode} />
        : <CodeField key="c" id="app-code" label={t("appCode")} hint={t("appCodeHint")} digits value={code} onChange={setCode} />}
      <FormError>{form.error}</FormError>
      <Button type="submit" className="min-h-11" disabled={form.busy}>{button ?? t("continue")}</Button>
      <Button type="button" variant="link" className="min-h-11" onClick={() => { setRecovery(!recovery); setCode("") }}>
        {recovery ? t("useApp") : t("useRecovery")}</Button>
    </form>
  )
}

/** `as`: the heading level that fits where the codes are shown (its own page, or a part of Settings). */
export function RecoveryCodes({ codes, onDone, as: Heading = "h2" }: { codes: string[]; onDone: () => void; as?: "h2" | "h4" }) {
  const { t } = useTexts(account)
  const box = React.useRef<HTMLHeadingElement>(null)
  React.useEffect(() => box.current?.focus(), [])
  return (
    <div className="flex flex-col gap-3">
      <Heading ref={box} tabIndex={-1} className="font-semibold outline-none">{t("keepCodes")}</Heading>
      <p className="text-sm text-muted-foreground">{t("codesText")}</p>
      <ul className="grid gap-1 rounded-lg border bg-muted p-3 font-mono text-sm" aria-label={t("recoveryCodes")}>
        {codes.map((c) => <li key={c} className="break-all">{c}</li>)}</ul>
      <Button className="min-h-11" onClick={onDone}>{t("savedCodes")}</Button>
    </div>
  )
}

/** `replace`: inside a session that has just given the present factor; no setup code is needed then. */
export function SetUpApp({ replace, onHold, onDone, as }: { replace?: boolean; onHold?: () => void; onDone: () => void
  as?: "h2" | "h4" }) {
  const { t } = useTexts(account)
  const [setupCode, setSetupCode] = React.useState("")
  const [setup, setSetup] = React.useState<Setup | null>(null)
  const [code, setCode] = React.useState("")
  const [codes, setCodes] = React.useState<string[] | null>(null)
  const permission = replace ? {} : { setup_code: setupCode }
  const begin = useSubmit(async () => setSetup(await api<Setup>("POST", "/auth/second-factor/setup", permission)))
  const confirm = useSubmit(async () => {
    onHold?.()      // the page must stay until the codes were saved, although the person is signed in from here on
    setCodes((await api<{ recovery_codes: string[] }>("POST", "/auth/second-factor/setup/confirm", { ...permission, code })).recovery_codes)
  })
  if (codes) return <RecoveryCodes codes={codes} onDone={onDone} as={as} />
  if (!setup)
    return (
      <form className="flex flex-col gap-4" onSubmit={begin.onSubmit}>
        {!replace && <CodeField id="setup-code" label={t("setupCode")} value={setupCode} onChange={setSetupCode}
          hint={t("setupHint")} />}
        <FormError>{begin.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={begin.busy}>{replace ? t("showKey") : t("continue")}</Button>
      </form>
    )
  return (
    <form className="flex flex-col gap-4" onSubmit={confirm.onSubmit}>
      <p className="text-sm">{t("scan")}</p>
      {setup.qr_png && <img src={setup.qr_png} width={220} height={220} className="mx-auto rounded-lg border bg-white p-1"
        alt={t("qrAlt")} />}
      <p className="text-sm">{t("noCamera")}<br />
        <code className="break-all font-mono text-sm font-semibold">{setup.secret.match(/.{1,4}/g)!.join(" ")}</code></p>
      <CodeField id="first-code" label={t("firstCode")} hint={t("sixDigits")} digits value={code} onChange={setCode} />
      <FormError>{confirm.error}</FormError>
      <Button type="submit" className="min-h-11" disabled={confirm.busy}>{t("finish")}</Button>
    </form>
  )
}

export function SecondStepPage({ step, onHold, onDone }: { step: "verify" | "setup"; onHold: () => void; onDone: () => void }) {
  const { t } = useTexts(account)
  const signOut = async () => { try { await api("POST", "/auth/logout") } finally { onDone() } }
  return (
    <AccountFrame title={step === "verify" ? t("secondStep") : t("setUpApp")}
      description={step === "verify" ? t("verifyText") : t("setupText")}>
      {step === "verify" ? <EnterCode onDone={onDone} /> : <SetUpApp onHold={onHold} onDone={onDone} />}
      <Button variant="link" className="mt-2 min-h-11 w-full" onClick={signOut}>{t("cancelSignOut")}</Button>
      {step === "verify" && <p className="mt-2 text-sm text-muted-foreground">{t("lostApp")}</p>}
    </AccountFrame>
  )
}
