// For the plain functions of a page that build sentences (UX-11): the component passes its `t`; without one (a test, or a
// caller outside React) the English words are used.
import { pageText, type Area, type Values } from "@/i18n/page"

export const inEnglish = <K extends string>(a: Area<K>) => (key: K, values?: Values) =>
  pageText(a, key, "en").text.replace(/\{(\w+)\}/g, (m, k: string) => values && k in values ? String(values[k]) : m)
