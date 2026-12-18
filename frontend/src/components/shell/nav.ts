import {
  Activity, BookOpenText, ClipboardCheck, DatabaseZap, FileText, FlaskConical, Gauge, HeartPulse, House, LibraryBig, LineChart,
  Microscope, Settings, ShieldCheck, ShieldPlus, Sparkles, type LucideIcon, UserRound,
} from "lucide-react"

export interface NavItem {
  key: string; label: string; href: string; icon: LucideIcon; roles?: string[]; mobile?: boolean; parent?: string
  short?: string
}
export interface NavGroup { key: string; label: string | null; items: NavItem[]; roles?: string[] }

// Phase 12 information architecture (§10). Every page is part of this React application; the earlier Flask pages
// remain available at /classic/<page> until their replacements have passed regression tests.
// Reserved for Phase 22 and deliberately NOT shown: My Body, My Journey, My Doctor.
export const GROUPS: NavGroup[] = [
  { key: "me", label: null, items: [
    { key: "overview", label: "Home", href: "/overview", icon: House, mobile: true },
    { key: "labs", label: "My Reports", href: "/labs", icon: FileText, mobile: true, short: "Reports" },
    { key: "trends", label: "My Trends", href: "/trends", icon: LineChart, mobile: true, short: "Trends" },
    { key: "vita", label: "VITA AI", href: "/vita", icon: Sparkles, mobile: true, short: "VITA" },
    { key: "health-profile", label: "Health Profile", href: "/health-profile", icon: UserRound },
    { key: "data-quality", label: "Data Quality", href: "/data-quality", icon: DatabaseZap },
  ] },
  { key: "prevention", label: "Prevention", items: [
    { key: "vital-score", label: "Vital Score", href: "/vital-score", icon: Gauge, parent: "Prevention" },
    { key: "risks", label: "Risk Insights", href: "/risks", icon: Activity, parent: "Prevention" },
    { key: "programs", label: "Preventive Programs", href: "/programs", icon: HeartPulse, parent: "Prevention" },
  ] },
  { key: "learn", label: "Learn", items: [
    { key: "knowledge", label: "Medical Knowledge", href: "/knowledge", icon: BookOpenText },
  ] },
  { key: "staff", label: "Clinical assurance", roles: ["clinician", "admin"], items: [
    { key: "review", label: "Clinical Review", href: "/review", icon: ClipboardCheck, roles: ["clinician", "admin"],
      parent: "Clinical assurance" },
    { key: "validation", label: "Validation Status", href: "/validation", icon: ShieldCheck,
      roles: ["clinician", "admin"], parent: "Clinical assurance" },
    { key: "research", label: "Research Admin", href: "/research", icon: Microscope, roles: ["admin"],
      parent: "Clinical assurance" },
    { key: "knowledge-admin", label: "Knowledge Admin", href: "/knowledge/admin", icon: LibraryBig, roles: ["admin", "clinician"],
      parent: "Clinical assurance" },
  ] },
  { key: "account", label: null, items: [
    { key: "settings", label: "Settings", href: "/settings", icon: Settings },
  ] },
]

export function groupsFor(roles: string[] | undefined): NavGroup[] {
  const r = new Set(roles ?? [])
  const allowed = (x: { roles?: string[] }) => !x.roles || x.roles.some((y) => r.has(y))
  return GROUPS.filter(allowed).map((g) => ({ ...g, items: g.items.filter(allowed) })).filter((g) => g.items.length)
}

export const ALL_ITEMS: NavItem[] = GROUPS.flatMap((g) => g.items)
export const itemFor = (key: string) => ALL_ITEMS.find((i) => i.key === key)
export const MOBILE_ITEMS = ALL_ITEMS.filter((i) => i.mobile)
export { FlaskConical, ShieldPlus }

// Back-compatibility for components and tests written against the Phase 10 navigation.
export const NAV: NavItem[] = GROUPS.filter((g) => !g.roles).flatMap((g) => g.items)
export const STAFF_NAV: NavItem[] = GROUPS.filter((g) => g.roles).flatMap((g) => g.items)
export function navFor(roles: string[] | undefined): NavItem[] {
  const r = new Set(roles ?? [])
  return STAFF_NAV.filter((i) => i.roles?.some((x) => r.has(x)))
}
