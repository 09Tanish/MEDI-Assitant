import manifest from "./manifest.json"
import { cn } from "@/lib/utils"

const BASE = "/static/app/"

/** The PreventVital logo. Renders the supplied official artwork unchanged when it has been installed
 *  (scripts/brand-assets.mjs); otherwise a plain text wordmark. Never a substitute heart graphic. */
export function Logo({ variant = "full", className, size = 32 }: {
  variant?: "full" | "symbol"; className?: string; size?: number
}) {
  const src = variant === "symbol" ? manifest.symbol ?? manifest.full : manifest.full
  if (manifest.logo_supplied && src) {
    return <img src={BASE + src} alt="PreventVital" height={size} className={cn("w-auto select-none", className)}
      style={{ height: size }} draggable={false} />
  }
  if (variant === "symbol") {
    return (
      <span aria-label="PreventVital" role="img" title="PreventVital (official logo not yet installed)"
        className={cn("inline-flex items-center justify-center rounded-lg bg-brand-gradient font-bold text-white",
          className)} style={{ width: size, height: size, fontSize: Math.round(size * 0.42) }}>
        PV
      </span>
    )
  }
  return (
    <span aria-label="PreventVital" role="img" title="PreventVital (official logo not yet installed)"
      className={cn("inline-flex items-center font-bold tracking-tight", className)}
      style={{ fontSize: Math.round(size * 0.62), lineHeight: 1 }}>
      <span className="text-brand-gradient">Prevent</span><span className="text-foreground">Vital</span>
    </span>
  )
}

export const logoSupplied = manifest.logo_supplied
