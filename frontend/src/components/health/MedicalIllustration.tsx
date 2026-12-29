// Governed medical illustrations (Phase 12, §8-§9). Every image comes from the local illustration registry
// (src/illustrations/registry.json, documented in docs/design/MEDICAL_ILLUSTRATION_REGISTRY.md) with its licence and
// attribution. Anatomical or procedural images that are not clinically reviewed are labelled as such and are never
// presented as approved medical education.
import * as React from "react"
import registry from "@/illustrations/registry.json"
import { cn } from "@/lib/utils"
import { useTexts } from "@/i18n/page"
import { illustration } from "@/i18n/pages/body"

export interface IllustrationAsset {
  id: string; title: string; kind: "anatomical" | "procedural" | "decorative" | "icon"; path: string; alt: string
  creator: string; license: string; license_url: string; attribution: string; source_page: string
  modified: boolean; modifications: string; clinical_review_status: "not_reviewed" | "approved" | "not_applicable"
  topics: string[]; biomarkers: string[]
}
const ASSETS = (registry as { assets: IllustrationAsset[] }).assets
const BY_ID = new Map(ASSETS.map((a) => [a.id, a]))

// Phase 13 release policy (set by the server, PREVENTVITAL_ILLUSTRATION_POLICY): unreviewed anatomical or procedural
// images are shown only in research / demonstration builds ("research_labelled"), always with their label.
export function unreviewedIllustrationsAllowed(): boolean {
  if (typeof document === "undefined") return false
  return document.getElementById("root")?.dataset.illustrations === "research_labelled"
}

export function illustrationFor(testOrTopic: string | null | undefined): string | null {
  if (!testOrTopic) return null
  const a = ASSETS.find((x) => (x.biomarkers.includes(testOrTopic) || x.topics.includes(testOrTopic))
    && (x.clinical_review_status !== "not_reviewed" || unreviewedIllustrationsAllowed()))
  return a?.id ?? null
}

/** Whether this build may show the drawing at all (registered, and reviewed or allowed as research material). */
export function illustrationShown(id: string): boolean {
  const a = BY_ID.get(id)
  return !!a && (a.clinical_review_status !== "not_reviewed" || unreviewedIllustrationsAllowed())
}

// `overlay` (UX-05) is placed over the whole image, so that positions in percent of the drawing stay right at any width.
export function MedicalIllustration({ id, size = "md", className, caption, overlay, onError }: { id: string; size?: "sm" | "md" | "lg"
  className?: string; caption?: string; overlay?: React.ReactNode; onError?: () => void }) {
  const { t } = useTexts(illustration)
  const a = BY_ID.get(id)
  if (!a) return null
  const decorative = a.kind === "decorative" || a.kind === "icon"
  const box = size === "sm" ? "max-h-36" : size === "lg" ? "max-h-80" : "max-h-56"
  if (decorative) {
    return <img src={a.path} alt="" aria-hidden="true" className={cn("w-auto object-contain", box, className)}
      loading="lazy" decoding="async" />
  }
  const reviewed = a.clinical_review_status === "approved"
  if (!reviewed && !unreviewedIllustrationsAllowed()) return null
  return (
    <figure className={cn("flex flex-col gap-1.5 rounded-xl bg-brand-pale-blue p-3", className)}>
      {overlay ? <div className="relative mx-auto w-full max-w-lg rounded-lg bg-white">
        <img src={a.path} alt={a.alt} className="block h-auto w-full rounded-lg" decoding="async" onError={onError} />{overlay}</div>
        : <img src={a.path} alt={a.alt} className={cn("mx-auto w-auto object-contain", box)} loading="lazy" decoding="async" />}
      <figcaption className="text-sm text-muted-foreground">
        {caption && <span className="block text-foreground">{caption}</span>}
        {!reviewed && <span className="mr-1 inline-flex rounded-full border border-status-missing/30 bg-status-missing-soft
          px-1.5 font-semibold text-status-missing">{t("notReviewed")}</span>}
        <span>{a.creator}. </span>
        <a className="underline" href={a.license_url} target="_blank" rel="noopener noreferrer">{a.license}</a>
        {" · "}<a className="underline" href={a.source_page} target="_blank" rel="noopener noreferrer">{t("source")}</a>
        {a.modified && <span title={a.modifications}> · {t("adapted")}</span>}
      </figcaption>
    </figure>
  )
}
