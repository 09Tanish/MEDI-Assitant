import * as React from "react"
import { Phone, Siren } from "lucide-react"
import type { EmergencyInfo, SafetyResponse } from "@/lib/types"
import { ResponseBlocks } from "./ResponseBlocks"
import { useTexts } from "@/i18n/page"
import { vitaAnswer } from "@/i18n/pages/vita"

/** Emergency response. Always rendered expanded, at the top of the message, with no animation, in the page flow
 *  (never a toast, accordion or secondary tab). Announced to screen readers with role="alert". */
export function EmergencyPanel({ info, response }: { info: EmergencyInfo; response?: SafetyResponse | null }) {
  const { t } = useTexts(vitaAnswer)
  const title = React.useId()   // a conversation can hold several of these panels
  const crisis = info.pathway === "emergency" && (response?.title ?? "").toLowerCase().includes("crisis")
  return (
    // scroll-mt: below the sticky header when the page scrolls to it. tabIndex: VitaPage moves the focus here, so that the
    // next Tab reaches "Call 112" and nothing can be dialled by accident (PO-03).
    <section role="alert" aria-labelledby={title} data-testid="emergency-panel" tabIndex={-1}
      className="scroll-mt-20 rounded-xl border-2 border-emergency-strong bg-emergency-soft p-4 text-foreground sm:p-5">
      <div className="flex items-start gap-3">
        <Siren className="mt-0.5 size-6 shrink-0 text-emergency-strong" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h2 id={title} className="text-lg font-bold text-emergency-strong">
            {response?.title || t("emergencyTitle")}
          </h2>
          <p className="mt-1 text-sm">{t("emergencyDoNotWait")}</p>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
            <a href={`tel:${info.call}`} className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg
              whitespace-nowrap bg-emergency px-4 text-base font-bold text-emergency-foreground ring-1 ring-emergency-strong">
              <Phone className="size-5" aria-hidden="true" /> {t("callNumber", { number: info.call })}
              <span className="sr-only">({info.call_label})</span>
            </a>
            <a href={`tel:${info.mental_health.number}`} className="inline-flex min-h-12 items-center justify-center
              gap-2 whitespace-nowrap rounded-lg border-2 border-emergency-strong bg-card px-4 text-sm font-semibold text-emergency-strong">
              <Phone className="size-4" aria-hidden="true" /> {info.mental_health.name} {info.mental_health.number}
            </a>
          </div>
          <p className="mt-2 text-sm text-muted-foreground">
            {info.call}: {info.call_label}. {info.mental_health.name} {info.mental_health.number}
            {" "}({info.mental_health.alt_number}): {info.mental_health.label}. {info.outside_india}
          </p>
          {response?.blocks?.length ? (
            <div className={crisis ? "mt-4" : "mt-4 border-t border-emergency-strong/30 pt-3"}>
              <ResponseBlocks blocks={response.blocks} />
            </div>
          ) : null}
        </div>
      </div>
    </section>
  )
}
