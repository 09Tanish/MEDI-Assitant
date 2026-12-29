// Texts of one page or area (UX-11). They live beside the pages (src/i18n/pages/<area>.ts) and load with them, so that Home
// does not carry the words of the staff pages. Same rules as lib/i18n.tsx: `ui` words may be shown as a draft translation;
// `medical` text only in an approved one, otherwise in English, marked as English. A missing text is always English.
//   export const care = area("care", { title: "Care Plan", due: "Due {date}" }, { note: "..." })
//   const { t, rich } = useTexts(care);  t("due", { date });  rich("signIn", { link: <a href="/sign-in">{t("signInLink")}</a> })
import * as React from "react"
import { useI18n, type Lang } from "@/lib/i18n"
import { PAGE_TRANSLATIONS } from "@/i18n/pages/translations"

export interface Area<K extends string> { name: string; texts: Record<K, string>; medical: ReadonlySet<string> }
export function area<U extends Record<string, string>, M extends Record<string, string> = Record<never, string>>(
  name: string, ui: U, medical?: M): Area<Extract<keyof U | keyof M, string>> {
  return { name, texts: { ...ui, ...medical } as Record<Extract<keyof U | keyof M, string>, string>, medical: new Set(Object.keys(medical ?? {})) }
}

type Tables = typeof PAGE_TRANSLATIONS
export function pageText<K extends string>(a: Area<K>, key: K, lang: Lang, tables: Tables = PAGE_TRANSLATIONS): { text: string; lang: Lang } {
  const entry = lang === "en" ? undefined : tables[lang]?.[a.name]?.[key]
  return entry && (!a.medical.has(key) || entry.state === "approved") ? { text: entry.text, lang } : { text: a.texts[key], lang: "en" }
}

export type Values = Record<string, string | number>
export function useTexts<K extends string>(a: Area<K>) {
  const { lang } = useI18n()
  return React.useMemo(() => {
    const t = (key: K, values?: Values) => pageText(a, key, lang).text.replace(/\{(\w+)\}/g, (m, k: string) => values && k in values ? String(values[k]) : m)
    /** A sentence with links or bold words inside: {name} is replaced by the given element. */
    const rich = (key: K, parts: Record<string, React.ReactNode>) => {
      const r = pageText(a, key, lang)
      const out = r.text.split(/(\{\w+\})/).map((x, i) => {
        const name = /^\{(\w+)\}$/.exec(x)?.[1]
        return <React.Fragment key={i}>{name && name in parts ? parts[name] : x}</React.Fragment>
      })
      return r.lang === lang ? <>{out}</> : <span lang={r.lang}>{out}</span>
    }
    return { t, rich, lang }
  }, [a, lang])
}
