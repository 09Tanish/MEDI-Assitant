// Renders a form from the health catalogue's field specs (enum / enums / int / decimal / text), as the earlier page
// did. Nothing is pre-selected: every select starts on "Not answered".
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useTexts } from "@/i18n/page"
import { specForm } from "@/i18n/pages/specForm"

export type Spec = [string, ...unknown[]]
export const human = (s: string) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase())

export function SpecField({ name, spec, idPrefix }: { name: string; spec: Spec; idPrefix: string }) {
  const { t } = useTexts(specForm)
  const id = `${idPrefix}-${name}`
  const kind = spec[0]
  let input: React.ReactNode
  if (kind === "enum") {
    input = <select id={id} name={name} defaultValue="" className="min-h-11 w-full rounded-md border border-input bg-transparent px-3 text-sm">
      <option value="">{t("notAnswered")}</option>
      {(spec[1] as string[]).map((o) => <option key={o} value={o}>{human(o)}</option>)}</select>
  } else if (kind === "enums") {
    input = <select id={id} name={name} multiple size={Math.min(4, (spec[1] as string[]).length)}
      className="w-full rounded-md border border-input bg-transparent px-2 py-1 text-sm">
      {(spec[1] as string[]).map((o) => <option key={o} value={o}>{human(o)}</option>)}</select>
  } else if (kind === "text") {
    input = <Input id={id} name={name} maxLength={spec[1] as number} className="min-h-11" />
  } else {
    input = <Input id={id} name={name} type="number" min={spec[1] as number} max={spec[2] as number}
      step={kind === "int" ? 1 : "any"} className="min-h-11" />
  }
  return <div className="grid gap-1"><Label htmlFor={id}>{human(name)}</Label>{input}</div>
}

export function readSpec(form: HTMLFormElement, schema: Record<string, Spec>) {
  const out: Record<string, unknown> = {}
  for (const [name, spec] of Object.entries(schema)) {
    const el = form.elements.namedItem(name) as HTMLInputElement | HTMLSelectElement | null
    if (!el) continue
    if (spec[0] === "enums") {
      const v = Array.from((el as HTMLSelectElement).selectedOptions).map((o) => o.value)
      if (v.length) out[name] = v
      continue
    }
    if (el.value === "") continue
    out[name] = spec[0] === "int" ? parseInt(el.value, 10) : el.value
  }
  return out
}
