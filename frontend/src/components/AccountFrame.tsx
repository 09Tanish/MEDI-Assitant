// The page around every account form: sign-in, account creation, password recovery and the staff second step.
import * as React from "react"
import { HelpNow } from "@/components/HelpNow"
import { Eye, EyeOff, FileText, LineChart, ShieldCheck } from "lucide-react"
import { Logo } from "@/brand/Logo"
import { ThemeMenu } from "@/components/shell/AppShell"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ApiError } from "@/lib/api"

export const errorText = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong. Please try again.")

export function AccountFrame({ title, description, children }: { title: string; description?: React.ReactNode; children: React.ReactNode }) {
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
        <p className="max-w-md text-sm text-muted-foreground">PreventVital explains records; it does not diagnose or replace your
          doctor. Clinical content is shown with its review status.</p>
      </aside>
      <div className="flex flex-1 flex-col">
        <HelpNow className="border-b" />
        <div className="flex justify-end p-3"><ThemeMenu /></div>
        <main id="main" className="flex flex-1 items-start justify-center px-4 pb-10 sm:items-center">
          <Card className="w-full max-w-md">
            <CardHeader className="items-center text-center">
              <Logo variant="full" size={120} className="mx-auto lg:hidden" />
              <CardTitle className="mt-3 text-xl"><h1>{title}</h1></CardTitle>
              {description && <CardDescription>{description}</CardDescription>}
            </CardHeader>
            <CardContent>{children}</CardContent>
          </Card>
        </main>
        <p className="pb-4 text-center text-sm text-muted-foreground">In an emergency call <a className="font-semibold underline"
          href="tel:112">112</a> · Tele-MANAS <a className="font-semibold underline" href="tel:14416">14416</a></p>
      </div>
    </div>
  )
}

export function FormError({ children }: { children: React.ReactNode }) {
  return children ? <p role="alert" className="rounded-md bg-caution p-2 text-sm text-caution-foreground">{children}</p> : null
}

export function EmailField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div>
      <Label htmlFor="email">Email</Label>
      <Input id="email" type="email" autoComplete="email" required className="mt-1 h-11" value={value}
        onChange={(e) => onChange(e.target.value)} />
    </div>
  )
}

/** Password managers and pasting stay possible, and the text can be shown (NIST SP 800-63B). */
export function PasswordField({ id, label, value, onChange, fresh }: { id: string; label: string; value: string
  onChange: (v: string) => void; fresh?: boolean }) {
  const [shown, setShown] = React.useState(false)
  return (
    <div>
      <Label htmlFor={id}>{label}</Label>
      <div className="relative mt-1">
        <Input id={id} type={shown ? "text" : "password"} required minLength={fresh ? 12 : 1} className="h-11 pr-12"
          autoComplete={fresh ? "new-password" : "current-password"} aria-describedby={fresh ? `${id}-rule` : undefined}
          value={value} onChange={(e) => onChange(e.target.value)} />
        <Button type="button" variant="ghost" size="icon" className="absolute right-0 top-0 size-11" aria-pressed={shown}
          aria-label="Show password" onClick={() => setShown(!shown)}>{shown ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}</Button>
      </div>
      {fresh && <p id={`${id}-rule`} className="mt-1 text-xs text-muted-foreground">At least 12 characters. Several words work well.</p>}
    </div>
  )
}

export function CodeField({ id, label, hint, value, onChange, digits }: { id: string; label: string; hint?: string; value: string
  onChange: (v: string) => void; digits?: boolean }) {
  return (
    <div>
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} required className="mt-1 h-11 font-mono text-lg tracking-widest" inputMode={digits ? "numeric" : "text"}
        autoComplete={digits ? "one-time-code" : "off"} autoCapitalize="characters" spellCheck={false}
        aria-describedby={hint ? `${id}-hint` : undefined} value={value} onChange={(e) => onChange(e.target.value)} />
      {hint && <p id={`${id}-hint`} className="mt-1 text-xs text-muted-foreground">{hint}</p>}
    </div>
  )
}

/** One form that sends one request: keeps the busy state and the error text. */
export function useSubmit(run: () => Promise<void>) {
  const [busy, setBusy] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)
  const onSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault()
    setBusy(true)
    setError(null)
    try { await run() } catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }
  return { busy, error, onSubmit }
}
