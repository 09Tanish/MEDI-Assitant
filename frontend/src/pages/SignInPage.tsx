import * as React from "react"
import { Logo } from "@/brand/Logo"
import { ThemeMenu } from "@/components/shell/AppShell"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { api, ApiError } from "@/lib/api"

export function SignInPage({ onSignedIn }: { onSignedIn: () => void }) {
  const [mode, setMode] = React.useState<"login" | "register">("login")
  const [email, setEmail] = React.useState("")
  const [password, setPassword] = React.useState("")
  const [error, setError] = React.useState<string | null>(null)
  const [busy, setBusy] = React.useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api("POST", mode === "login" ? "/auth/login" : "/auth/register", { email, password })
      onSignedIn()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.")
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="flex min-h-dvh flex-col bg-background">
      <div className="flex justify-end p-3"><ThemeMenu /></div>
      <main id="main" className="flex flex-1 items-start justify-center px-4 pb-10 sm:items-center">
        <Card className="w-full max-w-md">
          <CardHeader className="items-center text-center">
            <Logo variant="full" size={132} className="mx-auto" />
            <CardTitle className="mt-3 text-xl"><h1>{mode === "login" ? "Sign in" : "Create an account"}</h1></CardTitle>
            <CardDescription>VITA and your records need an account. The MediBot chatbot stays available without one
              at <a href="/" className="font-medium text-primary underline">the home page</a>.</CardDescription>
          </CardHeader>
          <CardContent>
            <form className="flex flex-col gap-4" onSubmit={submit}>
              <div>
                <Label htmlFor="email">Email</Label>
                <Input id="email" type="email" autoComplete="email" required className="mt-1 h-11" value={email}
                  onChange={(e) => setEmail(e.target.value)} />
              </div>
              <div>
                <Label htmlFor="password">Password</Label>
                <Input id="password" type="password" required minLength={mode === "register" ? 12 : 1}
                  autoComplete={mode === "login" ? "current-password" : "new-password"} className="mt-1 h-11"
                  value={password} onChange={(e) => setPassword(e.target.value)} />
              </div>
              {error && <p role="alert" className="rounded-md bg-caution p-2 text-sm text-caution-foreground">{error}</p>}
              <Button type="submit" className="min-h-11" disabled={busy}>{mode === "login" ? "Sign in" : "Create account"}</Button>
              <Button type="button" variant="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
                {mode === "login" ? "New here? Create an account" : "Already registered? Sign in"}</Button>
              {mode === "register" && <p className="text-xs text-muted-foreground">No consent is given by creating an
                account. You choose each one later in Settings.</p>}
            </form>
          </CardContent>
        </Card>
      </main>
      <p className="pb-4 text-center text-xs text-muted-foreground">In an emergency call 112 · Tele-MANAS 14416</p>
    </div>
  )
}
