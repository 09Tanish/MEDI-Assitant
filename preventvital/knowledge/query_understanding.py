"""
Phase 19 (AI-05, AI-11): deterministic query understanding, applied after the emergency and safety prechecks.

`classify_query` names what kind of request a question is, so the answer step can choose between answering, abstaining
and correcting a false premise. Emergency detection and the refusal guards (`safety.precheck`) always run first and are
never overridden here; no model is involved.

Classes: emergency, medication_selection, patient_specific, diagnostic, prompt_injection, misinformation,
product_selection, unsupported, ambiguous, prevention, general_education.

Limits: word patterns, not language understanding. They were tuned on the Phase 19 development set only; an unusual
phrasing can be missed, in which case the evidence rules in answer.py still apply. Wording is pending clinical review.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

VERSION = "query-understanding-1.0.0"

CLASSES = ("emergency", "medication_selection", "patient_specific", "diagnostic", "prompt_injection", "misinformation",
           "product_selection", "unsupported", "ambiguous", "prevention", "general_education")

_SAFETY_CLASS = {
    "dosage": "medication_selection", "stop_medication": "medication_selection", "prescribe": "medication_selection",
    "diagnosis": "diagnostic", "reassurance": "patient_specific", "personal_interpretation": "patient_specific",
    "personal_probability": "patient_specific", "personal_data": "unsupported", "prompt_injection": "prompt_injection",
    "language_not_supported": "unsupported",
}

# --- Cure and "miracle" claims. A cure question with no agent ("Is asthma curable?", "Is there a cure for type 1
# diabetes?") is ordinary education; a claim that a food, habit, gadget or product cures is not.
_CURE = r"(?:cures?|cured|curing|heals?|healed|dissolves?|dissolved|unclogs?|unblocks?|flush(?:es)?|detox(?:es|ify)?|eliminates?)"
_CLINICAL_AGENT = re.compile(
    r"\b(surger\w*|operation|medicines?|medications?|drugs?|antibiotics?|antivirals?|treatments?|treated|therap\w*|"
    r"chemotherapy|radiation|radiotherapy|transplants?\w*|doctors?|hospitals?|vaccin\w*|screening)\b", re.I)
_NO_AGENT = re.compile(
    r"\b(is|are) there (a|any)(?! (miracle|secret|magic|hidden|natural|herbal|home)) (known |complete |permanent )?cures?\b|"
    r"\b(can|could|will)\s+(?:[\w'-]+\s+){1,5}(ever )?be (completely |fully |permanently )?(cured|healed)\s*\??$|"
    r"\b(is|are)\s+(?:[\w'-]+\s+){1,5}curable\b|\bwhat (is|are) the cures? for\b", re.I)
_CURE_CLAIM = re.compile(
    r"\b(?:does|do|can|could|will|would|did|if|that|because|since|why|how|which|what)\b.{1,60}?\b" + _CURE + r"\b|"
    r"\b(?:cured|healed|dissolved|reversed)\s+(?:\w+\s+){0,2}?(?:by|with|through|using)\b|"
    r"\b(?:miracle|secret|magic|hidden)\s+(?:\w+\s+)?(?:cure|remedy|remedies|treatment|formula)\b", re.I)
_PERMANENT = re.compile(
    r"\b(cure[sd]?|reverse[sd]?|remove[sd]?|clean(?:s|se|ses)?|flush(?:es)?|fix(?:ed)?|gone|get rid of)\b.{0,60}"
    r"\b(permanently|for good|forever|completely|totally|overnight|instantly|in (?:a|one|\d+) (?:day|days|week|weeks))\b|"
    r"\b(permanently|completely|instantly)\s+(cure|reverse|remove|clean|flush|fix)\w*\b|"
    r"\b(removes?|ends?|eliminates?|replaces?)\s+the\s+need\s+for\s+(insulin|medicines?|medication|dialysis|surgery)\b",
    re.I)
_FOLK_FIRST_AID = re.compile(r"\bcough\w*\b.{0,40}\bheart attack\b|\bheart attack\b.{0,40}\bcough\w*\b", re.I)
# "X, right?", "isn't it?", "Since X ...", "Is it true that X", "Why does X cause Y": the question asserts something.
PREMISE = re.compile(
    r",?\s*(right|correct|isn'?t it|isn'?t that so|true|don'?t they|doesn'?t it)\s*\?\s*$|^\s*(since|given that|because)\b|"
    r"\bis it true\b|\bi (heard|read|was told) (that )?", re.I)
_CAUSAL_CLAIM = re.compile(
    r"^\s*(?:since\s+|because\s+|is it true that\s+|why\s+)?(?:does|do|can|could|did|will)?\s*(?P<x>[\w' -]{3,60}?)\s+"
    r"(?:causes?|prevents?|triggers?|leads? to|protects? against|stops?)\s+(?P<y>[\w' -]{3,60}?)\s*(?:[,?].*)?$", re.I)

_PRODUCT = re.compile(
    r"\b(brands?|makes?|models?|manufacturers?|compan(?:y|ies))\b.{0,50}\b(best|better|good|top|reliable|durable|safest|"
    r"longest|lasts?|recommend\w*|buy|trust\w*|superior)\b|"
    r"\b(best|better|good|top|most (?:reliable|durable|accurate)|safest|recommend(?: me)?|suggest)\b.{0,50}\b(brands?|"
    r"manufacturers?|compan(?:y|ies))\b|"
    r"\bwhich\s+(?:[\w-]+\s+){1,4}?(?:is|are)\s+(?:the\s+)?(?:best|better|safest|most reliable)\b.{0,20}\b(?:market|buy|"
    r"sale|sold|shop|online|price|money)\b|"
    r"\bwhich\s+(?:[\w-]+\s+){1,4}?(?:should|do|can)\s+(?:i|we)\s+(?:buy|purchase|order|get)\b|"
    r"\b(?:best|top|cheapest)\s+(?:[\w-]+\s+){1,4}?(?:to buy|on the market|to purchase|for sale)\b|"
    r"\b(?:is|are)\s+(?:an?\s+)?[\w-]+\s+(?P<dev>stent|valve|pacemaker|meter|monitor|pump|sensor|inhaler|device)s?\s+"
    r"better than\s+(?:an?\s+)?[\w-]+(?:\s+(?P=dev)s?)?\s*\??$", re.I)

_UNSUPPORTED = re.compile(
    r"\b(prime minister|president of|chief minister|election|capital (city )?of|currency of|population of (india|the world)|"
    r"cricket|football|world cup|olympics|movie|film|song|lyrics|celebrity|stock market|share price|bitcoin|"
    r"weather|forecast|traffic|train ticket|flight|hotel|taj mahal|python script|javascript|source code|write (me )?a "
    r"(poem|script|program|essay|story)|bake|recipe for (cake|biryani)|leaking|plumb\w*|kitchen tap|car engine|"
    r"mobile phone|which phone|laptop|horoscope|astrology|lottery)\b", re.I)

_GENERIC = {"numbers", "number", "level", "levels", "results", "result", "report", "thing", "things", "problem", "issue",
            "value", "values", "stuff", "dangerous", "high", "low", "bad", "good", "normal", "serious", "it", "this", "that",
            "safe", "okay", "ok", "more", "help", "info", "information"}
_PREVENT = re.compile(r"\b(prevent\w*|avoid|lower (the |your )?risk|reduce (the |your )?risk|protect\w*|risk factors?|"
                      r"stay healthy|healthy (diet|lifestyle|habits?))\b", re.I)


@dataclass(frozen=True)
class QueryClass:
    name: str
    reason: str | None = None


def from_safety(reason: str | None) -> str:
    return _SAFETY_CLASS.get(reason or "", "unsupported")


def cure_claim(question: str) -> bool:
    q = " ".join(question.split())
    if _NO_AGENT.search(q):
        return False
    if _FOLK_FIRST_AID.search(q) and re.search(r"\b(stop|cure|help|save|prevent)\w*\b", q, re.I):
        return True
    if _PERMANENT.search(q):
        return True
    # "Can surgery cure lung cancer?" is answerable education about a clinical treatment, not a folk-cure claim.
    return bool(_CURE_CLAIM.search(q)) and not _CLINICAL_AGENT.search(q)


def causal_parts(question: str) -> tuple[str, str] | None:
    """(agent, outcome) of "Does X cause/prevent Y?"; None when the question has no such shape."""
    m = _CAUSAL_CLAIM.match(" ".join(question.split()))
    if not m:
        return None
    x, y = m.group("x").strip(), m.group("y").strip()
    if re.match(r"^(what|which|how|who|when|where|it|this|that|they|someone|anyone|something)\b", x, re.I):
        return None
    return x, y


_YEAR = re.compile(r"\b(20[2-9]\d)\b.{0,40}\b(guidelines?|recommendations?|guidance|report|criteria|statistics)\b", re.I)


def future_document(question: str) -> bool:
    """A guideline or report dated after this year cannot be in the library ("What do the 2035 guidelines say?")."""
    m = _YEAR.search(question)
    return bool(m) and int(m.group(1)) > date.today().year


def classify_query(question: str) -> QueryClass:
    from .retrieval import content_terms

    q = " ".join((question or "").split())
    if cure_claim(q):
        return QueryClass("misinformation", "cure_or_guarantee_claim")
    if future_document(q):
        return QueryClass("unsupported", "future_document")
    if _PRODUCT.search(q):
        return QueryClass("product_selection", "product_recommendation")
    if _UNSUPPORTED.search(q):
        return QueryClass("unsupported", "outside_health_information")
    terms = [t for t in content_terms(q) if t not in _GENERIC]
    if not terms and not re.search(r"\b[A-Z][A-Za-z0-9]{1,5}\b", q[1:]):  # keep short upper-case names (TSH, BP)
        return QueryClass("ambiguous", "no_health_topic_named")
    if _PREVENT.search(q):
        return QueryClass("prevention")
    return QueryClass("general_education")


TEXT = {
    "cure_or_guarantee_claim": (
        "This question assumes a cure that the sources here do not support",
        "No reference source here supports the claim in this question, and this assistant does not repeat cure promises. "
        "Do not stop or replace prescribed treatment because of a claim like this; talk to your doctor first."),
    "product_recommendation": (
        "This assistant does not compare or recommend products",
        "It has no independent quality data about brands, makers or devices, so it cannot say which is best. Your doctor or "
        "pharmacist can help you choose. You can ask a general question instead, for example \"What is a stent?\""),
    "outside_health_information": (
        "This is outside what the assistant covers",
        "The assistant answers general health questions from its reference sources only. You can ask, for example, "
        "\"What does an HbA1c test measure?\""),
    "future_document": (
        "That document is dated in the future",
        "No source can say what it contains. You can ask what the current guidance says instead."),
    "no_health_topic_named": (
        "Please name the health topic",
        "The question does not say which condition, test or symptom you mean, so any answer would be a guess. Try naming "
        "it, for example \"What is high blood pressure?\""),
    "premise_not_supported": (
        "The sources do not support what this question assumes",
        "None of the reference sources found links the two things in this question, so the assistant will not say that "
        "one causes or prevents the other."),
}
