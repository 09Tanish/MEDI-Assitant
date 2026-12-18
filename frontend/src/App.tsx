import { useQuery, useQueryClient } from "@tanstack/react-query"
import { Logo } from "@/brand/Logo"
import { TooltipProvider } from "@/components/ui/tooltip"
import { api } from "@/lib/api"
import type { Me, User } from "@/lib/types"
import * as React from "react"
import { SignInPage } from "@/pages/SignInPage"

type PageC = React.ComponentType<{ user: User }>
type PublicC = React.ComponentType<{ user: User | null }>
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyC = React.ComponentType<any>
const page = (name: string, load: () => Promise<Record<string, unknown>>) =>
  React.lazy(() => load().then((m) => ({ default: m[name] as AnyC })))
// Every page is code-split; the server's data-page attribute chooses one (preventvital/__init__.py).
const PAGES: Record<string, React.LazyExoticComponent<PageC>> = {
  overview: page("OverviewPage", () => import("@/pages/OverviewPage")),
  settings: page("SettingsPage", () => import("@/pages/SettingsPage")),
  vita: page("VitaPage", () => import("@/pages/VitaPage")),
  labs: page("LabsPage", () => import("@/pages/LabsPage")),
  trends: page("TrendsPage", () => import("@/pages/TrendsPage")),
  "health-profile": page("HealthProfilePage", () => import("@/pages/HealthProfilePage")),
  "vital-score": page("VitalScorePage", () => import("@/pages/VitalScorePage")),
  risks: page("RisksPage", () => import("@/pages/RisksPage")),
  programs: page("ProgramsPage", () => import("@/pages/ProgramsPage")),
  review: page("ReviewPage", () => import("@/pages/ReviewPage")),
  research: page("ResearchPage", () => import("@/pages/ResearchPage")),
  "knowledge-admin": page("KnowledgeAdminPage", () => import("@/pages/KnowledgeAdminPage")),
  "data-quality": page("DataQualityPage", () => import("@/pages/DataQualityPage")),
}
// Pages that worked without an account before Phase 12 keep working without one (general education and published
// validation results use no personal data).
const PUBLIC: Record<string, React.LazyExoticComponent<PublicC>> = {
  knowledge: page("KnowledgePage", () => import("@/pages/KnowledgePage")),
  validation: page("ValidationPage", () => import("@/pages/ValidationPage")),
}

function Loading() {
  return (
    <div className="flex min-h-dvh items-center justify-center" role="status">
      <Logo variant="symbol" size={48} className="animate-pulse" /><span className="sr-only">Loading PreventVital</span>
    </div>
  )
}

export function App({ page }: { page: string }) {
  const qc = useQueryClient()
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<Me>("GET", "/auth/me") })
  if (me.isLoading) return <Loading />
  if (me.isError)
    return <p className="p-6 text-sm" role="alert">PreventVital is unavailable right now. In an emergency call 112.</p>
  const user = me.data?.user ?? null
  const pub = PUBLIC[page]
  if (!user && !pub) return <SignInPage onSignedIn={() => qc.invalidateQueries()} />
  return (
    <TooltipProvider delayDuration={200}>
      <React.Suspense fallback={<Loading />}>
        {pub ? React.createElement(pub, { user }) : React.createElement(PAGES[page] ?? PAGES.vita, { user: user! })}
      </React.Suspense>
    </TooltipProvider>
  )
}
