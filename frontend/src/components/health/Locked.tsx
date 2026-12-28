// A function that is switched off (UX-01): its name, the reason as the server or page gives it, and always the sentence
// that this says nothing about the person's health.
import * as React from "react"
import { MedicalText } from "@/lib/i18n"
import { StatePanel } from "./StatePanel"

export function Locked({ name, reason, action, as, className }: {
  name: string; reason: React.ReactNode; action?: React.ReactNode; as?: "h2" | "h3" | "h4"; className?: string
}) {
  return (
    <StatePanel state="locked" as={as} className={className} action={action} title={<MedicalText k="health.locked.off" vars={{ name }} />}>
      <p>{reason}</p>
      <p className="mt-1 font-medium"><MedicalText k="health.locked.nothing" /></p>
    </StatePanel>
  )
}
