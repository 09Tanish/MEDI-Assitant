// Settings: password, other devices and, for staff, the second sign-in step.
import * as React from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { FormError, PasswordField, useSubmit } from "@/components/AccountFrame"
import { EnterCode, RecoveryCodes, SetUpApp } from "@/components/SecondFactor"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { api } from "@/lib/api"
import type { User } from "@/lib/types"

function StaffStep({ say }: { say: (s: string) => void }) {
  const qc = useQueryClient()
  const state = useQuery({ queryKey: ["second-factor"], queryFn: () =>
    api<{ confirmed_recently: boolean; recovery_codes_left: number }>("GET", "/auth/second-factor") })
  const [task, setTask] = React.useState<"codes" | "app" | null>(null)
  const [codes, setCodes] = React.useState<string[] | null>(null)
  const refresh = () => qc.invalidateQueries({ queryKey: ["second-factor"] })
  const finish = (text: string) => { setTask(null); setCodes(null); refresh(); say(text) }
  const renew = useSubmit(async () => setCodes((await api<{ recovery_codes: string[] }>("POST", "/auth/second-factor/recovery-codes")).recovery_codes))
  if (!state.data) return null
  const left = state.data.recovery_codes_left
  return (
    <div className="flex flex-col gap-3 pt-5">
      <h3 className="text-sm font-semibold">Second sign-in step</h3>
      <p className="text-sm text-muted-foreground">Your authenticator app is set up. {left} of 10 recovery codes are left.</p>
      {left < 3 && <p className="rounded-md bg-caution p-2 text-sm text-caution-foreground">Make new recovery codes soon.</p>}
      {!task && <div className="flex flex-wrap gap-2">
        <Button variant="outline" className="min-h-11" onClick={() => { refresh(); setTask("codes") }}>New recovery codes</Button>
        <Button variant="outline" className="min-h-11" onClick={() => { refresh(); setTask("app") }}>Replace authenticator app</Button></div>}
      {task && <div className="max-w-md rounded-lg border p-4">
        {codes ? <RecoveryCodes codes={codes} onDone={() => finish("New recovery codes are in use. The earlier ones no longer work.")} />
          : !state.data.confirmed_recently ? <><p className="mb-3 text-sm">Confirm this with a new code first.</p><EnterCode button="Confirm" onDone={refresh} /></>
            : task === "app" ? <SetUpApp replace onDone={() => finish("The new authenticator app is in use. Other devices were signed out.")} />
              : <div className="flex flex-col gap-3"><p className="text-sm">The present recovery codes stop working.</p>
                <FormError>{renew.error}</FormError>
                <Button className="min-h-11" disabled={renew.busy} onClick={() => renew.onSubmit()}>Make new codes</Button></div>}
        {!codes && <Button variant="link" className="mt-2 min-h-11" onClick={() => setTask(null)}>Cancel</Button>}
      </div>}
    </div>
  )
}

export function AccountSecurity({ user, say }: { user: User; say: (s: string) => void }) {
  const [current, setCurrent] = React.useState("")
  const [next, setNext] = React.useState("")
  const change = useSubmit(async () => {
    await api("POST", "/auth/password/change", { current_password: current, new_password: next })
    setCurrent(""); setNext("")
    say("Password changed. Other devices were signed out.")
  })
  const others = useSubmit(async () => {
    const { ended } = await api<{ ended: number }>("POST", "/auth/sessions/revoke-others")
    say(ended ? `Signed out on ${ended} other ${ended === 1 ? "device" : "devices"}.` : "You are not signed in anywhere else.")
  })
  return (
    <Card>
      <CardHeader><CardTitle>Account security</CardTitle><CardDescription className="break-all">{user.email}</CardDescription></CardHeader>
      <CardContent className="flex flex-col divide-y">
        <form className="flex max-w-md flex-col gap-4 pb-5" onSubmit={change.onSubmit}>
          <h3 className="text-sm font-semibold">Change password</h3>
          <PasswordField id="current-password" label="Current password" value={current} onChange={setCurrent} />
          <PasswordField id="new-password" label="New password" value={next} onChange={setNext} fresh />
          <FormError>{change.error}</FormError>
          <Button type="submit" className="min-h-11 self-start" disabled={change.busy}>Change password</Button>
        </form>
        <div className="flex flex-col items-start gap-3 py-5">
          <h3 className="text-sm font-semibold">Other devices</h3>
          <p className="text-sm text-muted-foreground">Ends every other place where this account is signed in.</p>
          <FormError>{others.error}</FormError>
          <Button variant="outline" className="min-h-11" disabled={others.busy} onClick={() => others.onSubmit()}>Sign out other devices</Button>
        </div>
        {user.roles.some((r) => r !== "patient") && <StaffStep say={say} />}
      </CardContent>
    </Card>
  )
}
