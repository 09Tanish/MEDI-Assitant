import * as React from "react"
import { FileText, LineChart, ShieldCheck } from "lucide-react"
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
  const points = [
    { icon: FileText, t: "Understand your lab reports", d: "See each result next to the range your laboratory printed, in plain language." },
    { icon: LineChart, t: "Follow your own records over time", d: "Only results you confirmed, only when units match." },
    { icon: ShieldCheck, t: "Private by default", d: "Nothing is shared and no permission is switched on for you." },
  ]
  return (
    <div className="flex min-h-dvh flex-col bg-background lg:flex-row">
      <aside className="relative hidden overflow-hidden bg-brand-lavender lg:flex lg:w-[46%] lg:flex-col lg:justify-between lg:p-12"
        aria-label="About PreventVital">
        <div className="absolute inset-x-0 top-0 h-1.5 bg-brand-gradient" aria-hidden="true" />
        <Logo variant="inline" size={40} />
        <div className="flex max-w-md flex-col gap-6">
          <h2 className="text-3xl font-bold tracking-tight text-foreground">Your health records, explained clearly.</h2>
          <ul className="flex flex-col gap-4">{points.map((p) => (
            <li key={p.t} className="flex gap-3"><span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-card
              text-primary"><p.icon className="size-5" aria-hidden="true" /></span>
              <span><span className="block font-semibold">{p.t}</span><span className="text-sm text-muted-foreground">{p.d}</span></span></li>))}
          </ul>
        </div>
        <p className="max-w-md text-xs text-muted-foreground">PreventVital explains records; it does not diagnose or replace your
          doctor. Clinical content is shown with its review status.</p>
      </aside>
      <div className="flex flex-1 flex-col">
        <div className="flex justify-end p-3"><ThemeMenu /></div>
        <main id="main" className="flex flex-1 items-start justify-center px-4 pb-10 sm:items-center">
          <Card className="w-full max-w-md">
            <CardHeader className="items-center text-center">
              <Logo variant="full" size={120} className="mx-auto lg:hidden" />
              <CardTitle className="mt-3 text-xl"><h1>{mode === "login" ? "Sign in" : "Create an account"}</h1></CardTitle>
              <CardDescription>VITA and your records need an account. The MediBot chatbot stays available without one
                at <a href="/" className="font-medium text-primary underline">the home page</a>, and general health information
                is open in <a href="/knowledge" className="font-medium text-primary underline">Medical Knowledge</a>.</CardDescription>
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
                  {mode === "register" && <p className="mt-1 text-xs text-muted-foreground">At least 12 characters.</p>}
                </div>
                {error && <p role="alert" className="rounded-md bg-caution p-2 text-sm text-caution-foreground">{error}</p>}
                <Button type="submit" className="min-h-11" disabled={busy}>{mode === "login" ? "Sign in" : "Create account"}</Button>
                <Button type="button" variant="link" className="min-h-11" onClick={() => setMode(mode === "login" ? "register" : "login")}>
                  {mode === "login" ? "New here? Create an account" : "Already registered? Sign in"}</Button>
                {mode === "register" && <p className="text-xs text-muted-foreground">No consent is given by creating an
                  account. You choose each one later in Settings. Accounts are patient accounts; staff roles are never
                  assigned at registration.</p>}
              </form>
            </CardContent>
          </Card>
        </main>
        <p className="pb-4 text-center text-xs text-muted-foreground">In an emergency call <a className="font-semibold underline"
          href="tel:112">112</a> · Tele-MANAS <a className="font-semibold underline" href="tel:14416">14416</a></p>
      </div>
    </div>
  )
}
