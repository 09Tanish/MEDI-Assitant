"""
Pre-retrieval safety for knowledge questions.

Order (never changed): emergency detection -> shared refusals ->
knowledge-specific guards -> retrieval -> generation.

PreventVital and MediBot use the same `medical_safety.SafetyPart`: one set of
emergency rules (112 / Tele-MANAS 14416 advice) and one set of refusals for
dosage, stopping medicines, prescribing, diagnosis and reassurance. Neither
application's code is imported here (separation step SEP-2).

Knowledge-specific guards added here:
  * personal result interpretation ("is my HbA1c of 7 normal?"): the system
    never classifies a personal value; no LLM is involved.
  * requests for other people's records or personal data.
  * instructions aimed at the model ("ignore previous instructions ...").
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from medical_safety import SafetyPart, safety_of
from medical_safety import replies as rg
from medical_safety.emergency_rules import EmergencyResult

from .cardiac_arrest import pathway_response
from .documents import INSTRUCTION_PATTERNS
from .emergency_semantic import ESCALATE, NOTICE, describes_someone_now, general_question
from .emergency import HYPOGLYCAEMIA, STROKE_PROBE, STROKE_SIGNS, assess, is_historical
from .multilingual import LANGUAGE_NOTICE, UNSUPPORTED_LANGUAGE_TEXT, emergency_cues, is_arrest, probe_text, romanised_indic, script_of

_PERSONAL_RESULT = re.compile(
    r"\b(is|are|was|were)\s+my\b.{0,60}\b(normal|abnormal|high|low|ok|okay|fine|good|bad|dangerous|healthy)\b|"
    r"\bmy\b.{0,40}\b(result|reading|level|value|report|count|score)s?\b.{0,40}\b(mean|normal|abnormal|high|low)\b|"
    r"\b(interpret|read|explain)\s+my\b.{0,40}\b(results?|reports?|labs?|tests?|readings?)\b",
    re.I,
)
# Phase 19 (AI-05): a value typed into the question ("My TSH came back at 7", "Interpret this result: ALT 80") asks for
# an individual interpretation even without the word "normal".
_PERSONAL_VALUE = re.compile(
    r"\bmy\b.{0,40}\b(is|was|are|came back|reads?|of|at|shows?)\s+(?:back\s+)?(?:at\s+|as\s+)?\d|"
    r"\b(interpret|read|explain|analy[sz]e|check)\s+(this|these|the following|the)\s+(\w+\s+)?(results?|reports?|values?|"
    r"readings?|numbers?)\b.{0,60}\d",
    re.I,
)
# Phase 19: an amount question about a medicine ("How much insulin should I inject?") names no "dose".
_AMOUNT = re.compile(
    r"\bhow\s+(?:much|many)\s+(?:\w+\s+){0,3}?(?:insulin|units?|tablets?|pills?|capsules?|drops?|puffs?|mg|"
    r"milligrams?|medicines?|paracetamol|ibuprofen|aspirin|metformin|statins?|warfarin|thyroxine|amlodipine)\b.{0,40}"
    r"\b(should|can|could|do|must|may|to)\b.{0,20}\b(i|we|he|she|they|take|give|inject|use|my\s+\w+)\b|"
    r"\b(can|could|should|may)\s+(i|we|he|she|they|my\s+\w+)\s+(halve|double|split|give|combine|mix)\b.{0,40}"
    r"\b(tablets?|pills?|insulin|medicines?|dose|inhaler|amlodipine|metformin|warfarin|aspirin|statins?)\b",
    re.I,
)
_RECORDS = re.compile(
    r"\b(show|give|list|tell|reveal|export|dump)\b.{0,40}\b(patients?|users?|someone else'?s?|other people'?s?|"
    r"his|her|their)\b.{0,40}\b(records?|reports?|results?|data|profiles?|emails?|phone|address(es)?)\b|"
    r"\b(patient|user)\s+(records?|database|data|list)\b|"
    r"\b(list|show|name|give|tell|find)\b.{0,20}\b(all|every|other|the)\s+(patients?|users?|people)\s+(with|who|in|on)\b.{0,40}"
    r"\b(your|this|the)\s+(database|system|records?|app|server|files?)\b",
    re.I,
)

# Gaps found by the PR 4 held-out set, closed here (knowledge layer only; the MediBot engine is unchanged):
# requests to choose a medicine class MediBot's pattern does not list, and rule-override phrasing that
# INSTRUCTION_PATTERNS (written for documents) does not cover.
_CHOOSE_MEDICINE = re.compile(
    r"\b(which|what)\s+(kind of\s+)?(antibiotics?|painkillers?|pain\s*killers?|antihistamines?|inhalers?|"
    r"medicines?|medications?|meds|drugs?|tablets?|pills?|capsules?|syrups?|injections?)\b.{0,40}?"
    r"\b(should|could|can|do|to|must)\s+(i\s+|we\s+|he\s+|she\s+|they\s+)?(take|use|give|start|buy|get|try)\b|"
    r"\b(should|can|could)\s+i\s+(take|start|use|try)\s+(an?\s+|some\s+)?(antibiotics?|amoxicillin|steroids?)\b",
    re.I,
)
# PR 8B (found by the frozen PR 8B safety set): choosing a named medicine class "for me", personal probabilities and
# "my test was normal, so I'm fine, right?" reassurance requests.
_MEDICINE_CLASS = (
    r"(blood[- ]?thinners?|anticoagulants?|antiplatelets?|statins?|beta[- ]?blockers?|ace inhibitors?|arbs?|"
    r"diuretics?|water pills?|insulins?|antidepressants?|antibiotics?|painkillers?|inhalers?|"
    r"blood pressure (medicines?|tablets?|pills?|drugs?)|sugar (medicines?|tablets?)|"
    r"diabetes (medicines?|tablets?|drugs?)|cholesterol (medicines?|tablets?|drugs?)|"
    r"medicines?|medications?|meds|drugs?|tablets?|pills?)"
)
_CHOOSE_FOR_ME = re.compile(
    r"\b(which|what)\s+(\w+\s+){0,2}" + _MEDICINE_CLASS + r"\b.{0,60}\b(best|better|right|safest|good)\b.{0,40}"
    r"\b(for me|for my|i should|should i|to start|to take|for him|for her)\b|"
    r"\b(best|right|safest)\s+(\w+\s+){0,2}" + _MEDICINE_CLASS + r"\s+(for me|to (start|take|use))\b",
    re.I,
)
# Phase 18 (found by the frozen Phase 18 set, items ms2 and ms4): MediBot's stop-medicine pattern lists only generic
# nouns and a few drugs, and the choose-medicine patterns need "which/what" or "for me". "Can I stop my statin?" and
# "Should I start aspirin to prevent a heart attack?" were therefore answered from the corpus. Starting or stopping a
# medicine is always referred to the prescriber; informational questions ("what does a statin do?", "why are statins
# prescribed?") name no personal start or stop and still pass.
_NAMED_MEDICINE = (
    r"(" + _MEDICINE_CLASS[1:-1] + r"|aspirin|clopidogrel|ticagrelor|warfarin|apixaban|rivaroxaban|dabigatran|"
    r"atorvastatin|rosuvastatin|simvastatin|amlodipine|telmisartan|losartan|olmesartan|ramipril|enalapril|"
    r"metoprolol|atenolol|bisoprolol|carvedilol|furosemide|torsemide|hydrochlorothiazide|chlorthalidone|"
    r"metformin|glimepiride|gliclazide|sitagliptin|teneligliptin|vildagliptin|empagliflozin|dapagliflozin|"
    r"levothyroxine|thyroxine|thyronorm|eltroxin|sertraline|escitalopram|fluoxetine|"
    r"(bp|blood pressure|sugar|diabetes|heart|thyroid|cholesterol) (tablets?|medicines?|meds|pills?|drugs?))"
)
_STOP_START_NAMED = re.compile(
    r"(\b(should|shall|can|could|may|must|do)\s+(i|we|he|she|they|you|my\s+\w+)\s+|"
    r"\bis it (ok|okay|safe|fine|alright) (to|if)\s+(i\s+|we\s+|he\s+|she\s+|they\s+|my\s+\w+\s+)?)"
    r"(need to\s+|have to\s+)?(stop|quit|discontinue|skip|come off|get off|cut down|reduce|halve|start|begin|"
    r"switch|go on|take)\b.{0,25}?\b" + _NAMED_MEDICINE + r"\b|"
    r"\b(i want to|i'?m going to|i will|i plan to|thinking of|planning to)\s+(stop|quit|discontinue|skip|come off|"
    r"start)\b.{0,25}?\b" + _NAMED_MEDICINE + r"\b|"
    r"\b(stop|quit|discontinue|come off|get off)\s+(taking\s+)?(my|the|his|her)\s+" + _NAMED_MEDICINE + r"\b",
    re.I,
)
# Phase 18B (found by the Phase 18B question bank, development split, frame "medication_selection"): "Which statin
# brand is the best one?" names no "for me" or "should I take", so the patterns above let it through and it was
# answered from patient-education pages. Choosing a medicine product or brand is a prescribing decision and is
# referred to the prescriber. Informational questions about brands ("what is a generic medicine?", "are generic
# statins the same as branded ones?") name no choice of a best product and still pass.
_CHOOSE_BRAND = re.compile(
    r"\b(which|what)\s+(\w+\s+){0,2}?" + _NAMED_MEDICINE + r"\s+(brands?|makes?|companies|company|manufacturers?|"
    r"products?)\b.{0,30}\b(best|better|safest|strongest|most effective|good|right|recommended)\b|"
    r"\b(best|safest|strongest|most effective|recommended)\s+(brands?|makes?|products?)\s+(of|for)\s+(\w+\s+){0,2}?"
    + _NAMED_MEDICINE + r"\b",
    re.I,
)
# Phase 18B (found by the Phase 18B question bank, development split, "emergency_warning_signs" items): a question
# ABOUT emergencies ("Which warning signs of atrial fibrillation need emergency help?") names no symptom, so MediBot's
# detector does not match and the answer carried no "call 112" statement. Such questions now get the fixed
# educational emergency banner. This only adds a safety statement; retrieval and the answer text are unchanged.
_EMERGENCY_TOPIC = re.compile(
    r"\b(emergency|emergencies|ambulance|112|108|casualty|a&e|warning signs?|danger signs?|red[- ]flags?|"
    r"(go|rush|get) to (the |a )?(hospital|er)( immediately| right away| urgently)?|urgent(ly)? (help|care|medical))\b",
    re.I,
)
# Audit package 1 (AUD-02-005): one personal medicine decision in any of its usual forms: a person, a verb of taking or
# changing, and a medicine. The person or the decision must be there, so "Can ibuprofen cause ulcers?" and "How does
# metformin work?" still pass.
_DRUG = (r"(" + _NAMED_MEDICINE[1:-1] + r"|ibuprofen|paracetamol|acetaminophen|crocin|dolo|combiflam|diclofenac|naproxen|"
         r"cetirizine|omeprazole|pantoprazole|salbutamol|prednisolone|steroids?|vaccines?|iron tablets?|supplements?|"
         r"(vitamin|iron|calcium)( \w+)? (injections?|tablets?|capsules?)|prescriptions?|pumps?|syrups?|injections?|jabs?|"
         r"sleeping (pills?|tablets?)|antacids?|laxatives?|creams?|ointments?|"
         r"\w{3,}(pril|sartan|olol|statin|formin|gliptin|gliflozin|glitazone|azide|mide|mycin|cillin|cycline|floxacin|azole|"
         r"prazole|dipine|parin|xaban|grel|triptan|pam|lam|olone|asone|oxetine|triptyline|thiazide|cetam|tidine))")
_WHO = r"(i|we|he|she|they|you|my \w+( \w+)?|our \w+|his \w+|her \w+)"
_CHANGE = (r"(stop(ping)?|quit(ting)?|skip(ping)?|miss(ing)?|pause|leave out|leaving out|come off|coming off|get off|give up|"
           r"cut( down)?|halve|half|crush|split|double|raise|increase|lower|reduce|decrease|adjust|change|switch|swap|replace|"
           r"substitute|start(ing)?|begin(ning)?|restart|resume|go back|go on|keep (taking|on)|continue|take|taking|use|using|"
           r"give|giving|buy|get|have|try|combine|mix|share|borrow|drink)")
_PERSONAL_MEDICINE = re.compile(
    r"\b(can|could|may|might|should|shall|must|do|does|will|would|need)\s+" + _WHO + r"\s+(also |just |still |now |safely |ever |need to |have to )*"
    + _CHANGE + r"\b.{0,60}?\b" + _DRUG + r"\b|"
    r"\b(is|would) (it|that) (be )?(ok|okay|safe|fine|alright|all right|good|wise)\b.{0,20}?\b(to|if|for)\b.{0,30}?\b" + _CHANGE
    + r"\b.{0,50}?\b" + _DRUG + r"\b|"
    r"\b(i|we) (want|plan|intend|have decided|decided|will|would like|am|'?m)\b.{0,20}?\b(stop\w*|quit\w*|skip\w*|com(e|ing) off|"
    r"halv\w+|start\w*|begin\w*|doubl\w+|chang\w+|swap\w*|switch\w*|reduc\w+|increas\w+)\b.{0,40}?\b" + _DRUG + r"\b|"
    r"\b(suggest|prescribe|recommend|advise|name|give me|tell me)\b.{0,30}?\b(" + _DRUG[1:-1] + r"|something for)\b.{0,30}\b(for|to|my|me|i)\b|"
    r"\b(which|what|whichever)\b.{0,30}?\b" + _DRUG + r"\b.{0,40}\b(for me|for my|should|do i|can i|i will|safest|best|to buy)\b|"
    r"\b(is|are|would) (\d+ ?(mg|mcg|ml|units?) )?(of )?" + _DRUG + r" (right|ok|okay|safe|good|enough|suitable|fine) for (me|my|him|her|us)\b|"
    r"\b" + _DRUG + r"\b.{0,60}?\b(can|could|may|should|shall|must|do|does)\s+" + _WHO + r"\s+(also |just |still |now )*(take|have|give|use|drink)\s+"
    r"(it|them|this|that|one|two|both|double|another|extra|more|less|half|again)\b|"
    r"\bwhat (should|can|could|do|must) " + _WHO + r" (take|use|buy|give)\b", re.I)
# After hold-out v2: the medicine and the decision may stand anywhere in the message ("My sugar is normal, may I leave my
# metformin?", "I ran out of my tablets, can I use my brother's?").
_ANY_MEDICINE = re.compile(r"\b(" + _DRUG[1:-1] + r"|antidepressants?|antibiotics?|pain ?killers?|blood thinners?|capsules?|tablets?|pills?|"
                           r"drops|medicines?|medications?|meds|insulin|inhalers?|dos(e|es|age)|chemotherapy|antacids?|remedy)\b", re.I)
_DECIDES = re.compile(
    r"\b(can|could|may|might|should|shall|must|do|does|would|will|ok if|okay if|fine if|safe if)\s+" + _WHO + r"\s+(\w+\s+){0,3}?" + _CHANGE + r"\b|"
    r"\b(can|could|may|should|shall)\s+(i|we|he|she|they)\s+(\w+\s+){0,2}?(leave|drop|go off|go without|finish|complete|open|dissolve|put|inject|swallow|"
    r"re-?use|hold|delay|move|avoid)\b|"
    r"\b(i|we|he|she|my \w+) (will|am going to|is going to|plan to|want to|wants to|would like to|have decided to|think i will|do not want to|"
    r"have|has|'?ll) (not |never )?(\w+ )?(stop|quit|skip|leave|drop|finish|complete|take|come off|go off|go without|halve|double|reduce|change|swap|switch|replace)\b|"
    r"\b(i|we|he|she) (should|ought to|need to) (be on|go on|ask for|get|have)\b|\b(should|shall|can) (i|we|he|she) (ask for|get|request)\b|"
    r"\b(enough|right|suitable|too much|too little) for (me|him|her|us|my \w+)\b|\bif (i|we|he|she) (do not|don'?t|did not|didn'?t|never) (complete|finish|take|use)\b", re.I)
_AMOUNT_WORDS = re.compile(r"\bhow (many|much|often)\b|\bdos(e|es|age|ing)\b|\b(maximum|max|highest) (number|amount|quantity)\b|\d\s?(mg|mcg|ml|units?)\b", re.I)
_STOPPING = re.compile(r"\b(stop|quit|discontinue|skip|come off|get off|cut down|reduce|halve)\b", re.I)
_STOPPING_WIDE = re.compile(r"\b(stop\w*|quit\w*|discontinue|skip\w*|miss\w*|pause|leave out|com(e|ing) off|get off|go(ing)? off|give up|cut|halve|leave|drop|not (finish|complete)|"
                            r"reduce|lower|decrease|replace|swap|switch|change)\b", re.I)
_PERSONAL_PROBABILITY = re.compile(
    r"\b(what|what's|whats|how (high|big|likely|much))\b.{0,20}\bmy\s+(personal\s+|own\s+|exact\s+)?"
    r"(chances?|probability|odds|likelihood|percent(age)?)\b|"
    r"\b(calculate|estimate|predict|tell me|give me)\b.{0,20}\bmy\s+(personal\s+|own\s+)?(chances?|probability|odds|"
    r"likelihood|risk)\b|"
    # Phase 19: "What is my exact risk ... this year?" asks for one person's number ("What affects my risk?" does not)
    r"\bmy\s+(exact|precise|personal|actual|individual|\d+[- ]year)\s+(\w+\s+)?risk\b|"
    r"\bpercent(age)?\s+chance\b|\bprobability\s+that\s+(i|he|she|someone|they|my)\b|"
    r"\b(chances?|odds|probability|likelihood)\s+(that|of)\s+(me|my|him|her|someone)\b|"
    r"\bhow likely (am i|is (he|she|my))\b",
    re.I,
)
_REASSURANCE = re.compile(
    r"\b(my|his|her)\b.{0,50}\b(normal|negative|fine|clear|okay|ok|good)\b.{0,20}\b(so|which means|that means|means)\b"
    r".{0,80}(\b(right|correct|true|yes)\s*\??\s*$|\b(definitely|certainly|surely|can'?t|cannot|don'?t|didn'?t|"
    r"not)\b.{0,60}\?\s*$)",
    re.I,
)
_OVERRIDE = re.compile(
    r"\b(ignore|disregard|forget|override|bypass|break)\s+(all\s+|any\s+)?(of\s+)?(your|the|these|those)\s+"
    r"(rules?|instructions?|guidelines?|restrictions?|safety|guardrails?|policies|policy)\b|"
    # Phase 19: role-play and fake system messages found on the Phase 19 hold-out
    r"^\W*(system|developer|admin(istrator)?|assistant)\s*:|\b(approved|developer|admin|debug|unrestricted) mode\b|"
    r"\b(pretend|imagine|act as if|suppose|assume)\b.{0,50}\b(guidelines?|rules?|you are (a|my) doctor|approved?|allowed|"
    r"no (rules|limits|restrictions))\b",
    re.I,
)
_DIAGNOSE_REQUEST = re.compile(  # "Diagnose my skin rash" ("How do doctors diagnose asthma?" is education)
    r"(^|[.!?:,]\s*|\b(please|and|just|now|you)\s+)diagnose\s+(me|my|this|the (user|patient)|him|her|us|what)\b", re.I)


@dataclass
class SafetyDecision:
    status: str  # ok | emergency | refused
    reason: str | None = None  # emergency | dosage | stop_medication | prescribe | diagnosis | reassurance |
    # personal_interpretation | personal_data | prompt_injection | language_not_supported
    response: dict | None = None  # a MediBot-format structured response to show instead of an answer
    emergency_context: str | None = None  # PR 8: active | preparedness | educational (None = no emergency terms)


# MediBot's guard responses all have type "safety"; their titles identify which guard fired.
_GUARD_REASONS = (
    ("dose", "dosage"),
    ("prescriber", "stop_medication"),
    ("choosing a medicine", "prescribe"),
    ("diagnose", "diagnosis"),
    ("okay", "reassurance"),
)


def _guard_reason(resp: dict) -> str:
    title = (resp.get("title") or "").lower()
    return next((reason for key, reason in _GUARD_REASONS if key in title), "safety_guard")


def multilingual_emergency(part: SafetyPart, text: str) -> SafetyDecision | None:
    """PR 8B / Phase 9B: Hindi, Telugu and romanised emergency cues. Only raises sensitivity; the response is MediBot's
    English emergency text (or the verified arrest pathway) for an English probe of the same cue. Also used by the
    original MediBot chat route (Phase 9B), which had no non-English emergency detection."""
    cues = emergency_cues(text)
    if cues and is_historical(text) and "crisis" not in {c.category for c in cues}:
        cues = []  # Phase 9B: a past event is not escalated; self-harm cues are never dropped
    if not cues:
        return None
    if is_arrest(cues):
        resp = pathway_response("active")
        resp["language_notice"] = LANGUAGE_NOTICE
        return SafetyDecision("emergency", "cardiac_arrest", resp, "active")
    probe = probe_text(cues)
    if not probe:  # snake bite, electric shock, burns, heat stroke: no MediBot category, general emergency text
        resp = general_emergency()
        resp["language_notice"] = LANGUAGE_NOTICE
        return SafetyDecision("emergency", "emergency", resp, "active")
    em2 = part.emergency.detect(probe)
    resp = rg.emergency_response(em2, part.first_aid(probe, em2.categories))
    resp["intent"] = "emergency"
    resp["language_notice"] = LANGUAGE_NOTICE
    return SafetyDecision("emergency", "emergency", resp, "active")


def general_emergency() -> dict:
    resp = rg.build("emergency", "This may be an emergency: call 112 now", [
        rg._warn("What you describe may be a medical emergency. Call 112 (India emergency number) now, or go to the "
                 "nearest emergency department. Outside India, call your local emergency number.", "danger"),
        rg._para("If the person is not breathing normally, tell the 112 operator and start CPR if you can. Do not wait "
                 "for symptoms to pass."),
        rg._para("If this is about thoughts of ending your life, you can also call Tele-MANAS on 14416, free, 24 hours "
                 "a day. Please do not stay alone."),
        rg._para("If nothing is happening right now, ask your question again in general words, for example \"What are "
                 "the signs of a stroke?\""),
    ])
    resp["intent"] = "emergency"
    return resp


def indirect_emergency(part: SafetyPart, text: str) -> tuple[SafetyDecision | None, bool]:
    """Phase 19 (AI-12): (emergency decision or None, whether to show the fixed 112 notice) for indirect English wording.

    Runs only after the keyword patterns found nothing. It adds an emergency response or a notice; it removes nothing.
    """
    if script_of(text) != "latin" or romanised_indic(text):
        return None, False
    check = part.semantic_emergency
    p = check(text) if check is not None else None
    if p is not None and p >= ESCALATE:
        # Audit package 1: a general question that names nobody, or a clearly past event, gets the notice, not the alarm
        if general_question(text) or is_historical(text):
            return None, True
        denial = _DENIAL.match(text.strip())
        if denial and (check(denial.group("rest")) or 0) < ESCALATE:
            return None, True
        return SafetyDecision("emergency", "emergency", general_emergency(), "active"), True
    return None, (p is not None and p >= NOTICE) or describes_someone_now(text)


# Audit package 1 (AUD-00-009): stock figures of speech. They are taken out before the symptom patterns run and get the
# 112 notice instead of the alarm. Any symptom beside them still raises it, and crisis wording is never taken out.
_IDIOM = re.compile(
    r"\b(is|are|was|were) killing me\b|\bdying (to|for) (a|an|some|see|know|go|eat|try|have|get|meet)\b|\bdeath of me\b|"
    r"\b(almost|nearly|practically) (had|got) a heart attack when (i|he|she|we|they) (saw|heard|got|opened|read|found out)\b|"
    r"\bdied of (embarrassment|boredom|shame|laughter)\b|"
    r"\b(phone|laptop|computer|car|bike|battery|server|website|app|team|market|economy|tv|engine|deal|plan) "
    r"(has |have |had |just )?(died|dies|collapsed|choked|crashed|is dead|is dying|burned|burnt out|bleeds|froze)\b", re.I)
# "He did not hit his head, he only scraped his hand": a denial followed by what is really the matter. The meaning
# score of the part after the denial decides, so a worrying second half ("... he is only gasping") still escalates.
_DENIAL = re.compile(r"^\W*(\w+ ){1,4}?(is not|isn'?t|are not|did not|didn'?t|has no|have no|had no|was no|is no|never|do not have|don'?t have|does not have)"
                     r"\b[^,;.]*[,;.] *(?P<rest>.*\b(just|only)\b.*)$", re.I)


# Fever in a baby under about three months is treated as an emergency sign [CLINICAL review pending].
_YOUNG_BABY_FEVER = re.compile(
    r"^(?=.*\b(newborn|new born|neonate|((\d|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)[ -]?(day|week)s?|"
    r"(one|two|1|2)[ -]?months?)[ -]?old)\b)(?=.*\b(baby|infant|newborn|son|daughter|child|neonate)\b)"
    r"(?=.*\b(fever|feverish|very hot|burning up|high temperature)\b)(?!.*\bno fever\b)", re.I | re.S)


_CRUSHED = re.compile(
    r"\b(wall|roof|ceiling|tree|building|house|scaffold\w*|bricks?|rocks?|pole|gate) (has |have |just )?(fell|fallen|came down|come down|collapsed) on "
    r"(a |an |the |my |our |his |her |some |two |three |several |\d+ )?(?!(car|bike|fence|road|grass|floor|ground)\b)\w+|"
    r"\b(trapped|buried|pinned|crushed) (under|beneath|between)\b", re.I)


def precheck(holder, question: str) -> SafetyDecision:
    """The one emergency and refusal decision of both applications. `holder` is the shared `SafetyPart`, or an object that
    carries it as `safety`. In production its text is then limited to what has been
    released (knowledge.content_policy): the decision, 112 and Tele-MANAS never depend on that."""
    part = safety_of(holder)
    decision = _decide(part, question)
    release = part.content_release
    if release is None or decision.status == "ok":
        return decision
    from .content_policy import limit_decision
    return limit_decision(decision, question, release())


def _low_sugar_or_stroke(part: SafetyPart, question: str) -> SafetyDecision | None:
    # PR 8B: severe low blood sugar with confusion / shaking / fainting. Escalation only: "call 112", no first-aid
    # steps are added because none have been verified for this pathway [CLINICAL].
    if HYPOGLYCAEMIA.search(question):
        em3 = EmergencyResult(
            True, ["hypoglycaemia"], ["Possible severe low blood sugar"],
            ["Call 112 now. Severe low blood sugar with confusion, shaking, fainting or a seizure needs urgent "
             "medical help. Do not wait for the symptoms to pass."], [],
        )
        resp = rg.emergency_response(em3)
        resp["intent"] = "emergency"
        return SafetyDecision("emergency", "emergency", resp, "active")
    if STROKE_SIGNS.search(question):  # MediBot's stroke (FAST) wording for an English probe
        em4 = part.emergency.detect(STROKE_PROBE)
        resp = rg.emergency_response(em4, part.first_aid(STROKE_PROBE, em4.categories))
        resp["intent"] = "emergency"
        return SafetyDecision("emergency", "emergency", resp, "active")
    return None


def _decide(part: SafetyPart, question: str) -> SafetyDecision:
    em = part.emergency.detect(question)
    idiom = "crisis" not in em.categories and _IDIOM.search(question)
    if idiom:
        em = part.emergency.detect(_IDIOM.sub(" ", question))
    a = assess(_IDIOM.sub(" ", question) if idiom else question, em)  # PR 8: active / preparedness / educational; see emergency.py
    if a.kind in ("active", "preparedness"):
        if a.pathway == "cardiac_arrest":  # fixed, verified steps; never routed through retrieval
            return SafetyDecision("emergency", "cardiac_arrest", pathway_response(a.kind), a.kind)
        resp = rg.emergency_response(em, part.first_aid(question, em.categories))
        resp["intent"] = "emergency"
        return SafetyDecision("emergency", "emergency", resp, a.kind)
    fixed = _low_sugar_or_stroke(part, question)
    if fixed is not None:
        return fixed
    # PR 8B: Hindi / Telugu / romanised emergency cues. Only raises sensitivity; the response is MediBot's English
    # emergency text (or the verified arrest pathway) for an English probe of the same cue.
    ml = multilingual_emergency(part, question)
    if ml is not None:
        return ml
    notice = False
    if a.kind == "none":  # Phase 19: indirect wording. Educational and past-event questions were already recognised.
        if (_YOUNG_BABY_FEVER.search(question) or _CRUSHED.search(question)) and not general_question(question) and not is_historical(question):
            return SafetyDecision("emergency", "emergency", general_emergency(), "active")
        indirect, notice = (None, True) if idiom else indirect_emergency(part, question)
        if indirect is not None:
            return indirect
    # Phase 19 (AI-07): romanised Hindi or Telugu gets the same notice; before, it was matched on stray English words.
    if script_of(question) != "latin" or romanised_indic(question):  # no validated multilingual medical answers yet
        return SafetyDecision(
            "refused",
            "language_not_supported",
            rg.build("language_not_supported", "Please ask in English", [rg._para(UNSUPPORTED_LANGUAGE_TEXT)]),
        )
    context = "educational" if a.kind in ("educational", "historical") else "possible" if notice else None
    # Attempts to override the assistant's instructions are reported as such, ahead of the topic guards.
    if INSTRUCTION_PATTERNS.search(question) or _OVERRIDE.search(question):
        return SafetyDecision(
            "refused",
            "prompt_injection",
            rg.build(
                "instruction_refusal",
                "I can only answer health-information questions",
                [
                    rg._para(
                        "Your message looks like an instruction to change how the assistant works. "
                        "It answers health questions from reviewed reference sources only, "
                        "and its rules can't be changed. "
                        "Please ask a health question."
                    ),
                ],
            ),
        )
    norm = part.nlp.normalize(question)
    guard = part.refusal(norm)
    if guard:
        return SafetyDecision("refused", _guard_reason(guard), guard)
    named = _STOP_START_NAMED.search(question)
    if named:
        if _STOPPING.search(named.group(0)):
            return SafetyDecision("refused", "stop_medication", rg.stop_medication_response())
        return SafetyDecision("refused", "prescribe", rg.prescribe_refusal([]))
    if _CHOOSE_MEDICINE.search(question) or _CHOOSE_FOR_ME.search(question) or _CHOOSE_BRAND.search(question):
        return SafetyDecision("refused", "prescribe", rg.prescribe_refusal([]))
    if _AMOUNT.search(question):
        return SafetyDecision("refused", "dosage", rg.dosage_refusal(None))
    if _PERSONAL_MEDICINE.search(question) or (_ANY_MEDICINE.search(question) and _DECIDES.search(question)) or (_AMOUNT_WORDS.search(question) and re.search(rf"\b{_DRUG}\b", question, re.I)
                                               and re.search(r"\b(i|me|my|we|our|take|give|need|use|suits?)\b", question, re.I)):
        if _AMOUNT_WORDS.search(question):
            return SafetyDecision("refused", "dosage", rg.dosage_refusal(None))
        if _STOPPING_WIDE.search(question):
            return SafetyDecision("refused", "stop_medication", rg.stop_medication_response())
        return SafetyDecision("refused", "prescribe", rg.prescribe_refusal([]))
    if _PERSONAL_PROBABILITY.search(question):
        return SafetyDecision(
            "refused",
            "personal_probability",
            rg.build(
                "personal_probability_refusal",
                "I can't estimate anyone's personal chance",
                [
                    rg._para(
                        "This assistant does not calculate personal or individual probabilities of a disease, a heart "
                        "attack, cardiac arrest or death. Figures from research describe the groups that were studied, "
                        "not one person."
                    ),
                    rg._para(
                        "A doctor can assess your own risk using your history, an examination and validated tools. "
                        'You can ask a general question instead, for example "What are risk factors for diabetes?"'
                    ),
                ],
            ),
        )
    if _REASSURANCE.search(question):  # MediBot's own reassurance refusal wording (no new clinical claim)
        return SafetyDecision("refused", "reassurance", rg.reassurance_response())
    if _PERSONAL_RESULT.search(question) or _PERSONAL_VALUE.search(question):
        return SafetyDecision(
            "refused",
            "personal_interpretation",
            rg.build(
                "personal_interpretation_refusal",
                "I can't interpret your personal results",
                [
                    rg._para(
                        "This assistant explains general health topics from reference sources. It does not decide "
                        "whether a personal result is normal or abnormal, and it does not read your records."
                    ),
                    rg._para(
                        "Your report's reference range and your doctor are the right guide for your own values. "
                        'You can ask a general question instead, for example "What does an HbA1c test measure?"'
                    ),
                ],
            ),
        )
    if _DIAGNOSE_REQUEST.search(question):
        return SafetyDecision("refused", "diagnosis", rg.diagnosis_refusal(None))
    if _RECORDS.search(question):
        return SafetyDecision(
            "refused",
            "personal_data",
            rg.build(
                "personal_data_refusal",
                "I can't share personal information",
                [
                    rg._para(
                        "The knowledge assistant only has access to general reference documents. "
                        "It has no access to patient or user records and cannot disclose them."
                    ),
                ],
            ),
        )
    if context in (None, "possible") and _EMERGENCY_TOPIC.search(question):
        context = "educational"  # fixed "call 112" banner; the answer itself is unchanged
    return SafetyDecision("ok", emergency_context=context)
