import { useQuery, useQueryClient } from "@tanstack/react-query"
import { HelpNow } from "@/components/HelpNow"
import { Logo } from "@/brand/Logo"
import { ErrorBoundary } from "@/components/ErrorBoundary"
import { TooltipProvider } from "@/components/ui/tooltip"
import { api } from "@/lib/api"
import { useTexts } from "@/i18n/page"
import { shell } from "@/i18n/pages/shell"
import type { Me, User } from "@/lib/types"
import * as React from "react"
import { SecondStepPage } from "@/components/SecondFactor"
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
  "my-data": page("MyDataPage", () => import("@/pages/MyDataPage")),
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
  heart: page("HeartPage", () => import("@/pages/HeartPage")),
  "care-plan": page("CarePlanPage", () => import("@/pages/CarePlanPage")),
  workspace: page("WorkspacePage", () => import("@/pages/WorkspacePage")),
  "data-quality": page("DataQualityPage", () => import("@/pages/DataQualityPage")),
  suspension: page("SuspensionPage", () => import("@/pages/SuspensionPage")),
  invitations: page("InvitationsPage", () => import("@/pages/InvitationsPage")),
}
// Pages that worked without an account before Phase 12 keep working without one (general education and published
// validation results use no personal data).
const PUBLIC: Record<string, React.LazyExoticComponent<PublicC>> = {
  knowledge: page("KnowledgePage", () => import("@/pages/KnowledgePage")),
  body: page("BodyPage", () => import("@/pages/BodyPage")),
  validation: page("ValidationPage", () => import("@/pages/ValidationPage")),
  // Developers only; the server has no such address in production.
  catalogue: page("CataloguePage", () => import("@/pages/CataloguePage")),
  "forgot-password": page("ForgotPasswordPage", () => import("@/pages/AccountPages")),
  "reset-password": page("ResetPasswordPage", () => import("@/pages/AccountPages")),
  "create-account": page("CreateAccountPage", () => import("@/pages/AccountPages")),
  "confirm-account": page("ConfirmAccountPage", () => import("@/pages/AccountPages")),
}

function Loading() {
  const { t } = useTexts(shell)
  return (
    <div className="flex min-h-dvh flex-col">
      <HelpNow />
      <div className="flex flex-1 items-center justify-center" role="status">
        <Logo variant="symbol" size={48} className="animate-pulse" /><span className="sr-only">{t("loading")}</span>
      </div>
    </div>
  )
}

export function App({ page }: { page: string }) {
  const { t } = useTexts(shell)
  const qc = useQueryClient()
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<Me>("GET", "/auth/me") })
  // Set while new recovery codes are on the screen, so that nothing replaces that page before they were saved.
  const [held, setHeld] = React.useState<Me["second_factor"]>(null)
  if (me.isLoading) return <Loading />
  if (me.isError)
    return <><HelpNow /><p className="p-6 text-sm" role="alert">{t("unavailable")}</p></>
  const user = me.data?.user ?? null
  const pub = PUBLIC[page]
  const step = held ?? me.data?.second_factor ?? null
  if (step && !pub)
    return <SecondStepPage step={step} onHold={() => setHeld(step)} onDone={() => { setHeld(null); qc.invalidateQueries() }} />
  if (!user && !pub) return <SignInPage onSignedIn={() => qc.invalidateQueries()} />
  return (
    <TooltipProvider delayDuration={200}>
      <ErrorBoundary><React.Suspense fallback={<Loading />}>
        {pub ? React.createElement(pub, { user }) : React.createElement(PAGES[page] ?? PAGES.vita, { user: user! })}
      </React.Suspense></ErrorBoundary>
    </TooltipProvider>
  )
}
