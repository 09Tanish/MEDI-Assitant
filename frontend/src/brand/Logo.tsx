import manifest from "./manifest.json"
import { useTexts } from "@/i18n/page"
import { brand } from "@/i18n/pages/brand"
import { cn } from "@/lib/utils"

const BASE = "/static/app/"

type Manifest = { logo_supplied: boolean; full: string | null; symbol: string | null; wordmark?: string | null }
const m = manifest as Manifest

/** The supplied artwork is designed on white. In the dark theme it is shown on a white tile so its colours,
 *  highlights and internal white separations look exactly as designed (a transparent version on navy would not). */
const TILE = "dark:rounded-md dark:bg-white dark:p-1"

function Img({ src, size, className }: { src: string; size: number; className?: string }) {
  return <img src={BASE + src} alt="" aria-hidden="true" height={size} draggable={false}
    className={cn("w-auto max-w-none select-none", className)} style={{ height: size }} />
}

/** The PreventVital logo, from the supplied artwork only (installed by scripts/brand-assets.mjs).
 *  - "full": the stacked logo exactly as supplied (symbol above wordmark). Use where there is room.
 *  - "symbol": the heart-and-DNA mark alone (collapsed sidebar, mobile header, loading, favicon).
 *  - "inline": the supplied symbol and the supplied wordmark placed side by side, for short slots where the
 *    stacked logo's wordmark would be illegible. Both pieces are unchanged crops of the supplied file.
 *  Until the artwork is installed a plain text wordmark is shown. Never a substitute heart graphic. */
export function Logo({ variant = "inline", className, size = 32 }: {
  variant?: "full" | "symbol" | "inline"; className?: string; size?: number
}) {
  const { t } = useTexts(brand)
  if (m.logo_supplied && m.full) {
    const symbol = m.symbol ?? m.full
    if (variant === "full") {
      return <span role="img" aria-label="PreventVital" className={cn("inline-flex", TILE, className)}>
        <Img src={m.full} size={size} />
      </span>
    }
    if (variant === "symbol" || !m.wordmark) {
      return <span role="img" aria-label="PreventVital" className={cn("inline-flex", TILE, className)}>
        <Img src={symbol} size={size} />
      </span>
    }
    return (
      <span role="img" aria-label="PreventVital"
        className={cn("inline-flex items-center gap-1.5", TILE, "dark:px-1.5", className)}>
        <Img src={symbol} size={size} />
        <Img src={m.wordmark} size={Math.round(size * 0.62)} />
      </span>
    )
  }
  if (variant === "symbol") {
    return (
      <span aria-label="PreventVital" role="img" title={t("pending")}
        className={cn("inline-flex items-center justify-center rounded-lg bg-brand-gradient font-bold text-white",
          className)} style={{ width: size, height: size, fontSize: Math.round(size * 0.42) }}>
        {t("initials")}
      </span>
    )
  }
  return (
    <span aria-label="PreventVital" role="img" title={t("pending")}
      className={cn("inline-flex items-center font-bold tracking-tight", className)}
      style={{ fontSize: Math.round(size * 0.62), lineHeight: 1 }}>
      <span className="text-brand-gradient">{t("first")}</span><span className="text-foreground">{t("second")}</span>
    </span>
  )
}

export const logoSupplied = m.logo_supplied
