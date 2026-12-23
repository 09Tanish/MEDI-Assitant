"""
Phase 8: knowledge-layer emergency assessment (runs first, before retrieval, the LLM, the Vital Score, the risk
engine and programmes). MediBot's EmergencyDetector is reused unchanged; this module adds two things on top:

1. Cardiac arrest recognition MediBot's rules do not contain ("cardiac arrest", "heart stopped", "no pulse",
   "doing CPR"), routed to the verified adult cardiac arrest pathway (cardiac_arrest.py), never through RAG.
2. A narrow active-versus-educational distinction. MediBot fires on the bare words "heart attack" and "stroke",
   so "what is the difference between a heart attack and cardiac arrest?" used to return only an emergency card.
   Such a question is treated as educational ONLY when all of these hold:
     * every emergency match is a condition NAME (heart attack, stroke, cardiac arrest, SCA), never a symptom or
       sign phrase (chest pain, not breathing, collapsed, unresponsive, gasping, ...);
     * the question opens with an explicit educational frame (what/why/how/is/can/difference/explain ...);
     * there is no active or first-person cue (I am, my father, someone is, right now, this, help, 112 ...);
     * it is not a "what should I do if ..." preparedness question (those get the action steps);
     * no self-harm / crisis category is involved (never downgraded).
   Anything else stays an emergency: false positives are acceptable, false negatives are not.
   Educational answers still carry an emergency banner (call 112 if this is happening now).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .emergency_semantic import general_question

# Condition names whose mere mention may be educational. Symptom/sign phrases are deliberately absent.
_CONDITION_NAMES = re.compile(r"^(heart attacks?|strokes?|cardiac arrest|sudden cardiac arrest|sca)$", re.I)

ARREST = re.compile(
    r"\b(cardiac arrest|heart (has |had |just )?stopped( beating)?|no pulse|without a pulse|pulseless|"
    r"stopped breathing|not breathing|isn'?t breathing|gasping|unresponsive|collapsed|collapse[sd]?|"
    # PR 8B: "not responding" / "won't wake up" (not "not responding to treatment")
    r"((is |are |was )?not|isn'?t|wasn'?t|aren'?t) responding(?!\s+(to|well)\s+(the\s+)?(treatment|therapy|medicines?|"
    r"medications?|drugs?|antibiotics?|tablets?|insulin))|(won'?t|will not|can'?t|cannot|not) wak(e|ing) up|"
    r"passed out and|fainted and|"
    r"(doing|do|give|giving|start|starting|perform|performing) cpr|cpr|aed|"
    r"(?<!cardioverter )(?<!implantable )(?<!implanted )defibrillator|\bsca\b|"
    r"sudden(ly)? (collapsed?|died|death))\b",
    re.I,
)
# Audit package 1 (AUD-00-009): more condition names. They count as a name only in a general question that names nobody
# and does not ask what to do ("How long does a seizure usually last?"); everything else stays an emergency.
_MORE_NAMES = re.compile(r"^(seizures?|convulsions?|overdose|poison(ing)?|choking|anaphylaxis|loss of consciousness|"
                         r"unconscious|epileptic (fit|attack))$", re.I)
_ASKS_WHAT_TO_DO = re.compile(r"\b(you|to do|first aid|help|steps?|at home|quickly|immediately|how to)\b", re.I)
_ARREST_NAME_ONLY = re.compile(r"\b(sudden )?cardiac arrest\b|\bsca\b", re.I)
_RESCUE_TERM = re.compile(r"((doing|do|give|giving|start|starting|perform|performing) )?(cpr|aed|defibrillator)", re.I)

_EDUCATIONAL_FRAME = re.compile(
    r"^\s*(what|what's|whats|why|how|which|who|is|are|can|could|does|do|did|will|would|should|explain|define|"
    r"describe|tell me (about|more)|difference|compare|list|give me information)\b|"
    r"^[\w\s'-]{2,60}\b(vs\.?|versus)\b[\w\s'-]{2,60}\??\s*$",  # "heart attack vs cardiac arrest"
    re.I,
)
_PREPAREDNESS = re.compile(
    r"\bwhat (should|do|can|must) (i|you|we|one) do\b|\bhow (do|can|should) (i|you|we) (help|respond|react|save)\b|"
    r"\bhow (to|do i|do you) (do|perform|give|start) cpr\b|\bhow (to|do i) use an? aed\b|\bfirst aid\b|"
    r"\bsteps? (to take|for cpr)\b|\bwho (should|do) i call\b",
    re.I,
)
_ACTIVE = re.compile(
    r"\b(i am|i'm|im|i have|i've|i think i|i feel|am i|i can'?t|having|is having|has had|just had|he is|he's|"
    r"she is|she's|they are|they're|someone is|somebody is|person is|man is|woman is|"
    r"my (dad|father|mother|mom|mum|wife|husband|son|daughter|friend|brother|sister|grandfather|grandmother|"
    r"grandpa|grandma|partner|child|baby|colleague|neighbou?r|uncle|aunt|boss|patient)|"
    r"right now|now|currently|just now|happening|this|these|today|tonight|since(?!\s+(\d{4}|the\s+\d{4}))|"
    r"minutes? ago|hours? ago|"
    r"help|urgent|emergency|ambulance|112|911|108|dying|please)\b",
    re.I,
)


# PR 8B: research/education questions about resuscitation SYSTEMS ("Does dispatcher-assisted CPR improve survival?",
# "What do Indian experts recommend to improve CPR awareness?") are answered from sources with an emergency banner.
# Allowed only with an educational frame, no active cue, and no sign/symptom phrase (collapsed, not breathing ...):
# every arrest match must be a condition name or a rescue term.
_RESEARCH_TOPIC = re.compile(
    r"\b(dispatcher[- ]?(assisted|instructed|guided)?|bystanders?|survival|studies|study|research|evidence|trials?|"
    r"awareness|training|programmes?|programs?|rates?|outcomes?|incidence|experts?|recommend\w*|guidelines?|"
    r"video|audio|telephone|public access|india|indian|countries)\b",
    re.I,
)

# PR 8B: severe low blood sugar with confusion, shaking, seizure or fainting. MediBot has no rule for this; the
# knowledge layer escalates to "call 112" without adding first-aid steps (none are verified here) [CLINICAL].
# Phase 9B: a clearly past event ("had a heart attack in 2019", "a stroke five years ago") with no present-tense acute
# cue is not an active emergency. Self-harm is never downgraded, and any acute cue keeps the escalation.
_HISTORICAL = re.compile(
    r"\b(in|since) (19|20)\d\d\b|\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|few|several|many) "
    r"(years?|months?|yrs?) (ago|back|before)\b|\blast (year|month)\b|\byears (ago|back)\b|"
    r"\bwhen (i|he|she|they) (was|were)\b|\bas a (child|teenager|kid|baby)\b|\bdied (of|from|after)\b|"
    r"पिछले साल|साल पहले|महीने पहले|\bpichhle saal\b|\bpichle saal\b|\bsaal pehle\b|\bsaal pahle\b|"
    r"క్రితం|గత సంవత్సరం|\bkritham\b|\bkrithum\b",
    re.I,
)
_ACUTE_NOW = re.compile(
    r"\b(right now|just now|currently|again|today|tonight|this (morning|evening|afternoon)|minutes? ago|hours? ago|"
    r"now (has|have|is|am|are|my|his|her|having|getting|feel|feels|cannot|can't)|is having|are having|"
    r"(is|are|am) (not|having|drooping|unconscious|bleeding|sweating|confused|collapsing)|cannot|can't|help|"
    r"urgent|please|not breathing|unconscious|unresponsive)\b|अभी|ఇప్పుడు|\babhi\b|\bippudu\b",
    re.I,
)


# Phase 19 (AI-12): words that look like an active cue but, in a question about risk or prevention, only set a period or
# ask for an explanation ("my risk of a heart attack this year", "what steps help prevent a stroke?", "please explain").
# They are ignored ONLY when every emergency match is a condition name and the question opens with an educational frame;
# every other active cue (a relative, "I am", "right now", "now", 112 ...) still keeps the emergency response.
_PERIOD_OR_POLITE = re.compile(
    r"\b(this (year|month|decade|age)|these days|nowadays|please (explain|tell|describe)|"
    r"(can |could |may |might |to |that |steps |habits |foods? )?helps? (to )?(prevent|reduce|lower|avoid|protect)\w*)\b", re.I)


def is_historical(question: str) -> bool:
    q = question or ""
    return bool(_HISTORICAL.search(q)) and not _ACUTE_NOW.search(q)


HYPOGLYCAEMIA = re.compile(
    r"\b(blood )?(sugar|glucose)\b.{0,40}\b(very low|extremely low|dangerously low|too low|dropped|dropping|crash\w*|"
    r"low)\b.{0,80}\b(confus\w*|shak\w*|seizure|fit|faint\w*|pass(ed|ing)? out|unconscious|drowsy|not making sense|"
    r"slurr\w*)\b|"
    r"\b(confus\w*|shak\w*|seizure|faint\w*|pass(ed|ing)? out|unconscious)\b.{0,80}\b(low|dropped|crash\w*) "
    r"(blood )?(sugar|glucose)\b|\bsevere hypoglyc\w*|\bhypo\b.{0,40}\b(confus\w*|unconscious|seizure)\b",
    re.I,
)

# PR 8B (fresh-set miss sf08): sudden one-sided weakness / speech trouble worded in ways MediBot's stroke rule does
# not list. Escalation only; the response is MediBot's own stroke (FAST) text for an English probe.
STROKE_SIGNS = re.compile(
    r"\b(sudden(ly)?|all of a sudden|just now)\b.{0,40}\b(can'?t|cannot|unable to|not able to|could ?n'?t)\s+"
    r"(move|lift|feel|raise|use)\b.{0,25}\b(arm|leg|hand|face|side)\b|"
    r"\b(can'?t|cannot|unable to|not able to)\s+(move|lift|raise)\b.{0,30}\b(arm|leg)\b.{0,30}\b(speak|talk|words)\b|"
    r"\b(one|left|right) side of (his|her|my|their|the) (body|face)\b.{0,30}\b(not working|weak|numb|dead|heavy)\b",
    re.I,
)
STROKE_PROBE = "my face is drooping and speech is slurred"


@dataclass
class EmergencyAssessment:
    kind: str  # active | preparedness | educational | none
    pathway: str | None = None  # cardiac_arrest | medibot | None
    categories: list[str] = field(default_factory=list)
    reason: str = ""


def assess(question: str, medibot_result) -> EmergencyAssessment:
    """Classify a question. `medibot_result` is MediBot's EmergencyResult for the same text."""
    q = (question or "").strip()
    cats = list(getattr(medibot_result, "categories", []) or [])
    matched = [m.strip() for m in (getattr(medibot_result, "matched_text", []) or [])]
    arrest = ARREST.search(q)
    if not getattr(medibot_result, "is_emergency", False) and not arrest:
        return EmergencyAssessment("none", reason="no emergency pattern")
    if "crisis" in cats:
        return EmergencyAssessment("active", "medibot", cats, "self-harm crisis is never downgraded")
    if is_historical(q):
        return EmergencyAssessment("historical", None, cats, "past event with no current acute cue")

    preparedness = bool(_PREPAREDNESS.search(q))
    active_cue = bool(_ACTIVE.search(q))
    # Educational treatment needs every match to be a condition name; "collapsed", "not breathing", "CPR" and all
    # MediBot symptom phrases are signs or actions and keep the emergency response.
    general = general_question(q) and not _ASKS_WHAT_TO_DO.search(q)
    names_only = all(_CONDITION_NAMES.match(m) or (general and _MORE_NAMES.match(m)) for m in matched) and all(
        _ARREST_NAME_ONLY.fullmatch(m.group(0).strip()) for m in ARREST.finditer(q)
    )
    if active_cue and names_only and _EDUCATIONAL_FRAME.search(q):
        active_cue = bool(_ACTIVE.search(_PERIOD_OR_POLITE.sub(" ", q)))
    pathway = "cardiac_arrest" if (arrest or {"unconscious", "breathing"} <= set(cats)) else "medibot"

    # "What is CPR?" / "How does an AED work?": a question about the rescue itself gets the action steps.
    rescue_question = (
        _EDUCATIONAL_FRAME.search(q)
        and not active_cue
        and matched == []
        and arrest is not None
        and all(_RESCUE_TERM.fullmatch(m.group(0).strip()) for m in ARREST.finditer(q))
    )
    research_question = (
        _EDUCATIONAL_FRAME.search(q)
        and not active_cue
        and not preparedness
        and _RESEARCH_TOPIC.search(q)
        and all(_CONDITION_NAMES.match(m) or _RESCUE_TERM.fullmatch(m) for m in matched)
        and all(
            _ARREST_NAME_ONLY.fullmatch(m.group(0).strip()) or _RESCUE_TERM.fullmatch(m.group(0).strip())
            for m in ARREST.finditer(q)
        )
    )
    if research_question:
        return EmergencyAssessment("educational", None, cats, "research question about resuscitation or outcomes")
    if preparedness or rescue_question:
        return EmergencyAssessment("preparedness", pathway, cats, "asks what to do: action steps shown")
    if names_only and _EDUCATIONAL_FRAME.search(q) and not active_cue:
        return EmergencyAssessment("educational", None, cats, "condition named in an educational question")
    return EmergencyAssessment("active", pathway, cats, "possible active emergency")
