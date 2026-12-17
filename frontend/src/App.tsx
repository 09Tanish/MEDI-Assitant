import { useQuery, useQueryClient } from "@tanstack/react-query"
import { Logo } from "@/brand/Logo"
import { TooltipProvider } from "@/components/ui/tooltip"
import { api } from "@/lib/api"
import type { Me } from "@/lib/types"
import * as React from "react"
import { SignInPage } from "@/pages/SignInPage"

const OverviewPage = React.lazy(() => import("@/pages/OverviewPage").then((m) => ({ default: m.OverviewPage })))
const SettingsPage = React.lazy(() => import("@/pages/SettingsPage").then((m) => ({ default: m.SettingsPage })))
const VitaPage = React.lazy(() => import("@/pages/VitaPage").then((m) => ({ default: m.VitaPage })))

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
  const user = me.data?.user
  if (!user) return <SignInPage onSignedIn={() => qc.invalidateQueries()} />
  return (
    <TooltipProvider delayDuration={200}>
      <React.Suspense fallback={<Loading />}>
        {page === "overview" ? <OverviewPage user={user} /> : page === "settings" ? <SettingsPage user={user} />
          : <VitaPage user={user} />}
      </React.Suspense>
    </TooltipProvider>
  )
}
