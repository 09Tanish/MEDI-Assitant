// Account creation and password recovery. Both answer the same for every address; only the mailbox shows more.
import * as React from "react"
import { AccountFrame, CodeField, EmailField, FormError, PasswordField, useSubmit } from "@/components/AccountFrame"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"

const signIn = <Button asChild variant="link" className="min-h-11"><a href="/overview">Go to sign in</a></Button>

let fromLink: string | null = null
/** The secret after the hash sign in a mailed link. It is taken out of the address bar and the history at once. */
export function takeToken(): string {
  const found = new URLSearchParams(window.location.hash.slice(1)).get("token")
  if (found) {
    fromLink = found
    window.history.replaceState(null, "", window.location.pathname)
  }
  return fromLink ?? ""
}

function AskByMail({ title, description, path, button, sent }: { title: string; description: string; path: string; button: string
  sent: string }) {
  const [email, setEmail] = React.useState("")
  const [done, setDone] = React.useState(false)
  const form = useSubmit(async () => { await api("POST", path, { email }); setDone(true) })
  if (done)
    return (
      <AccountFrame title="Check your email" description={sent}>
        <div className="flex flex-col gap-3 text-sm" role="status">
          <p>No message after a few minutes? Look in the spam folder and check the address: <strong className="break-all">{email}</strong></p>
          <Button variant="outline" className="min-h-11" onClick={() => setDone(false)}>Use another address or send again</Button>
          {signIn}
        </div>
      </AccountFrame>
    )
  return (
    <AccountFrame title={title} description={description}>
      <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
        <EmailField value={email} onChange={setEmail} />
        <FormError>{form.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={form.busy}>{button}</Button>
        {signIn}
      </form>
    </AccountFrame>
  )
}

export const ForgotPasswordPage = () => (
  <AskByMail title="Forgot your password?" path="/auth/password/reset-request" button="Send me a link"
    description="Enter the address of your account. We send a link to choose a new password. It works once, for 30 minutes."
    sent="If this address has an account, a message with a link is on its way." />
)

export const CreateAccountPage = () => (
  <AskByMail title="Create an account" path="/auth/register" button="Send me a link"
    description="Enter your email address. We send a link to choose a password. No permission is switched on for you: you choose each one later in Settings. Accounts are patient accounts."
    sent="We have sent a message to this address. Open the link in it to continue." />
)

/** Also when the link is pasted while this page is open: then only the part after the hash sign changes. */
function useLinkToken() {
  const [token, setToken] = React.useState(takeToken)
  React.useEffect(() => {
    const read = () => setToken(takeToken())
    window.addEventListener("hashchange", read)
    return () => window.removeEventListener("hashchange", read)
  }, [])
  return token
}

function useToken() {
  const linked = useLinkToken()
  const [typed, setTyped] = React.useState("")
  return { linked, typed, setTyped, token: linked || typed.trim() }
}

export function ResetPasswordPage() {
  const t = useToken()
  const [password, setPassword] = React.useState("")
  const [done, setDone] = React.useState<{ second_factor_needed: boolean } | null>(null)
  const form = useSubmit(async () => {
    setDone(await api<{ second_factor_needed: boolean }>("POST", "/auth/password/reset", { token: t.token, new_password: password }))
  })
  if (done)
    return (
      <AccountFrame title="Password changed" description="You were signed out on every device. Sign in with the new password.">
        <div className="flex flex-col gap-3" role="status">
          {done.second_factor_needed && <p className="text-sm">Your authenticator app stays as it is. You need a code from it as before.</p>}
          <Button asChild className="min-h-11"><a href="/overview">Sign in</a></Button>
        </div>
      </AccountFrame>
    )
  return (
    <AccountFrame title="Choose a new password" description="This signs you out on every device.">
      <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
        {!t.linked && <CodeField id="token" label="Reset code" hint="The code from the message we sent you." value={t.typed} onChange={t.setTyped} />}
        <PasswordField id="new-password" label="New password" value={password} onChange={setPassword} fresh />
        <FormError>{form.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={form.busy}>Change password</Button>
        <Button asChild variant="link" className="min-h-11"><a href="/account/forgot-password">Ask for a new link</a></Button>
      </form>
    </AccountFrame>
  )
}

export function ConfirmAccountPage() {
  const token = useLinkToken()
  const [password, setPassword] = React.useState("")
  const form = useSubmit(async () => {
    await api("POST", "/auth/register/confirm", { token, password })
    window.location.assign("/overview")
  })
  if (!token)
    return (
      <AccountFrame title="Open the link in the message" description="This page needs the link that we sent to your address.">
        <Button asChild className="min-h-11 w-full"><a href="/account/create">Ask for a new link</a></Button>
      </AccountFrame>
    )
  return (
    <AccountFrame title="Choose your password" description="One step left. Creating an account gives no consent: you choose each one later in Settings.">
      <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
        <PasswordField id="new-password" label="Password" value={password} onChange={setPassword} fresh />
        <FormError>{form.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={form.busy}>Create account</Button>
        <Button asChild variant="link" className="min-h-11"><a href="/account/create">Ask for a new link</a></Button>
      </form>
    </AccountFrame>
  )
}
