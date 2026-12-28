// Account creation and password recovery. Both answer the same for every address; only the mailbox shows more.
import * as React from "react"
import { AccountFrame, CodeField, EmailField, FormError, PasswordField, useSubmit } from "@/components/AccountFrame"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"
import { useTexts } from "@/i18n/page"
import { account } from "@/i18n/pages/account"

function GoToSignIn() {
  const { t } = useTexts(account)
  return <Button asChild variant="link" className="min-h-11"><a href="/overview">{t("goToSignIn")}</a></Button>
}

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
  const { t, rich } = useTexts(account)
  const [email, setEmail] = React.useState("")
  const [done, setDone] = React.useState(false)
  const form = useSubmit(async () => { await api("POST", path, { email }); setDone(true) })
  if (done)
    return (
      <AccountFrame title={t("checkEmail")} description={sent}>
        <div className="flex flex-col gap-3 text-sm" role="status">
          <p>{rich("noMessage", { email: <strong className="break-all">{email}</strong> })}</p>
          <Button variant="outline" className="min-h-11" onClick={() => setDone(false)}>{t("otherAddress")}</Button>
          <GoToSignIn />
        </div>
      </AccountFrame>
    )
  return (
    <AccountFrame title={title} description={description}>
      <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
        <EmailField value={email} onChange={setEmail} />
        <FormError>{form.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={form.busy}>{button}</Button>
        <GoToSignIn />
      </form>
    </AccountFrame>
  )
}

export function ForgotPasswordPage() {
  const { t } = useTexts(account)
  return <AskByMail title={t("forgotTitle")} path="/auth/password/reset-request" button={t("sendLink")}
    description={t("forgotText")} sent={t("forgotSent")} />
}

export function CreateAccountPage() {
  const { t } = useTexts(account)
  return <AskByMail title={t("createTitle")} path="/auth/register" button={t("sendLink")}
    description={t("createText")} sent={t("createSent")} />
}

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
  const { t } = useTexts(account)
  const link = useToken()
  const [password, setPassword] = React.useState("")
  const [done, setDone] = React.useState<{ second_factor_needed: boolean } | null>(null)
  const form = useSubmit(async () => {
    setDone(await api<{ second_factor_needed: boolean }>("POST", "/auth/password/reset", { token: link.token, new_password: password }))
  })
  if (done)
    return (
      <AccountFrame title={t("passwordChanged")} description={t("signedOutAll")}>
        <div className="flex flex-col gap-3" role="status">
          {done.second_factor_needed && <p className="text-sm">{t("appStays")}</p>}
          <Button asChild className="min-h-11"><a href="/overview">{t("signIn")}</a></Button>
        </div>
      </AccountFrame>
    )
  return (
    <AccountFrame title={t("chooseNew")} description={t("signsOutAll")}>
      <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
        {!link.linked && <CodeField id="token" label={t("resetCode")} hint={t("resetCodeHint")} value={link.typed} onChange={link.setTyped} />}
        <PasswordField id="new-password" label={t("newPassword")} value={password} onChange={setPassword} fresh />
        <FormError>{form.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={form.busy}>{t("changePassword")}</Button>
        <Button asChild variant="link" className="min-h-11"><a href="/account/forgot-password">{t("askNewLink")}</a></Button>
      </form>
    </AccountFrame>
  )
}

export function ConfirmAccountPage() {
  const { t } = useTexts(account)
  const token = useLinkToken()
  const [password, setPassword] = React.useState("")
  const form = useSubmit(async () => {
    await api("POST", "/auth/register/confirm", { token, password })
    window.location.assign("/overview")
  })
  if (!token)
    return (
      <AccountFrame title={t("openLink")} description={t("needsLink")}>
        <Button asChild className="min-h-11 w-full"><a href="/account/create">{t("askNewLink")}</a></Button>
      </AccountFrame>
    )
  return (
    <AccountFrame title={t("chooseYours")} description={t("noConsentByCreate")}>
      <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
        <PasswordField id="new-password" label={t("password")} value={password} onChange={setPassword} fresh />
        <FormError>{form.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={form.busy}>{t("createButton")}</Button>
        <Button asChild variant="link" className="min-h-11"><a href="/account/create">{t("askNewLink")}</a></Button>
      </form>
    </AccountFrame>
  )
}
