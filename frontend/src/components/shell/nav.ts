import {
  Activity, BookOpenText, ClipboardCheck, FlaskConical, Gauge, HeartPulse, LayoutDashboard, LibraryBig,
  Settings, ShieldCheck, Sparkles, type LucideIcon, UserRound,
} from "lucide-react"

export interface NavItem {
  key: string; label: string; href: string; icon: LucideIcon; spa?: boolean; roles?: string[]; mobile?: boolean
}

// Existing Flask pages keep their own URLs and keep working; SPA pages are rendered by this bundle.
export const NAV: NavItem[] = [
  { key: "overview", label: "Overview", href: "/overview", icon: LayoutDashboard, spa: true, mobile: true },
  { key: "vita", label: "VITA AI", href: "/vita", icon: Sparkles, spa: true, mobile: true },
  { key: "labs", label: "Lab reports", href: "/labs", icon: FlaskConical, mobile: true },
  { key: "vital-score", label: "Vital Score", href: "/vital-score", icon: Gauge },
  { key: "risks", label: "Risk insights", href: "/risks", icon: Activity },
  { key: "health-profile", label: "Health profile", href: "/health-profile", icon: UserRound, mobile: true },
  { key: "programs", label: "Preventive programs", href: "/programs", icon: HeartPulse },
  { key: "knowledge", label: "Medical knowledge", href: "/knowledge", icon: BookOpenText },
  { key: "settings", label: "Settings", href: "/settings", icon: Settings, spa: true },
]

export const STAFF_NAV: NavItem[] = [
  { key: "validation", label: "Validation status", href: "/validation", icon: ShieldCheck,
    roles: ["clinician", "admin"] },
  { key: "review", label: "Clinical review", href: "/review", icon: ClipboardCheck, roles: ["clinician", "admin"] },
  { key: "knowledge-admin", label: "Knowledge admin", href: "/knowledge/admin", icon: LibraryBig, roles: ["admin"] },
]

export function navFor(roles: string[] | undefined): NavItem[] {
  const r = new Set(roles ?? [])
  return STAFF_NAV.filter((i) => i.roles?.some((x) => r.has(x)))
}
