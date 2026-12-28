// Developers' catalogue of the shared health parts in every state (UX-01). Every name, value and date is INVENTED. The
// server serves the page only in development and testing (/dev/catalogue, preventvital/__init__.py); it is in no menu.
import { Page, PageHeader, Section } from "@/components/page"
import { AppShell } from "@/components/shell/AppShell"
import { Locked, RangeLine, ReviewState, StatePanel, ValueCard, type PanelState, type RangeLineProps } from "@/components/health"
import { BUCKET, StatusBadge } from "@/components/health/status"
import type { Bucket, RangeUsed } from "@/lib/health"
import type { User } from "@/lib/types"

const r = (low: string | null, high: string | null, inclusive = true): RangeUsed => ({ low, high, low_inclusive: inclusive, high_inclusive: inclusive })
const LINES: RangeLineProps[] = [
  { label: "Invented test A", value: "5.2", unit: "g/dL", range: r("4", "6"), reportedRange: "4.0 - 6.0", comparison: "within" },
  { label: "Invented test B", value: "7.4", unit: "g/dL", range: r("4", "6"), reportedRange: "4.0 - 6.0", comparison: "above" },
  { label: "Invented test C", value: "212", unit: "mg/dL", range: r(null, "200", false), reportedRange: "<200", comparison: "above" },
  { label: "Invented test D", value: "38", unit: "mg/dL", range: r("40", null), reportedRange: "≥40", comparison: "below" },
  { label: "Invented test E", value: "0.5", comparator: "<", unit: "mg/L", range: r("0", "3"), reportedRange: "0 - 3", comparison: "within" },
  { label: "Invented test F", value: "91", unit: "U/L", range: null, comparison: "unavailable" },
  { label: "Invented test G", value: "Positive", range: null, reportedRange: "Negative", comparison: "outside_expected" },
]
const STATES: PanelState[] = ["loading", "empty", "not_known", "not_measured", "not_comparable", "locked", "not_reviewed", "error", "offline"]

export function CataloguePage({ user }: { user: User | null }) {
  return (
    <AppShell current="catalogue" title="Part catalogue" user={user}>
      <Page>
        <PageHeader eyebrow="For developers" title="Part catalogue" description="All shared parts in all states. Every name, value and date on this page is invented." />
        <Section title="Value cards" id="cards">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            <ValueCard name="Invented test A" value="5.2" unit="g/dL" range={r("4", "6")} reportedRange="4.0 - 6.0" comparison="within"
              date="2026-01-15" source="Invented Laboratory, page 1" confirmed><p>Text that is shown after a click.</p></ValueCard>
            <ValueCard name="Invented test with a very long name as some reports print it" value="212" unit="mg/dL" range={r(null, "200", false)}
              reportedRange="<200" comparison="above" date={null} source="Entered by you" confirmed={false} />
            <ValueCard name="Invented test H" value="2.1" unit="mmol/L" range={r("3.5", "5.1")} reportedRange="3.5 - 5.1" comparison="below"
              labCritical date="2026-02-01" source="Invented Laboratory, page 2" confirmed />
            <ValueCard name="Invented test I" value={null} range={null} date="2026-02-01" source="Invented Laboratory, page 2" confirmed={false} />
          </div>
        </Section>
        <Section title="Range lines" id="lines">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {LINES.map((l) => <div key={l.label} className="rounded-xl border bg-card p-4"><h3 className="font-semibold">{l.label}</h3><RangeLine {...l} /></div>)}
          </div>
        </Section>
        <Section title="Comparison badges" id="badges">
          <div className="flex flex-wrap gap-2">
            {(Object.keys(BUCKET) as Bucket[]).map((b) => <StatusBadge key={b} bucket={b} />)}<StatusBadge bucket="above" critical />
          </div>
        </Section>
        <Section title="States" id="states">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">{STATES.map((s) => <StatePanel key={s} state={s} />)}</div>
        </Section>
        <Section title="Switched-off function" id="locked">
          <Locked name="Invented function" reason="No approved configuration." />
        </Section>
        <Section title="Review states" id="review">
          <div className="flex flex-wrap gap-2"><ReviewState state="reviewed" /><ReviewState state="draft" /><ReviewState state="not_reviewed" /></div>
        </Section>
      </Page>
    </AppShell>
  )
}
