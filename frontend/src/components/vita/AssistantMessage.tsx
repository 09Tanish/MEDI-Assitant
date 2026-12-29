import { AnswerNotes, RelatedSources } from "@/components/AnswerNotes"
import * as React from "react"
import { AlertTriangle, Check, Copy, Info, Lock, RotateCcw, Sparkles } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { useI18n } from "@/lib/i18n"
import { useTexts } from "@/i18n/page"
import { inEnglish } from "@/i18n/pages/english"
import { vitaAnswer } from "@/i18n/pages/vita"
import { Button } from "@/components/ui/button"
import type { Block, PersonalItem, VitaResponse } from "@/lib/types"
import { cn } from "@/lib/utils"
import { AnswerState } from "./AnswerState"
import { CiteMark, CitationList } from "./Citations"
import { HealthAnswer } from "./HealthAnswer"
import { EmergencyPanel } from "./EmergencyPanel"
import { HistoryChart } from "./HistoryChart"
import { ResponseBlocks } from "./ResponseBlocks"
import { RecordsUsed } from "./RecordsUsed"

const VERIFY: Record<string, keyof typeof vitaAnswer.texts> = {
  not_verified: "verifyNot", clinician_recorded: "verifyClinician", copied_from_report_confirmed_by_user: "verifyReport",
  user_reported_not_a_confirmed_diagnosis: "verifyReported",
}

// AI-04: a question about taking, changing or stopping a medicine is not answered; this says who can answer it.
const MEDICINE_REFUSALS = new Set(["dosage", "stop_medication", "prescribe"])
function MedicineNextStep() {
  const { t, rich } = useTexts(vitaAnswer)
  return (
    <section aria-label={t("medicineLabel")} className="mt-3 rounded-lg border-2 border-primary/40 bg-card p-3 text-sm">
      <h3 className="font-semibold">{t("medicineTitle")}</h3>
      <p className="mt-1">{t("medicineNoAnswer")}</p>
      <p className="mt-1">{rich("medicineTooMuch", { number: <a className="font-bold underline" href="tel:112">112</a> })}</p>
      <a href="/care-plan?add=question" className="mt-2 inline-flex min-h-11 items-center rounded-full border px-4 font-medium
        hover:border-primary/50">{t("medicineNote")}</a>
    </section>
  )
}

export function plainText(r: VitaResponse, say = inEnglish(vitaAnswer)): string {
  const out: string[] = []
  if (r.emergency) out.push(say("copyEmergency", { call: r.emergency.call, name: r.emergency.mental_health.name, number: r.emergency.mental_health.number }))
  if (r.response?.blocks) for (const b of r.response.blocks) out.push([b.title, b.text, ...(b.items ?? []).filter((t) => typeof t === "string")].filter(Boolean).join("\n"))
  for (const b of r.blocks) {
    if (b.type === "notice") out.push(b.text)
    else if (b.type === "answer") {
      const said = (x: { text: string; citations: number[] }[]) => x.map((s) => s.text + (s.citations.length ? ` [${s.citations.join(",")}]` : "")).join(" ")
      out.push(said(b.sentences), ...(b.parts ?? []).map((p) => `${p.title}\n${said(p.sentences)}`))
    }
    else if (b.type === "conversation") out.push([b.text, b.emergency].filter(Boolean).join("\n"))
    else if (b.type === "personal_values" || b.type === "history")
      out.push(b.title + "\n" + b.items.map((i) => `${i.label}: ${i.value ?? "—"} ${i.unit ?? ""} (${i.date ?? say("noDateCopy")})`).join("\n"))
    else if (b.type === "assessment_status") out.push(`${b.title}: ${b.text}`)
    else if (b.type === "profile_gaps") out.push(b.title + "\n" + b.items.map((i) => i.label).join("\n"))
    else if (b.type === "generated_answer") out.push(b.label + "\n" + b.sentences.map((s) => s.text).join(" "))
  }
  for (const c of r.citations) out.push(`[${c.n}] ${c.title}${c.organization ? ", " + c.organization : ""}${c.source_url ? " " + c.source_url : ""}`)
  return out.join("\n\n")
}

function Notice({ tone, text }: { tone: "info" | "warning"; text: string }) {
  const warn = tone === "warning"
  return (
    <p className={cn("flex gap-2 rounded-lg p-3 text-sm", warn ? "bg-caution text-caution-foreground"
      : "bg-info text-info-foreground")}>
      {warn ? <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        : <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />}
      <span>{text}</span>
    </p>
  )
}

function ValueRow({ i }: { i: PersonalItem }) {
  const { t } = useTexts(vitaAnswer)
  const verify = VERIFY[i.verification_status]
  return (
    <li className="flex flex-col gap-1 py-2.5 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
      <div className="min-w-0">
        <div className="font-medium">{i.label}</div>
        <div className="text-xs text-muted-foreground">
          {[i.date ? i.date.slice(0, 10) : t("noDate"), i.source, verify ? t(verify) : i.verification_status]
            .filter(Boolean).join(" · ")}
        </div>
        {i.reference_range_text && <div className="text-sm text-muted-foreground">
          {t("printedRange", { range: i.reference_range_text })}
          {i.printed_flag_text ? ` · ${t("printedFlag", { flag: i.printed_flag_text })}` : ""}</div>}
      </div>
      <div className="shrink-0 text-base font-semibold tabular-nums">
        {i.comparator ?? ""}{i.value ?? "—"} <span className="text-sm font-normal text-muted-foreground">{i.unit}</span>
      </div>
    </li>
  )
}

function BlockView({ b, idPrefix, openCite, onAsk, after }: { b: Block; idPrefix: string; openCite: (n: number) => void
  onAsk?: (text: string) => void; after?: React.ReactNode }) {
  const { t } = useTexts(vitaAnswer)
  switch (b.type) {
    case "conversation":
      return (
        <div className="flex flex-col gap-3">
          <p className="text-[15px] leading-relaxed">{b.text}</p>
          {b.emergency && <Notice tone="warning" text={b.emergency} />}
          {onAsk && b.suggestions.length > 0 && <ul className="flex flex-wrap gap-2" aria-label={t("questionsYouCanAsk")}>
            {b.suggestions.map((x) => <li key={x.text}><button type="button" onClick={() => onAsk(x.text)} className="inline-flex min-h-11
              items-center gap-1.5 rounded-full border bg-card px-4 text-left text-sm font-medium hover:border-primary/50">
              {x.personal && <Lock className="size-3.5 shrink-0 text-primary" aria-label={t("usesRecords")} />}{x.text}</button></li>)}</ul>}
        </div>
      )
    case "notice":
      return <Notice tone={b.tone} text={b.text} />
    case "answer":
      return (
        <div>
          {b.title && <h3 className="mb-1 text-sm font-semibold">{b.title}</h3>}
          {b.response?.blocks && !b.sentences.length ? <ResponseBlocks blocks={b.response.blocks} /> : (
            <HealthAnswer title={b.subject} sentences={b.sentences} parts={b.parts} body={b.body} readAs={b.read_as}
              cite={(n) => <CiteMark n={n} idPrefix={idPrefix} onOpen={openCite} />} after={after} />
          )}
          <AnswerNotes premise={b.premise_notice} limitations={b.limitations} abstention={b.abstention} />
          {b.notice && <p className="mt-2 text-sm text-muted-foreground">{b.notice}</p>}
          {b.topic_notices?.length || b.evidence_notes?.length ? (
            <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm text-muted-foreground">
              {[...(b.topic_notices ?? []).map(String), ...(b.evidence_notes ?? [])].map((n, i) => <li key={i}>{n}</li>)}
            </ul>
          ) : null}
        </div>
      )
    case "personal_values":
      return (
        <section className="rounded-lg border bg-card p-3" aria-label={b.title}>
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">{b.title}</h3>
            <a href={b.link} className="text-xs font-medium text-primary hover:underline">{t("openRecords")}</a>
          </div>
          <ul className="divide-y">{b.items.map((i, k) => <ValueRow key={k} i={i} />)}</ul>
        </section>
      )
    case "history":
      return (
        <section className="rounded-lg border bg-card p-3" aria-label={b.title}>
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">{b.title}</h3>
            <a href={b.link} className="text-xs font-medium text-primary hover:underline">{t("openRecords")}</a>
          </div>
          <p className="text-xs text-muted-foreground">{b.pending_confirmation
            ? t("confirmedAndPending", { count: b.total_confirmed, pending: b.pending_confirmation })
            : t("confirmedReadings", { count: b.total_confirmed })}</p>
          <HistoryChart items={b.items} />
          {b.changes.length > 0 && (
            <ul className="my-2 flex flex-col gap-1 text-sm">
              {b.changes.map((c, k) => (
                <li key={k} className="rounded-md bg-muted px-3 py-2">
                  <span className="font-medium capitalize">{c.component === "value" ? t("change") : c.component}</span>:{" "}
                  {c.from} → {c.to} {c.unit} (<span className="tabular-nums">{c.difference} {c.unit}</span>),{" "}
                  {t("dateRange", { from: c.from_date?.slice(0, 10) ?? "", to: c.to_date?.slice(0, 10) ?? "" })}
                </li>
              ))}
            </ul>
          )}
          <details className="mt-1">
            <summary className="min-h-9 cursor-pointer py-2 text-xs font-medium text-primary">{t("allReadings")}</summary>
            <ul className="divide-y">{b.items.map((i, k) => <ValueRow key={k} i={i} />)}</ul>
          </details>
        </section>
      )
    case "assessment_status":
      return (
        <section className="rounded-lg border bg-card p-3" aria-label={b.title}>
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">{b.title}</h3>
            <a href={b.link} className="text-xs font-medium text-primary hover:underline">{t("openPage")}</a>
          </div>
          <p className="mt-1 text-sm">{b.text}</p>
          {b.items.length > 0 && <dl className="mt-2 grid grid-cols-1 gap-1 text-xs sm:grid-cols-2">
            {b.items.map((x, k) => <div key={k} className="rounded bg-muted px-2 py-1.5"><dt className="text-muted-foreground">
              {x.label}</dt><dd className="font-medium break-words">{x.value.replace(/_/g, " ")}</dd></div>)}
          </dl>}
        </section>
      )
    case "profile_gaps":
      return (
        <section className="rounded-lg border bg-card p-3" aria-label={b.title}>
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">{b.title}</h3>
            <a href={b.link} className="text-sm font-medium text-primary hover:underline">{t("addInformation")}</a>
          </div>
          <p className="text-sm text-muted-foreground">{t("itemsRecorded", { recorded: b.recorded_count, total: b.item_count })} {b.note}</p>
          {b.consents_missing.length > 0 && <p className="mt-1 text-sm">{t("notShownNoConsent",
            { names: b.consents_missing.join(", ").replace(/_/g, " ") })}</p>}
          <ul className="mt-2 flex flex-wrap gap-1.5">
            {b.items.map((x, k) => <li key={k}><Badge variant="outline">{x.label}</Badge></li>)}
          </ul>
        </section>
      )
    case "generated_answer":
      return (
        <section className="rounded-lg border border-dashed bg-card p-3" aria-label={t("researchPreview")}>
          <div className="mb-1 flex flex-wrap items-center gap-1.5">
            <Badge variant="outline">{t("researchPreview")}</Badge>
            <span className="text-xs text-muted-foreground">{t("checkedSentences")}</span>
          </div>
          <p className="text-[15px] leading-relaxed">
            {b.sentences.map((s, i) => (
              <span key={i}>{s.text}
                {s.facts.map((f) => (
                  <span key={f.fact_id} className="mx-0.5 inline-flex items-center rounded bg-muted px-1.5 text-xs
                    text-muted-foreground" title={`${f.label}: ${f.value ?? "—"} ${f.unit ?? ""}${f.date ? ", " +
                    f.date.slice(0, 10) : ""}`}>{f.label}</span>
                ))}
                {s.evidence.map((e) => <sup key={e} className="mx-0.5 text-xs text-primary">{e}</sup>)}{" "}
              </span>
            ))}
          </p>
          {b.evidence.length > 0 && <ul className="mt-2 text-sm text-muted-foreground">
            {b.evidence.map((e) => <li key={e.evidence_id}>{e.evidence_id}: {e.title}{e.organization ? `, ${
              e.organization}` : ""}{e.publication_date ? ` (${e.publication_date})` : ""}</li>)}</ul>}
          <p className="mt-2 text-sm text-muted-foreground">{b.label}</p>
        </section>
      )
  }
}

export function AssistantMessage({ r, idPrefix, onRetry, onAsk }: { r: VitaResponse; idPrefix: string; onRetry?: () => void
  onAsk?: (text: string) => void }) {
  const [openN, setOpenN] = React.useState<number | null>(null)
  const [copied, setCopied] = React.useState(false)
  const { t: word } = useI18n()
  const { t } = useTexts(vitaAnswer)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(plainText(r, t))
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch { /* clipboard unavailable */ }
  }
  const talk = r.mode === "conversation"
  // The state follows the short answer: after the fixed response text, else inside or after the first block.
  const state = <AnswerState state={r.answer_state} />
  const fixed = !r.emergency && !!r.response?.blocks
  const first = r.blocks[0]
  const inside = !fixed && !r.emergency && first?.type === "answer" && !(first.response?.blocks && !first.sentences.length)
  const view = (b: Block, i: number) => <BlockView key={i} b={b} idPrefix={idPrefix} openCite={setOpenN} onAsk={onAsk}
    after={inside && i === 0 && r.answer_state ? state : undefined} />
  return (
    <article className="flex gap-3" aria-label={t("response")}>
      <span className="mt-1 hidden size-8 shrink-0 items-center justify-center rounded-full bg-brand-gradient text-white
        sm:flex" aria-hidden="true"><Sparkles className="size-4" /></span>
      <div className="min-w-0 flex-1">
        {r.emergency && <EmergencyPanel info={r.emergency} response={r.response} />}
        {r.emergency && <div className="mt-2">{state}</div>}
        {r.emergency_banner && <div className="mb-2"><Notice tone="warning" text={r.emergency_banner} /></div>}
        {!r.emergency && r.response?.blocks && (
          <div className="rounded-lg border bg-card p-3">
            {r.response.title && <h3 className="mb-2 text-sm font-semibold">{r.response.title}</h3>}
            <ResponseBlocks blocks={r.response!.blocks} />
          </div>
        )}
        {fixed && <div className="my-2">{state}</div>}
        {r.mode === "refused" && MEDICINE_REFUSALS.has(r.refusal?.reason ?? "") && <MedicineNextStep />}
        <div className="flex flex-col gap-3">
          {first && view(first, 0)}
          {!fixed && !r.emergency && !inside && state}
          {r.blocks.slice(1).map((b, i) => view(b, i + 1))}
        </div>
        {!talk && <RelatedSources items={r.related_sources} note={r.related_sources_note} />}
        {!talk && <CitationList citations={r.citations} idPrefix={idPrefix} openN={openN} setOpenN={setOpenN} />}
        {!r.emergency && !talk && <RecordsUsed records={r.records_used} tools={r.tools_used} />}
        {!r.emergency && !talk && (r.unreviewed || r.disclaimer) && (
          <div role="note" aria-label={t("limitsLabel")} className="mt-3 text-sm text-muted-foreground">
            {r.unreviewed && <p className="flex gap-2 font-medium text-foreground"><AlertTriangle className="mt-0.5 size-4 shrink-0"
              aria-hidden="true" />{word("vita.unreviewed")}</p>}
            {r.disclaimer && <p>{r.disclaimer}</p>}
          </div>
        )}
        <div className="mt-2 flex items-center gap-1 text-muted-foreground">
          <Button variant="ghost" size="sm" className="min-h-9" onClick={copy} aria-label={t("copyResponse")}>
            {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}{copied ? t("copied") : t("copy")}
          </Button>
          {onRetry && r.mode !== "conversation" && <Button variant="ghost" size="sm" className="min-h-9" onClick={onRetry}>
            <RotateCcw aria-hidden="true" />{t("askAgain")}</Button>}
        </div>
      </div>
    </article>
  )
}
