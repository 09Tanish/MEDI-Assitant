import * as React from "react"
import { AccountFrame, EmailField, FormError, PasswordField, useSubmit } from "@/components/AccountFrame"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"
import { useTexts } from "@/i18n/page"
import { account } from "@/i18n/pages/account"

export function SignInPage({ onSignedIn }: { onSignedIn: () => void }) {
  const { t, rich } = useTexts(account)
  const [email, setEmail] = React.useState("")
  const [password, setPassword] = React.useState("")
  // Staff continue with the second step: the server then answers "not signed in yet" (App.tsx shows that page).
  const form = useSubmit(async () => { await api("POST", "/auth/login", { email, password }); onSignedIn() })
  return (
    <AccountFrame title={t("signIn")} description={rich("signInIntro", {
      link: <a href="/knowledge" className="font-medium text-primary underline">{t("medicalKnowledge")}</a> })}>
      <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
        <EmailField value={email} onChange={setEmail} />
        <PasswordField id="password" label={t("password")} value={password} onChange={setPassword} />
        <FormError>{form.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={form.busy}>{t("signIn")}</Button>
        <div className="flex flex-wrap justify-center gap-x-4">
          <Button asChild variant="link" className="min-h-11"><a href="/account/create">{t("createLink")}</a></Button>
          <Button asChild variant="link" className="min-h-11"><a href="/account/forgot-password">{t("forgotLink")}</a></Button>
        </div>
      </form>
    </AccountFrame>
  )
}
