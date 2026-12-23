// Centralised interface text (Phase 22, UX-12). Only the application frame (navigation, menus, skip link, language
// notice) is translated. The Hindi and Telugu text is a DRAFT written by the development team and has not been reviewed
// by a qualified translator: the server offers it only outside production (data-ui-languages) and it is always labelled.
// Medical content, results, answers, consent notices and safety messages stay in English and are never translated here.
import * as React from "react"

export type Lang = "en" | "hi" | "te"
export const LANGUAGES: Record<Lang, { name: string; english: string }> = {
  en: { name: "English", english: "English" }, hi: { name: "हिन्दी", english: "Hindi" }, te: { name: "తెలుగు", english: "Telugu" },
}
const en = {
  "nav.overview": "Home", "nav.labs": "My Reports", "nav.trends": "My Trends", "nav.vita": "VITA AI", "nav.body": "My Body",
  "nav.heart": "Heart Health", "nav.health-profile": "Health Profile", "nav.care-plan": "Care Plan",
  "nav.data-quality": "Data Quality", "nav.vital-score": "Vital Score", "nav.risks": "Risk Insights",
  "nav.programs": "Preventive Programs", "nav.knowledge": "Medical Knowledge", "nav.settings": "Settings",
  "short.labs": "Reports", "short.trends": "Trends", "short.vita": "VITA", "group.prevention": "Prevention",
  "group.learn": "Learn", "shell.skip": "Skip to content", "shell.more": "More", "shell.collapse": "Collapse",
  "shell.emergency": "Emergency", "shell.signout": "Sign out", "shell.settings": "Settings and privacy",
  "lang.notice": "Menus only. Health information, results and answers stay in English. This translation is a draft and has not been reviewed.",
}
export type Key = keyof typeof en
const hi: Record<Key, string> = {
  "nav.overview": "होम", "nav.labs": "मेरी रिपोर्ट", "nav.trends": "मेरे रुझान", "nav.vita": "VITA AI", "nav.body": "मेरा शरीर",
  "nav.heart": "हृदय स्वास्थ्य", "nav.health-profile": "स्वास्थ्य प्रोफ़ाइल", "nav.care-plan": "देखभाल योजना",
  "nav.data-quality": "डेटा गुणवत्ता", "nav.vital-score": "Vital Score", "nav.risks": "जोखिम जानकारी",
  "nav.programs": "रोकथाम कार्यक्रम", "nav.knowledge": "चिकित्सा जानकारी", "nav.settings": "सेटिंग्स",
  "short.labs": "रिपोर्ट", "short.trends": "रुझान", "short.vita": "VITA", "group.prevention": "रोकथाम",
  "group.learn": "जानें", "shell.skip": "मुख्य सामग्री पर जाएँ", "shell.more": "और", "shell.collapse": "छोटा करें",
  "shell.emergency": "आपातकाल", "shell.signout": "साइन आउट", "shell.settings": "सेटिंग्स और गोपनीयता",
  "lang.notice": "केवल मेनू का अनुवाद है। स्वास्थ्य जानकारी, परिणाम और उत्तर अंग्रेज़ी में ही रहते हैं। यह अनुवाद एक मसौदा है और इसकी समीक्षा नहीं हुई है।",
}
const te: Record<Key, string> = {
  "nav.overview": "హోమ్", "nav.labs": "నా నివేదికలు", "nav.trends": "నా ధోరణులు", "nav.vita": "VITA AI", "nav.body": "నా శరీరం",
  "nav.heart": "గుండె ఆరోగ్యం", "nav.health-profile": "ఆరోగ్య ప్రొఫైల్", "nav.care-plan": "సంరక్షణ ప్రణాళిక",
  "nav.data-quality": "డేటా నాణ్యత", "nav.vital-score": "Vital Score", "nav.risks": "ప్రమాద సమాచారం",
  "nav.programs": "నివారణ కార్యక్రమాలు", "nav.knowledge": "వైద్య సమాచారం", "nav.settings": "సెట్టింగ్‌లు",
  "short.labs": "నివేదికలు", "short.trends": "ధోరణులు", "short.vita": "VITA", "group.prevention": "నివారణ",
  "group.learn": "తెలుసుకోండి", "shell.skip": "ప్రధాన విషయానికి వెళ్ళండి", "shell.more": "మరిన్ని", "shell.collapse": "కుదించు",
  "shell.emergency": "అత్యవసరం", "shell.signout": "సైన్ అవుట్", "shell.settings": "సెట్టింగ్‌లు మరియు గోప్యత",
  "lang.notice": "మెనూలు మాత్రమే అనువదించబడ్డాయి. ఆరోగ్య సమాచారం, ఫలితాలు మరియు సమాధానాలు ఇంగ్లీషులోనే ఉంటాయి. ఈ అనువాదం ముసాయిదా మాత్రమే; సమీక్షించబడలేదు.",
}
export const DICTIONARIES: Record<Lang, Record<Key, string>> = { en, hi, te }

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

interface I18n { lang: Lang; setLang: (l: Lang) => void; t: (k: Key) => string }
const Ctx = React.createContext<I18n>({ lang: "en", setLang: () => {}, t: (k) => en[k] })

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, set] = React.useState<Lang>(stored)
  const value = React.useMemo<I18n>(() => ({
    lang, t: (k) => DICTIONARIES[lang][k] ?? en[k],
    setLang: (l) => { try { localStorage.setItem(KEY, l) } catch { /* storage unavailable */ } set(l) },
  }), [lang])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
export const useI18n = () => React.useContext(Ctx)
/** Translated label for a navigation item or group; staff pages and unknown keys stay in English. */
export function useLabel() {
  const { t } = useI18n()
  return (key: string, fallback: string) => (key in en ? t(key as Key) : fallback)
}
