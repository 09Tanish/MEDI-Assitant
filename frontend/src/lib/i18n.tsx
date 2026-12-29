// Centralised interface text (Phase 22; per-language files since UX-01). Texts live in src/i18n/<language>.ts, each with a
// state (draft, translated, approved). Interface words may be shown as a draft; MEDICAL text (src/i18n/en.ts) is shown in
// another language only when approved and is English with a notice otherwise. A missing key is always English.
// Use: const { t } = useI18n(); t("theme.button", { theme }) — or <MedicalText k="health.locked.nothing" />.
import * as React from "react"
import { core, medical, ui } from "@/i18n/en"
import { hi } from "@/i18n/hi"
import { te } from "@/i18n/te"
import type { Key, Translations } from "@/i18n/types"

export type { Key }
export type Lang = "en" | "hi" | "te"
export const LANGUAGES: Record<Lang, { name: string; english: string }> = {
  en: { name: "English", english: "English" }, hi: { name: "हिन्दी", english: "Hindi" }, te: { name: "తెలుగు", english: "Telugu" },
}
export const EN: Record<Key, string> = { ...core, ...ui, ...medical }
export const TRANSLATIONS: Record<Exclude<Lang, "en">, Translations> = { hi, te }
/** The application frame (menus) per language: what every offered language must have in full. */
export const DICTIONARIES = Object.fromEntries((Object.keys(LANGUAGES) as Lang[]).map((l) => [l, Object.fromEntries(
  Object.keys(core).flatMap((k) => { const v = l === "en" ? EN[k as Key] : TRANSLATIONS[l][k as Key]?.text; return v ? [[k, v]] : [] }))])) as
  Record<Lang, Record<string, string>>

export type Vars = Record<string, string | number>
export interface Resolved { text: string; lang: Lang; fallback: boolean }
const fill = (s: string, vars?: Vars) => (vars ? s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m)) : s)

export function resolve(lang: Lang, key: Key, vars?: Vars, tables: Record<string, Translations> = TRANSLATIONS): Resolved {
  const entry = lang === "en" ? undefined : tables[lang]?.[key]
  if (entry && (!(key in medical) || entry.state === "approved")) return { text: fill(entry.text, vars), lang, fallback: false }
  return { text: fill(EN[key], vars), lang: "en", fallback: lang !== "en" }
}

const KEY = "pv-ui-language"
/** Languages this deployment allows. English only unless the server says otherwise. */
export function allowedLanguages(): Lang[] {
  const raw = typeof document === "undefined" ? "" : document.getElementById("root")?.dataset.uiLanguages ?? ""
  const list = raw.split(",").filter((x): x is Lang => x in LANGUAGES)
  return list.length ? list : ["en"]
}
function stored(): Lang {
  try { const v = localStorage.getItem(KEY) as Lang; return allowedLanguages().includes(v) ? v : "en" } catch { return "en" }
}

interface I18n { lang: Lang; setLang: (l: Lang) => void; t: (k: Key, vars?: Vars) => string }
const Ctx = React.createContext<I18n>({ lang: "en", setLang: () => {}, t: (k, vars) => resolve("en", k, vars).text })

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, set] = React.useState<Lang>(stored)
  const value = React.useMemo<I18n>(() => ({
    lang, t: (k, vars) => resolve(lang, k, vars).text,
    setLang: (l) => { try { localStorage.setItem(KEY, l) } catch { /* storage unavailable */ } set(l) },
  }), [lang])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
export const useI18n = () => React.useContext(Ctx)
/** A medical sentence, marked with its language; says so when it is English only because no translation is approved. */
export function MedicalText({ k, vars }: { k: keyof typeof medical; vars?: Vars }) {
  const { lang } = useI18n()
  const r = resolve(lang, k, vars)
  return <><span lang={r.lang}>{r.text}</span>{r.fallback && <span lang="en" className="block text-sm text-muted-foreground">
    {EN["lang.englishOnly"]}</span>}</>
}
/** Translated label for a navigation item or group; unknown keys keep the given English words. */
export function useLabel() {
  const { t } = useI18n()
  return (key: string, fallback: string) => (key in EN ? t(key as Key) : fallback)
}
