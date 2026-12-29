// Age and sex for the calculations that use them (audit package 3, AUD-04-004).
//
// An age goes out of date by itself. The server records the day it was given and uses it for 12 months; after that this
// form asks for it again. The old number is shown as information only and is never filled in as the new answer.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTexts } from "@/i18n/page"
import { aboutYou } from "@/i18n/pages/aboutYou"
import { ErrorState, Panel } from "@/components/page"
import { ToneNote, fmtDate } from "@/components/health/status"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Skeleton } from "@/components/ui/skeleton"
import { api } from "@/lib/api"

export interface AccountProfile {
  display_name: string | null; language: string | null; age_status?: string; age_status_text?: string | null
  health: null | { age?: number; age_recorded_on?: string; sex?: string; allergies?: string[]; conditions?: string[]
    medications?: string[] }
}
const SEX = ["female", "male", "intersex", "prefer_not_to_say"] as const

/** The whole profile with the new answers: the server replaces the profile, so every other field is sent back unchanged.
 * An outdated age that was not answered again is sent back as it was, without a confirmation, so it stays outdated. */
export function profileUpdate(p: AccountProfile, age: string, sex: string) {
  const { allergies, conditions, medications } = p.health ?? {}
  const kept = p.age_status === "current" ? null : p.health?.age ?? null
  return { display_name: p.display_name, language: p.language, allergies: allergies ?? [], conditions: conditions ?? [],
    medications: medications ?? [], sex: sex || null, ...(age ? { age: Number(age), age_confirmed: true } : { age: kept }) }
}

export function AboutYou() {
  const { t } = useTexts(aboutYou)
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ["my-profile"], queryFn: () => api<{ profile: AccountProfile }>("GET", "/me/profile") })
  const save = useMutation({
    mutationFn: (body: ReturnType<typeof profileUpdate>) => api("PUT", "/me/profile", body),
    onSuccess: () => qc.invalidateQueries(),
  })
  if (q.isLoading) return <Skeleton className="h-40" />
  if (q.isError) return <ErrorState error={q.error} what={t("errorWhat")} />
  const p = q.data!.profile
  const h = p.health ?? {}
  const current = p.age_status === "current"
  return (
    <Panel className="flex flex-col gap-3">
      <h3 className="font-semibold">{t("heading")}</h3>
      {p.age_status_text && <ToneNote tone="info" title={t("outdatedTitle")}>
        {t(h.age_recorded_on ? "enteredOn" : "entered", { age: h.age ?? "", date: h.age_recorded_on ? fmtDate(h.age_recorded_on) : "",
          status: p.age_status_text })}</ToneNote>}
      <form key={`${h.age}-${h.age_recorded_on}-${h.sex}`} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={(e) => {
        e.preventDefault()
        const g = (n: string) => (e.currentTarget.elements.namedItem(n) as HTMLInputElement).value
        save.mutate(profileUpdate(p, g("age"), g("sex")))
      }}>
        <div className="grid gap-1"><Label htmlFor="ay-age">{t("age")}</Label>
          <Input id="ay-age" name="age" type="number" inputMode="numeric" min={0} max={120} step={1} className="min-h-11"
            defaultValue={current ? h.age : ""} aria-describedby="ay-note" /></div>
        <div className="grid gap-1"><Label htmlFor="ay-sex">{t("sex")}</Label>
          <select id="ay-sex" name="sex" defaultValue={h.sex ?? ""} className="min-h-11 w-full rounded-md border border-input bg-transparent px-3 text-sm">
            <option value="">{t("notRecorded")}</option>{SEX.map((v) => <option key={v} value={v}>{t(v)}</option>)}</select></div>
        <Button type="submit" variant="outline" className="min-h-11" disabled={save.isPending}>{t("save")}</Button>
      </form>
      <p id="ay-note" className="text-sm text-muted-foreground">{current && h.age_recorded_on ? `${t("givenOn", { date: fmtDate(h.age_recorded_on) })} ` : ""}{t("why")}</p>
      {save.isSuccess && <p role="status" className="text-sm text-primary">{t("saved")}</p>}
      {save.isError && <p role="alert" className="text-sm text-status-critical">{(save.error as Error).message}</p>}
    </Panel>
  )
}
