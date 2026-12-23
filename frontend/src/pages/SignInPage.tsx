import * as React from "react"
import { AccountFrame, EmailField, FormError, PasswordField, useSubmit } from "@/components/AccountFrame"
import { Button } from "@/components/ui/button"
import { api } from "@/lib/api"

export function SignInPage({ onSignedIn }: { onSignedIn: () => void }) {
  const [email, setEmail] = React.useState("")
  const [password, setPassword] = React.useState("")
  // Staff continue with the second step: the server then answers "not signed in yet" (App.tsx shows that page).
  const form = useSubmit(async () => { await api("POST", "/auth/login", { email, password }); onSignedIn() })
  return (
    <AccountFrame title="Sign in" description={<>VITA and your records need an account. The MediBot chatbot stays available
      without one at <a href="/" className="font-medium text-primary underline">the home page</a>, and general health information
      is open in <a href="/knowledge" className="font-medium text-primary underline">Medical Knowledge</a>.</>}>
      <form className="flex flex-col gap-4" onSubmit={form.onSubmit}>
        <EmailField value={email} onChange={setEmail} />
        <PasswordField id="password" label="Password" value={password} onChange={setPassword} />
        <FormError>{form.error}</FormError>
        <Button type="submit" className="min-h-11" disabled={form.busy}>Sign in</Button>
        <div className="flex flex-wrap justify-center gap-x-4">
          <Button asChild variant="link" className="min-h-11"><a href="/account/create">Create an account</a></Button>
          <Button asChild variant="link" className="min-h-11"><a href="/account/forgot-password">Forgot password?</a></Button>
        </div>
      </form>
    </AccountFrame>
  )
}
