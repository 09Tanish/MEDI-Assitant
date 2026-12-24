// Second sign-in step of staff accounts: a code from an authenticator app. Used during sign-in and in Settings.
import * as React from "react"
import { AccountFrame, CodeField, FormError, useSubmit } from "@/components/AccountFrame"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"

export interface Setup { secret: string; uri: string; qr_png: string | null }

export function EnterCode({ onDone, button = "Continue" }: { onDone: () => void; button?: string }) {
  const [recovery, setRecovery] = React.useState(false)
  const [code, setCode] = React.useState("")
  const form = useSubmit(async () => {
    try { await api("POST", "/auth/second-factor/verify", { [recovery ? "recovery_code" : "code"]: code }) } finally { setCode("") }
    onDone()
  })
  return (
    <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
      {recovery
        ? <CodeField key="r" id="recovery-code" label="Recovery code" hint="Each recovery code works once." value={code} onChange={setCode} />
        : <CodeField key="c" id="app-code" label="Code from your authenticator app" hint="Six digits. Each code works once." digits value={code} onChange={setCode} />}
      <FormError>{form.error}</FormError>
      <Button type="submit" className="min-h-11" disabled={form.busy}>{button}</Button>
      <Button type="button" variant="link" className="min-h-11" onClick={() => { setRecovery(!recovery); setCode("") }}>
        {recovery ? "Use the authenticator app" : "Use a recovery code"}</Button>
    </form>
  )
}

export function RecoveryCodes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  const box = React.useRef<HTMLHeadingElement>(null)
  React.useEffect(() => box.current?.focus(), [])
  return (
    <div className="flex flex-col gap-3">
      <h2 ref={box} tabIndex={-1} className="font-semibold outline-none">Keep these recovery codes</h2>
      <p className="text-sm text-muted-foreground">Each code opens your account once if you lose the app. They are shown only now.
        Print them or keep them in a password manager, away from your phone.</p>
      <ul className="grid gap-1 rounded-lg border bg-muted p-3 font-mono text-sm" aria-label="Recovery codes">
        {codes.map((c) => <li key={c} className="break-all">{c}</li>)}</ul>
      <Button className="min-h-11" onClick={onDone}>I have saved these codes</Button>
    </div>
  )
}

/** `replace`: inside a session that has just given the present factor; no setup code is needed then. */
export function SetUpApp({ replace, onHold, onDone }: { replace?: boolean; onHold?: () => void; onDone: () => void }) {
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
  if (codes) return <RecoveryCodes codes={codes} onDone={onDone} />
  if (!setup)
    return (
      <form className="flex flex-col gap-4" onSubmit={begin.onSubmit}>
        {!replace && <CodeField id="setup-code" label="Setup code" value={setupCode} onChange={setSetupCode}
          hint="An administrator gives you this code in person. It is never sent by email." />}
        <FormError>{begin.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={begin.busy}>{replace ? "Show the key for the new app" : "Continue"}</Button>
      </form>
    )
  return (
    <form className="flex flex-col gap-4" onSubmit={confirm.onSubmit}>
      <p className="text-sm">Open an authenticator app on your phone, add an account and scan this picture.</p>
      {setup.qr_png && <img src={setup.qr_png} width={220} height={220} className="mx-auto rounded-lg border bg-white p-1"
        alt="QR code for the authenticator app. The same key is written below." />}
      <p className="text-sm">No camera? Type this key into the app:<br />
        <code className="break-all font-mono text-sm font-semibold">{setup.secret.match(/.{1,4}/g)!.join(" ")}</code></p>
      <CodeField id="first-code" label="First code from the app" hint="Six digits." digits value={code} onChange={setCode} />
      <FormError>{confirm.error}</FormError>
      <Button type="submit" className="min-h-11" disabled={confirm.busy}>Finish</Button>
    </form>
  )
}

export function SecondStepPage({ step, onHold, onDone }: { step: "verify" | "setup"; onHold: () => void; onDone: () => void }) {
  const signOut = async () => { try { await api("POST", "/auth/logout") } finally { onDone() } }
  return (
    <AccountFrame title={step === "verify" ? "Second sign-in step" : "Set up your authenticator app"}
      description={step === "verify" ? "Staff accounts need a code in addition to the password. This step ends after 10 minutes."
        : "Staff accounts can see and change sensitive information, so a password alone is not enough. You need this once."}>
      {step === "verify" ? <EnterCode onDone={onDone} /> : <SetUpApp onHold={onHold} onDone={onDone} />}
      <Button variant="link" className="mt-2 min-h-11 w-full" onClick={signOut}>Cancel and sign out</Button>
      {step === "verify" && <p className="mt-2 text-xs text-muted-foreground">Lost the app and the recovery codes? An administrator can
        restart this step after checking who you are.</p>}
    </AccountFrame>
  )
}
