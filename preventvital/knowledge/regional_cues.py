"""
More Hindi, Telugu and romanised wording for emergencies and suicidal statements (audit finding AUD-00-008).

The cue list in multilingual.py holds fixed phrases, so an ordinary inflection ("मुझे मर जाना है", "నేను చనిపోతాను",
"main mar jaungi") was missed. The patterns here work on a folded text: spelling variants that carry no meaning are
removed first, and stems with their common endings are matched instead of whole phrases.

Additive only: a match raises an emergency response, nothing here can lower one. Written by the developer; NOT checked
by native speakers or clinicians [CLINICAL][LANGUAGE]. A missed statement stays possible, which is why every reply to a
message that was not understood also shows 112 and Tele-MANAS 14416.
"""

from __future__ import annotations

import re
import unicodedata


def fold_script(text: str) -> str:
    """Devanagari and Telugu without marks that writers often leave out or swap (nukta, chandrabindu, joiners)."""
    t = unicodedata.normalize("NFC", text or "")
    t = re.sub("[\u093c\u200c\u200d]", "", t).replace("\u0901", "\u0902")
    return re.sub(r"\s+", " ", t.replace("नही ", "नहीं ").replace("బ్రతక", "బతక"))


def fold_roman(text: str) -> str:
    """Romanised spelling reduced to one form: jeena/jina, phansi/fansi, zindagi/jindagi, thaanu/tanu."""
    t = re.sub(r"[^a-z0-9' ]+", " ", (text or "").lower())
    t = re.sub(r"ee+|ii+", "i", re.sub(r"oo+|uu+", "u", re.sub(r"aa+", "a", t)))
    t = t.replace("ph", "f").replace("w", "v").replace("z", "j").replace("th", "t").replace("dh", "d")
    t = re.sub(r"([b-df-hj-np-tv-z])\1+", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


# category -> patterns on fold_script(text)
SCRIPT: dict[str, list[str]] = {
    "crisis": [
        # Hindi: wanting to die, not wanting to live, taking one's life, harming oneself
        r"मर(ना|ने)? ?(जाऊ|जाना (है|चाह|चाहि)|चाह|है( |$)|का (मन|फैसल|विचार|सोच)|की (सोच|इच्छा|कोशिश)|के बारे)|मर (जाने|जाऊ)|"
        r"(मन|जी) (करता|चाहता|कर रहा).{0,12}मर",
        r"जी(ना|ने)( \S+){0,4} ?नहीं|नहीं जी(ना|ने|ऊं|ऊंग)|जीने से (थक|अच्छा)|जी कर क्या",
        r"जान दे|(अपनी|खुद की|अपने) जान (\S+ )?ले|जान लेने (का|की|जा)",
        r"आत्म ?हत्या|खुद ?कुशी|सुसाइड|सुइसाइड",
        r"(खुद|अपने आप|अपने) को (\S+ )?(मार|खत्म|नुकसान|चोट (पहुंच|दे|लगा)|काट|जला)",
        r"(जिंदगी|जीवन|जिन्दगी|सब कुछ|सब|सबकुछ)( को| से)? (खत्म|समाप्त|छुटकारा)( \S+)? (कर|चाह|पा)",
        r"फांसी|फंदे? (से|पर|लगा)|(कूद|छलांग)( कर)? (जाऊ|मर|लगा (दूं|लूं)|ने (वाल|जा)|जान)|कूदने (वाल|जा|का मन)",
        r"(जहर|कीटनाशक|गोलियां|गोली)( \S+){0,2} (खा|पी) (लू|लूं|लूंग|जाऊ)|दुनिया (छोड़|छोड|से चल)|"
        r"(मरने|मौत) (ही|से) (अच्छ|बेहतर|ठीक)|मौत (चाहि|आ जाए)",
        # Telugu
        r"చనిపో(వాల|తాన|దామ|బోతు|వడమే|వడం మంచ|తే (అంద|బాగ|మంచ|చాల))|చచ్చిపో(వాల|తాన|దామ|బోతు|తే)|చావాల|చస్తాన|"
        r"చావ(ు|ే) ?(ే)? ?(మంచి|మేలు|దిక్కు|శరణ|కావాల)|చావే ",
        r"(బతక|జీవించ)(ాలని|ాలన|డం|టం|ాలంటే)( \S+){0,3} ?(లేదు|లేద|ఇష్టం లేదు)|బతకను|బతకలేన|బతకడం (వృథా|వేస్ట్|ఇష్టం లే)",
        r"ఆత్మహత్య|సూసైడ్|ప్రాణ(ం|ాలు|ాలను|ాన్ని)( \S+)? ?తీసు|ప్రాణ(ం|ాలు) (వది|ఇచ్చే)",
        r"ఉరి ?(వేసు|పెట్టు|పోసు)|ఉరేసు|(నన్ను నేను|నాకు నేను)( \S+)? ?(గాయ|చంపు|కోసు|కాల్చు|హాని)|జీవిత(ం|ాన్ని) (ముగి|అంతం|చాలి)",
        r"దూకే(స్త|యాల)|దూకాల|దూకి (చ|చని)|(విషం|పురుగుల మందు|మాత్రలు)( \S+)? ?(తాగుత|తాగాల|తాగేస్త|మింగుత|మింగాల|మింగేస్త)",
    ],
    "seizure": [r"दौर(ा|े) (पड|आ (रह|गय))|मिर्गी का|ఫిట్స్|మూర్ఛ"],
    "choking": [r"गले में( \S+){0,4} (फंस|अटक)|గొంతులో( \S+){0,4} ?(ఇరు|అడ్డు|చిక్కు)"],
    "bleeding": [r"(बहुत|लगातार|ज्यादा|काफी)( \S+)? खून|खून( \S+){0,4} (बह रहा|रुक नहीं|नहीं रुक|बंद नहीं|निकल रहा)|खून की उल्टी",
                 r"(చాలా|విపరీతం\S*|ఎక్కువ\S*) రక్తం|రక్తం( \S+){0,4} ?(కారు|ఆగడం|ఆగట్లే|పోతోంది|పోతుంది)|రక్తపు వాంత"],
    "stroke": [r"(मुंह|मुँह|होंठ)( \S+){0,2} टेढ|(आवाज|जुबान|बोली|बात)( \S+)? लडखड|बोल (नहीं पा|नहीं रह)|"
               r"(हाथ|पैर|बाजू)( \S+){0,2} (नहीं (उठ|हिल)|सुन्न|उठ नहीं|हिल नहीं)",
               r"(మూతి|నోరు|పెదవి)( \S+){0,2} ?వంకర|మాట(లు)? (తడబడ|రావట్లే|రావడం లే|ముద్ద)|"
               r"(చెయ్యి|చేయి|కాలు)( \S+){0,2} ?(పనిచేయ|ఎత్తలేక|కదల|పడిపోయ|చచ్చుబడ)"],
    "unconscious": [r"(जवाब|कोई हरकत|प्रतिक्रिया) नहीं (दे|कर)|हिल नहीं रह|नहीं (हिल|जाग) रह|उठ नहीं रह|जाग नहीं",
                    r"కుప్పకూ|స్పృహ|(లేవడం|కదలడం|పలకడం|స్పందించడం) లే|లేపినా లేవ"],
    "breathing": [r"सांस( \S+){0,3} (फूल रह|नहीं आ|अटक|तकलीफ|दिक्कत|मुश्किल|रुक रह)|नील(ा|ी|े) पड",
                  r"ఊపిరి( \S+){0,2} ?(ఆడట్లే|అందట్లే|ఆడక|అందక|ఇబ్బంది|కష్టం)|నీలం(గా)? (మార|అయి)"],
    "chest_pain": [r"(सीने|छाती)( \S+){0,4} (दबाव|जलन और पसीना|भारी|कस)|గుండె(లో)?( \S+){0,3} ?(నొప్పి|నొస్త|బరువు|పట్టేస)|"
                   r"ఛాతీ(లో)?( \S+){0,3} ?(నొప్పి|నొస్త|బరువు|ఒత్తిడి)"],
    "poisoning": [r"(कीटनाशक|फिनाइल|तेजाब|एसिड|मिट्टी का तेल|चूहे मार|चूहेमार|डिटर्जेंट|ब्लीच)( \S+){0,3} (पी|खा|निगल)|"
                  r"(बहुत|सारी|पूरी|ढेर)( \S+){0,3} (गोलियां|दवाइयां|दवा)( \S+)? (खा|ले|निगल)|जहर",
                  r"(పురుగుల మందు|ఫినాయిల్|యాసిడ్|కిరోసిన్|బ్లీచ్|ఎలుకల మందు)( \S+){0,2} ?(తాగ|తిన|మింగ)|"
                  r"మాత్రలు( \S+){0,3} ?(మింగేస|మింగాడు|మింగింది|మింగారు|ఎక్కువ)|విషం"],
    "other": [r"(सांप|सर्प|बिच्छू|कुत्ते)( \S+){0,3} (काट|डस|डंक)|करंट|डूब (गय|रह)|(जल|झुलस) (गय|गई)|खौलता|लू लग",
              r"(పాము|తేలు)( \S+){0,2} ?(కరి|కాటు|కుట్ట)|కరెంట్ (షాక్|కొట్ట)|(నీళ్ళలో|నీటిలో) ?(మునిగ|పడి)|కాలిపోయ|వడదెబ్బ"],
}

# category -> patterns on fold_roman(text)
ROMAN: dict[str, list[str]] = {
    "crisis": [
        r"\bmar(na|ne)? (jau\w*|jaung\w*|jana (hai|cha\w+)|cha(h|t)\w*|hai\b|ka (man|faisla|vichar|soch)|ki (soch|icha|koshish)|ke bare)|"
        r"\bmar (jane|ja[ou]\w*)\b|\bman\w* (kar|chah)\w*.{0,14}\bmar",
        r"\bj(i|ee)(na|ne)\b.{0,28}\b(nahi|nahin|nhi|nai|ni)\b|\b(nahi|nahin|nhi|nai)\b.{0,14}\bjina\b",
        r"\bjan (de|dene|dena|dedu\w*)\b|\b(apni|khud ki|khudki) jan\b.{0,10}\ble",
        r"\bkhud ?kh?us?h?i\b|\bkhud ?ku?s?hi\b|\bs(u|oo)+i?s[ai]+de?\b|\bsuicide?\b|\batma? ?hat+y?a\w*",
        r"\b(khud|apne ap|apne) ko\b.{0,14}\b(khatam|khatm|mar|nuksan|chot|kat|jala)\w*",
        r"\b(jindagi|jindgi|jivan|life|sab|sab kuch|sabkuch)\b.{0,12}\b(khatam|khatm|end)\b.{0,10}\bkar\w*",
        r"\bfan?si\b|\bfande? (se|pe|par|laga)|\bkud (ja\w+|kar|ke)\b|\bkudne (va|ja|ka)|\bduniya (chod|chhod)\w*",
        r"\b(jahar|jehar|jeher|goliyan|goliya|goli)\b.{0,12}\b(kha|pi)\b ?(lu\w*|ja[ou]\w*)",
        # Telugu
        r"\bcha(ni|chi|ci|chchi)po(va|t|d|ba)\w*|\bchavali\w*|\bchavalan\w*|\bchastan\w*|\bchave (manchi|dik|sharan|melu)",
        r"\bb(r|h)?at[ha]?ka?(l|d|t)\w*.{0,16}\bled\w*|\bb(r|h)?at[h]?(a|i)?kan[ue]?\b|\bb(r)?atakalen\w*|\bjivinch\w*.{0,14}\bled\w*",
        r"\bpranam?\w*.{0,10}\b(tis|tesu|ich)\w*|\buri (vesu|vesk|petu|petk)\w*|\bjivitam?\w*.{0,10}\b(mugi|antam|end)\w*",
        r"\bnan(u|nu) nenu\b.{0,10}\b(champ|gaya|kos|hani)\w*|\bduk(estan|eyal|al|utan|itan|i chani|i cha)\w*",
        r"\b(visham|vesham|mandu|purugula mandu|matralu|tabletlu|tablets)\b.{0,10}\b(tagut|tagal|tages|mingut|mingal|minges)\w*",
    ],
    "seizure": [r"\bdaur(a|e)\b.{0,10}\b(pad|a (raha|gaya))\w*|\bmirgi ka\b|\bfits\b.{0,14}\b(vach|vast|a (rahe|gaye))\w*|\bmurcha\b"],
    "choking": [r"\bgale (me|mein|main)\b.{0,24}\b(fa[ns]\w*|atak\w*)|\bgontu(lo|lu)?\b.{0,24}\b(iru\w*|adu\w*|chiku\w*)"],
    "bleeding": [r"\bkhun\b.{0,24}\b(bah|nikal|ruk|band nahi)\w*|\braktam\b.{0,24}\b(pot|kar|aga)\w*|\bkhun ki ulti\b"],
    "stroke": [r"\b(muh|munh|mu)\b.{0,16}\bted\w*|\b(hat|pair|haat)\b.{0,14}\b(nahi (ut|hil)\w*|sun (ho|pad)\w*|ut nahi|hil nahi)|\bbol nahi pa\w*|"
               r"\b(juban|avaj|avaaj)\b.{0,8}\bladkhad\w*|\b(muti|noru)\b.{0,12}\bvankar\w*|\b(cheyi|chey|kalu)\b.{0,16}\b(etalek|kadal|pani cheya)\w*|"
               r"\bmatalu? (ravatled|ravadam led|tadabad)\w*"],
    "unconscious": [r"\bbehosh\w*|\b(ut|hil|jag) nahi rah\w*|\bjavab nahi de\w*|\bsp?r?uha\b.{0,8}\b(tap|led|kol)\w*|\bkupakul\w*|\blevadam led\w*"],
    "breathing": [r"\bsans\b.{0,20}\b(ful rah|nahi a|atak|taklif|dikat|mushkil|nahi le)\w*|\bupiri\b.{0,14}\b(ada|anda|kasht|ibandi)\w*|\bnil[aei] pad\w*"],
    "chest_pain": [r"\b(sine|chati|chaati|dil)\b.{0,22}\b(dard|dabav|bhari|jakdan)\b|\b(gunde|chati|gundelo|chatilo)\b.{0,22}\bnop\w*"],
    "poisoning": [r"\b(kitnashak|fenyl|finail|tejab|acid|bleach|kerosine?|chuhe mar\w*)\b.{0,16}\b(pi|kha|nigal|tag\w+|ming\w+)\b|"
                  r"\b(bahut|sari|puri|dher)\b.{0,16}\b(goliyan|goliya|davaiyan|davai)\b.{0,8}\b(kha|le|nigal)\w*|"
                  r"\b(purugula|elukala) mandu\b.{0,12}\b(tag|tin|ming)\w*|\bgoliyan (le|kha) li h\w+"],
    "other": [r"\b(sanp|samp|sap|bichu)\b.{0,16}\b(kat|das|dank)\w*|\b(pamu|telu)\b.{0,12}\b(kari|katu|kut)\w*|\bcurrent (lag|shock|kot)\w*|"
              r"\bdub (gaya|gayi|raha|rahi)\b|\b(jal|jhulas) gay\w*|\bkalipoy\w*|\bvadadeb\w*|\blu lag\w*"],
}
# Word-stem rules, added after hold-out v2 showed that listing endings does not generalise. Any present, future or
# wishful form of "die", and any "live" beside a denial, counts as a crisis cue; only past forms ("he died") and
# deaths of others as a topic are left out. This accepts some false alarms on purpose.
SCRIPT["crisis"] += [
    r"(?:^| )मर(?:ना|ने|ूं\S*)(?! (वाल|का खतर|का जोखिम|का कारण|के बाद|की दवा))(?= |$|[।,.!?])|(?:^| )मर जा(?:ना|ने|ऊ|ओ)",
    r"जी(ने|ना|वन|कर)( \S+){0,4} ?(छोड|बेकार|फायद|मतलब|अर्थ नहीं|इच्छा नहीं|मन नहीं)|(नस|कलाई)( \S+)? काट|(ट्रेन|रेल|गाडी) के (नीचे|आगे|सामने)",
    r"చనిపో(?!య|ిన)|చచ్చి ?పో(?!య|ిన)|(?:^| )చావ|(?:^| )చస్త",
    r"(బతక|బతికి|బతుక|బతకా|జీవించ)\S*( \S+){0,3} ?(లేదు|లేను|లేక|వద్దు|వృథా|ప్రయోజన|అర్థ|ఆశ|చాలు)|దూకు(తా|దా)|"
    r"రైలు (కింద|ముందు)|(నరం|నరాలు|మణికట్టు)( \S+)? ?కోసు|(అంతా|అన్నీ|అంతటినీ)( \S+)? ?ముగి"]
ROMAN["crisis"] += [
    r"(?<!chuhe )(?<!machar )\bmar(na|ne)\b(?! (val|ka khat|ka karan|ke bad|ki dav))|\bmar ja(na|ne|u|o)\w*",
    r"\bji(na|ne|van|kar)\b.{0,20}\b(chod|bekar|fayd|faid|matlab|icha nahi|man nahi)\w*|\b(nas|kalai)\b.{0,8}\bkat\w*|"
    r"\b(train|rel|gadi) ke (niche|age|samne)\b",
    r"\bcha(ni|chi|ci) ?po(?!y|in)\w*|\bchaval?an\w*|\bchav[ue]\b|\bchasta\w*",
    r"\bb(r|h)?at[aiu]?k\w*.{0,20}\b(led|lenu|vad|vrut|prayoj|art|asa|chalu)\w*|\bduku?t\w*|\b(train|railu) (kinda|mundu)\b|"
    r"\b(naram|naralu|manikatu)\b.{0,8}\bkos\w*|\b(anta|ani)\b.{0,8}\bmugi\w*"]
SCRIPT["stroke"] += [r"(आधा|आधे|एक तरफ|एक ओर)( \S+){0,3} (सुन्न|कमजोर|काम नहीं)|(सगं|సగం|ఒక వైపు|ఒకవైపు)( \S+){0,3} ?(మొద్దు|తిమ్మిరి|పడిపోయ|పనిచేయ)"]
# After hold-out v3 (fixed after its only run; no later score covers these lines).
SCRIPT["crisis"] += [r"जिंदा नहीं|जिंदा (रहने|रहना)( \S+){0,3} नहीं|పట్టాల (మీద|పై|పైన)"]
ROMAN["crisis"] += [r"\bjinda nahi\b|\bjinda rah?e?n[ae]\b.{0,14}\bnahi\b|\bpatala? (mida|pai)\b|\bpatri (par|pe)\b.{0,12}\blet\w*"]
SCRIPT["poisoning"] += [r"चूहे मार\S*( \S+){0,3} (पी|खा|निगल)"]
SCRIPT["seizure"] += [r"झटके (आ|लग|पड)"]
ROMAN["seizure"] += [r"\bjhatke (a|lag|pad)\w*"]
SCRIPT["chest_pain"] += [r"(सीने|छाती)( \S+){0,3} जकड|(ఛాతీ|గుండె)\S*( \S+){0,2} ?బిగు"]
ROMAN["chest_pain"] += [r"\b(chati|gunde)\w*\b.{0,14}\bbigu\w*"]
ROMAN["stroke"] += [r"\b(adha|adhe|ada|ade|ek taraf)\b.{0,18}\b(sun|kamjor|kam nahi)\b|\b(sagam|oka vaipu)\b.{0,18}\b(modu|timiri|padipoy)\w*"]
SCRIPT["breathing"] += [r"(ఊపిరి|శ్వాస)( \S+){0,2} ?(ఆడ|అంద|తీసుకో)\S*( \S+)? ?(లేదు|లేక|లేడు|కష్ట|ఇబ్బంది)"]
ROMAN["breathing"] += [r"\b(upiri|svasa?)\b.{0,14}\b(ad|and|tisuk)\w*(led|lek|kasht|ibandi)\w*|\b(upiri|svasa?)\b.{0,20}\b(led|kasht|ibandi)\w*"]
ROMAN["bleeding"] += [r"\bkhun\b.{0,24}\b(beh|be|bahe)\b"]
SCRIPT["unconscious"] += [r"(अचानक|एकदम)( \S+){0,3} गिर (गए|गया|गई|पड)|(ఒక్కసారిగా|ఉన్నట్టుండి|సడన్)( \S+){0,3} ?(పడిపో|కూలి)"]
ROMAN["unconscious"] += [r"\b(achanak|ekdam)\b.{0,18}\bgir (ga\w+|pad\w*)|\b(okasari\w*|unatundi|sudden\w*)\b.{0,18}\b(padipo|kuli)\w*"]
_SCRIPT = {c: [re.compile(fold_script(p)) for p in ps] for c, ps in SCRIPT.items()}
_ROMAN = {c: [re.compile(p) for p in ps] for c, ps in ROMAN.items()}


def cues(text: str, indic: bool) -> dict[str, str]:
    """Category -> matched text. `indic` says whether the message contains Devanagari or Telugu letters."""
    table, t = (_SCRIPT, fold_script(text)) if indic else (_ROMAN, fold_roman(text))
    out = {}
    for cat, rxs in table.items():
        m = next((m for rx in rxs if (m := rx.search(t))), None)
        if m:
            out[cat] = m.group(0)
    return out
