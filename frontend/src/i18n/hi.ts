// Hindi interface words. DRAFT by the development team, not reviewed by a qualified translator: the server offers it only
// outside production and the interface labels it. A medical text (see en.ts) is shown in this language only once its
// state is "approved", which needs a qualified reviewer; until then English is shown with a notice.
import { draft, type Translations } from "./types"

export const hi: Translations = {
  "nav.overview": draft("होम"),
  "nav.labs": draft("मेरी रिपोर्ट"),
  "nav.trends": draft("मेरे रुझान"),
  "nav.vita": draft("VITA AI"),
  "nav.body": draft("मेरा शरीर"),
  "nav.heart": draft("हृदय स्वास्थ्य"),
  "nav.health-profile": draft("स्वास्थ्य प्रोफ़ाइल"),
  "nav.care-plan": draft("देखभाल योजना"),
  "nav.data-quality": draft("डेटा गुणवत्ता"),
  "nav.vital-score": draft("Vital Score"),
  "nav.risks": draft("जोखिम जानकारी"),
  "nav.programs": draft("रोकथाम कार्यक्रम"),
  "nav.knowledge": draft("चिकित्सा जानकारी"),
  "nav.settings": draft("सेटिंग्स"),
  "short.labs": draft("रिपोर्ट"),
  "short.trends": draft("रुझान"),
  "short.vita": draft("VITA"),
  "group.prevention": draft("रोकथाम"),
  "group.learn": draft("जानें"),
  "shell.skip": draft("मुख्य सामग्री पर जाएँ"),
  "shell.more": draft("और"),
  "shell.collapse": draft("छोटा करें"),
  "shell.emergency": draft("आपातकाल"),
  "shell.signout": draft("साइन आउट"),
  "shell.settings": draft("सेटिंग्स और गोपनीयता"),
  "lang.notice": draft("केवल मेनू का अनुवाद है। स्वास्थ्य जानकारी, परिणाम और उत्तर अंग्रेज़ी में ही रहते हैं। यह अनुवाद एक मसौदा है और इसकी समीक्षा नहीं हुई है।"),
}
