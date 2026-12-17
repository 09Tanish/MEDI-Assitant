import { useQuery } from "@tanstack/react-query"
import { ArrowRight, BookOpenText, FlaskConical, Gauge, HeartPulse, Sparkles, UserRound } from "lucide-react"
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { AppShell } from "@/components/shell/AppShell"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"
import type { User, VitaStatus } from "@/lib/types"

interface Completeness { items: { section: string; label: string; state: string }[]; recorded_count: number
  item_count: number; consents: Record<string, boolean>; note: string }
interface Readiness { status: string; mode: string | null; demonstration_label?: string | null }
interface Trend { label: string; points: { measured_at: string; values: Record<string, string> }[]; missing: string | null
  note: string }

const opt = <T,>(path: string) => () => api<T>("GET", path).catch(() => null)

function StatusCard({ title, href, icon: Icon, q }: {
  title: string; href: string; icon: typeof Gauge; q: { data?: Readiness | null; isLoading: boolean }
}) {
  const r = q.data
  return (
    <Card className="gap-3">
      <CardHeader className="flex flex-row items-center gap-3">
        <span className="flex size-10 items-center justify-center rounded-lg bg-secondary text-secondary-foreground">
          <Icon className="size-5" aria-hidden="true" /></span>
        <div className="min-w-0">
          <CardTitle className="text-base">{title}</CardTitle>
          <CardDescription>{q.isLoading ? "Checking…" : !r ? "Status unavailable"
            : r.status === "available" ? (r.mode === "demonstration" ? "Demonstration only (synthetic)" : "Available")
            : "Not available: no approved configuration"}</CardDescription>
        </div>
      </CardHeader>
      <CardContent>
        <a href={href} className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-primary hover:underline">
          Open <ArrowRight className="size-4" aria-hidden="true" /></a>
      </CardContent>
    </Card>
  )
}

export function OverviewPage({ user }: { user: User }) {
  const status = useQuery({ queryKey: ["vita-status"], queryFn: () => api<VitaStatus>("GET", "/vita/status") })
  const comp = useQuery({ queryKey: ["completeness"], queryFn: opt<Completeness>("/health/completeness") })
  const score = useQuery({ queryKey: ["score-ready"], queryFn: opt<Readiness>("/vital-score/readiness") })
  const risk = useQuery({ queryKey: ["risk-ready"], queryFn: opt<Readiness>("/risks/readiness") })
  const prog = useQuery({ queryKey: ["prog-ready"], queryFn: opt<Readiness>("/programs/readiness") })
  const tracking = comp.data?.consents?.health_tracking
  const bp = useQuery({ queryKey: ["bp-trend"], enabled: !!tracking,
    queryFn: opt<Trend>("/health/trends?kind=blood_pressure&days=365") })
  const pts = (bp.data?.points ?? []).map((p) => ({ date: p.measured_at.slice(0, 10), sys: Number(p.values.systolic),
    dia: Number(p.values.diastolic) }))
  const missing = (comp.data?.items ?? []).filter((i) => i.state === "not_recorded" || i.state === "not_answered")
  return (
    <AppShell current="overview" title="Overview" user={user}>
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-3 py-6 sm:px-6">
        <section className="relative overflow-hidden rounded-2xl border bg-card p-6 sm:p-8">
          <div className="absolute inset-x-0 top-0 h-1.5 bg-brand-gradient" aria-hidden="true" />
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Welcome back</h1>
          <p className="mt-1 max-w-2xl text-sm text-muted-foreground">Signed in as {user.email}. Your records stay
            private to you. PreventVital shows what is recorded; it does not diagnose.</p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button asChild className="min-h-11"><a href="/vita"><Sparkles aria-hidden="true" />Ask VITA</a></Button>
            <Button asChild variant="outline" className="min-h-11"><a href="/labs"><FlaskConical aria-hidden="true" />
              Lab reports</a></Button>
            <Button asChild variant="outline" className="min-h-11"><a href="/health-profile"><UserRound aria-hidden="true" />
              Health profile</a></Button>
          </div>
        </section>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Recorded blood pressure</CardTitle>
              <CardDescription>Your confirmed readings from the last 12 months. Values only: no targets or ranges.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {comp.isLoading || bp.isLoading ? <Skeleton className="h-56" /> : !tracking ? (
                <p className="rounded-lg bg-muted p-4 text-sm text-muted-foreground">Health tracking consent is not given,
                  so no readings are shown. <a className="font-medium text-primary underline" href="/health-profile">
                  Health profile</a></p>
              ) : pts.length < 1 ? (
                <p className="rounded-lg bg-muted p-4 text-sm text-muted-foreground">{bp.data?.missing ??
                  "No confirmed readings."}</p>
              ) : (
                <figure aria-label={`Chart of ${pts.length} recorded blood pressure readings`}>
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={pts} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                        <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                        <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
                        <YAxis tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} domain={["auto", "auto"]} />
                        <Tooltip contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)",
                          borderRadius: 8, color: "var(--popover-foreground)" }} />
                        <Line dataKey="sys" name="Systolic (mmHg)" stroke="var(--primary)" strokeWidth={2}
                          isAnimationActive={false} />
                        <Line dataKey="dia" name="Diastolic (mmHg)" stroke="var(--brand-blue)" strokeWidth={2}
                          strokeDasharray="5 3" isAnimationActive={false} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                  <figcaption className="mt-1 text-xs text-muted-foreground">Solid: systolic. Dashed: diastolic.
                    {" "}{bp.data?.note}</figcaption>
                </figure>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Your profile</CardTitle>
              <CardDescription>{comp.data ? `${comp.data.recorded_count} of ${comp.data.item_count} items recorded`
                : "What has been recorded"}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {comp.isLoading ? <Skeleton className="h-24" /> : (
                <>
                  <ul className="flex flex-wrap gap-1.5" aria-label="Not yet recorded">
                    {missing.slice(0, 10).map((m, k) => <li key={k}><Badge variant="outline">{m.label}</Badge></li>)}
                  </ul>
                  <p className="text-xs text-muted-foreground">{comp.data?.note ?? "Sign in and give consent to record "
                    + "health information."}</p>
                </>
              )}
              <a href="/health-profile" className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-primary
                hover:underline">Complete your profile <ArrowRight className="size-4" aria-hidden="true" /></a>
            </CardContent>
          </Card>
        </div>

        <section aria-label="Assessments">
          <h2 className="mb-3 text-lg font-semibold">Assessments</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <StatusCard title="Vital Score" href="/vital-score" icon={Gauge} q={score} />
            <StatusCard title="Risk insights" href="/risks" icon={HeartPulse} q={risk} />
            <StatusCard title="Preventive programs" href="/programs" icon={BookOpenText} q={prog} />
          </div>
          <p className="mt-3 text-xs text-muted-foreground">Assessments run only with clinician-approved configurations.
            {status.data?.personal.available ? "" : " VITA personal answers: " + (status.data?.personal.message ?? "")}</p>
        </section>
      </div>
    </AppShell>
  )
}
