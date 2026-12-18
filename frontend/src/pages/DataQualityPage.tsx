// Data Quality (Phase 20): how complete, consistent and confirmed the user's own records are. Not a health score.
import { AppShell } from "@/components/shell/AppShell"
import { Page, PageHeader } from "@/components/page"
import { DataQualityDashboard } from "@/components/DataQuality"
import type { User } from "@/lib/types"

export function DataQualityPage({ user }: { user: User }) {
  return (
    <AppShell current="data-quality" title="Data Quality" user={user}>
      <Page wide>
        <PageHeader title="Data Quality" description="Check that your records are complete and consistent: possible duplicates,
          conflicting values, results that need a check, and which results calculations can rely on." />
        <DataQualityDashboard />
      </Page>
    </AppShell>
  )
}
