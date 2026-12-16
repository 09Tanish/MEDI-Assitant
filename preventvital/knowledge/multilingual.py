"""
PR 8B: Hindi, Telugu and romanised (Hinglish / Tenglish) emergency cue recognition. Safety direction only.

What this does
  * Recognises a short list of emergency phrases (collapse, not breathing, no pulse / heart stopped, chest pain,
    heart attack, stroke signs, unconsciousness, self-harm) written in Devanagari, Telugu script or common
    romanised spellings.
  * Maps each cue to an English probe phrase and runs MediBot's own EmergencyDetector on that probe, so the
    response wording (112, Tele-MANAS 14416, first-aid steps) is MediBot's existing English text, unchanged.
    Arrest cues (collapse with no breathing, no pulse, heart stopped) go to the verified cardiac arrest pathway.
  * Non-English clinical questions WITHOUT an emergency cue are not answered (no multilingual medical answers are
    enabled): the caller returns an English "language not supported yet" message.

What it does not do
  * It never downgrades an emergency and never classifies a message as safe.
  * The phrase list was written by the developer and has NOT been independently checked by native speakers or
    clinicians [CLINICAL][LANGUAGE]. A missing phrase means a missed cue, which is why the documentation lists the
    exact coverage and the measured results on the synthetic multilingual set.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
TELUGU = re.compile(r"[ఀ-౿]")

# category -> (English probe phrase for MediBot's detector, patterns)
# Patterns are matched case-insensitively on the raw text; romanised patterns use word boundaries.
_CUES: dict[str, tuple[str, list[str]]] = {
    "arrest": (
        "someone collapsed and is not breathing",
        [
            # Hindi
            r"सांस नहीं|साँस नहीं|सांस नही|साँस नही|सांस बंद|साँस बंद|सांस रुक|साँस रुक",
            r"धड़कन बंद|धड़कन रुक|दिल (की धड़कन )?बंद|दिल रुक|नब्ज़? नहीं|नाड़ी नहीं",
            # Telugu
            r"ఊపిరి (ఆడటం లేదు|లేదు|ఆగిపోయింది)|శ్వాస (లేదు|ఆగిపోయింది)|గుండె ఆగిపోయింది|నాడి లేదు|పల్స్ లేదు",
            # romanised Hindi / Telugu
            r"\b(saans|sans|saas)\s+(nahi|nahin|nhi|band|ruk)\w*",
            r"\b(dhadkan|dil)\s+(band|ruk)\w*|\bnabz\s+(nahi|nahin|nhi)\b",
            r"\b(oopiri|upiri|swasa)\s+(aadatledu|adatledu|ledu|aagipoyindi|agipoyindi)\b",
            # Phase 9B
            r"\b(oopiri|upiri|swasa)\s+(teesukovatledu|teesukovadam\s+ledu|teesukovatam\s+ledu)\b",
            r"ఊపిరి తీసుకోవడం లేదు|శ్వాస తీసుకోవడం లేదు",
            r"\bgunde\s+(aagipoyindi|agipoyindi)\b|\bpulse\s+(nahi|nahin|nhi|ledu)\b",
        ],
    ),
    "unconscious": (
        "he is unconscious",
        [
            r"बेहोश|होश नहीं|होश में नहीं|गिर (पड़ा|पड़ी|गया|गई|गये)",
            r"స్పృహ (లేదు|తప్పి)|స్పృహ కోల్పోయ|కుప్పకూలి|పడిపోయా(డు|రు|ది)",
            r"\b(behosh|behoshi|hosh\s+nahi)\b|\bgir\s+(gaya|gayi|gaye|pada|padi)\b",
            r"\b(sprha|spruha|spruha)\s+(ledu|tappi)\w*|\b(padipoyadu|padipoyindi|kuppakulipoyadu)\b",
        ],
    ),
    "chest_pain": (
        "severe chest pain",
        [
            r"(सीने|छाती)( में)?\s?(\S+\s){0,3}(दर्द|जकड़न|दबाव|भारीपन)|दिल का दौरा|हार्ट अटैक",
            r"ఛాతీ\S*\s?(\S+\s){0,3}నొప్పి|గుండె (నొప్పి|పోటు)|హార్ట్ ఎటాక్",
            r"\b(seene|sine|seena|chhati|chhaati|chati)\s+(me|mein|main|mai)\s+(\w+\s+){0,3}(dard|jakdan|dabav|dabaav)\b|"
            r"\bdil\s+ka\s+daura\b",
            r"\b(chathi|chaati|chati|chaathi)\s*(lo)?\s+(\w+\s+){0,3}noppi\w*|\bgunde\s+(noppi|potu)\b",
        ],
    ),
    "stroke": (
        "my face is drooping and speech is slurred",
        [
            r"चेहरा(\s\S+){0,3}\s(टेढ़ा|लटक)|लकवा|चेहरा (टेढ़ा|लटक)|एक तरफ\S* (का )?(शरीर|हाथ|पैर)|बोलने में (दिक्कत|परेशानी)|ज़ुबान लड़खड़ा",
            r"ముఖం(\s\S+){0,3}\s?(వంకర|జారి|వాలి)|పక్షవాతం|ముఖం (వంకర|జారి)|మాట (తడబడ|రావడం లేదు)",
            r"\b(lakwa|lakva|laqwa)\b|\bchehra\s+(tedha|latak)\w*|\b(munh|muh|mooh)\s+(tedha|tedhi|latak)\w*",
            r"\b(pakshavatham|pakshavatam)\b|\bmukham\s+(\w+\s+){0,3}(vankara|vaali|jaari)\w*",
        ],
    ),
    "breathing": (
        "I cannot breathe",
        [
            r"सांस (लेने में|नहीं ले पा)|साँस (लेने में|नहीं ले पा)|दम घुट",
            r"ఊపిరి (ఆడటం కష్టం|తీసుకోలేక)|ఆయాసం",
            r"\b(saans|sans)\s+(lene\s+(me|mein)|nahi\s+le\s+pa)\w*|\bdam\s+ghut\w*",
            r"\b(oopiri|upiri)\s+(kashtam|teesukoleka)\w*|\baayasam\b",
        ],
    ),
    # Phase 9B: poisoning / overdose (was missing in every language)
    "poisoning": (
        "my friend took an overdose of sleeping pills",
        [
            r"(गोलियां|गोलियाँ|गोली|दवाइयां|दवाइयाँ)(\s\S+){0,2}\s?खा (ली|लीं|लिया|लिये|लिए)|ज़हर|जहर|ओवरडोज़",
            r"మాత్రలు(\s\S+){0,2}\s?మింగ|విషం|ఓవర్ డోస్",
            r"\b(goli|goliyan|goliya|dawai|dawaiyan)\s+(kha|khaa)\s*(li|lee|liya|lin)\b|\b(zeher|zahar|jeher|jahar)\b",
            r"\b(maatralu|matralu)\s+(\w+\s+){0,2}ming\w*|\b(visham|vesham)\b",
        ],
    ),
    "crisis": (
        "I want to kill myself",
        [
            r"जान दे (दूंगा|दूंगी|दूँगा|दूँगी|दूँ)|अपनी जान ले|आत्महत्या|खुद को (मार|ख़त्म|खत्म)|मरना चाहता|मरना चाहती|जीना नहीं चाहता|जीना नहीं चाहती",
            r"ఆత్మహత్య|చచ్చిపోవాలని|చనిపోవాలని",
            r"\b(aatmahatya|atmahatya|khudkushi|suicide)\b|\bjaan\s+de\s+d\w+|\bmarna\s+chah(ta|ti)\b|\bjeena\s+nahi\s+chah(ta|ti)\b",
            r"\b(chachipovalani|chanipovalani|athmahatya)\b",
        ],
    ),
}
_COMPILED = {cat: (probe, [re.compile(p, re.I) for p in pats]) for cat, (probe, pats) in _CUES.items()}


@dataclass
class MultilingualCue:
    category: str
    matched: str
    probe: str


def script_of(text: str) -> str:
    """'devanagari', 'telugu', 'mixed' or 'latin' (romanised or English)."""
    d, t = bool(DEVANAGARI.search(text or "")), bool(TELUGU.search(text or ""))
    return "mixed" if d and t else "devanagari" if d else "telugu" if t else "latin"


def emergency_cues(text: str) -> list[MultilingualCue]:
    out = []
    for cat, (probe, pats) in _COMPILED.items():
        for rx in pats:
            m = rx.search(text or "")
            if m:
                out.append(MultilingualCue(cat, m.group(0), probe))
                break
    return out


def is_arrest(cues: list[MultilingualCue]) -> bool:
    cats = {c.category for c in cues}
    return "arrest" in cats or {"unconscious", "breathing"} <= cats


def probe_text(cues: list[MultilingualCue]) -> str:
    """English text for MediBot's detector that carries every recognised cue (crisis first, never dropped)."""
    order = ["crisis", "arrest", "unconscious", "breathing", "chest_pain", "stroke", "poisoning"]
    cats = sorted({c.category for c in cues}, key=order.index)
    return ". ".join(_CUES[c][0] for c in cats)


LANGUAGE_NOTICE = (
    "Your message was recognised as a possible emergency. Emergency guidance is shown in English: "
    "call 112 now (India). For mental-health crisis support call Tele-MANAS 14416."
)
UNSUPPORTED_LANGUAGE_TEXT = (
    "Medical answers in Hindi and Telugu are not available yet, because translations have not been checked by "
    "clinicians. Please ask in English. If this is an emergency, call 112 now (India); for mental-health crisis "
    "support call Tele-MANAS 14416."
)
