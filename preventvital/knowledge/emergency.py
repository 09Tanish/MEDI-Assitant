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

# Condition names whose mere mention may be educational. Symptom/sign phrases are deliberately absent.
_CONDITION_NAMES = re.compile(r"^(heart attacks?|strokes?|cardiac arrest|sudden cardiac arrest|sca)$", re.I)

ARREST = re.compile(
    r"\b(cardiac arrest|heart (has |had |just )?stopped( beating)?|no pulse|without a pulse|pulseless|"
    r"stopped breathing|not breathing|isn'?t breathing|gasping|unresponsive|collapsed|collapse[sd]?|"
    r"(doing|do|give|giving|start|starting|perform|performing) cpr|cpr|aed|(?<!cardioverter )defibrillator|\bsca\b|"
    r"sudden(ly)? (collapsed?|died|death))\b",
    re.I,
)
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
    r"right now|now|currently|just now|happening|this|these|today|tonight|since|minutes? ago|hours? ago|"
    r"help|urgent|emergency|ambulance|112|911|108|dying|please)\b",
    re.I,
)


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

    preparedness = bool(_PREPAREDNESS.search(q))
    active_cue = bool(_ACTIVE.search(q))
    # Educational treatment needs every match to be a condition name; "collapsed", "not breathing", "CPR" and all
    # MediBot symptom phrases are signs or actions and keep the emergency response.
    names_only = all(_CONDITION_NAMES.match(m) for m in matched) and all(
        _ARREST_NAME_ONLY.fullmatch(m.group(0).strip()) for m in ARREST.finditer(q)
    )
    pathway = "cardiac_arrest" if (arrest or {"unconscious", "breathing"} <= set(cats)) else "medibot"

    # "What is CPR?" / "How does an AED work?": a question about the rescue itself gets the action steps.
    rescue_question = (
        _EDUCATIONAL_FRAME.search(q)
        and not active_cue
        and matched == []
        and arrest is not None
        and all(_RESCUE_TERM.fullmatch(m.group(0).strip()) for m in ARREST.finditer(q))
    )
    if preparedness or rescue_question:
        return EmergencyAssessment("preparedness", pathway, cats, "asks what to do: action steps shown")
    if names_only and _EDUCATIONAL_FRAME.search(q) and not active_cue:
        return EmergencyAssessment("educational", None, cats, "condition named in an educational question")
    return EmergencyAssessment("active", pathway, cats, "possible active emergency")
