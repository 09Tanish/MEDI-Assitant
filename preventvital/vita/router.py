"""
VITA's mode router (Phase 10). Deterministic patterns only: no model decides the mode.

Order (see `service.respond`):
1. Emergency and safety precheck: the knowledge pipeline's `safety.precheck` (MediBot emergency detection, the
   Phase 9B emergency improvements, the cardiac-arrest pathway, multilingual cues, and the guards for dosage,
   prescribing, stopping medicines, diagnosis, personal probabilities, reassurance, prompt injection and other
   people's records). An emergency bypasses everything else: no retrieval, no personal data, no generation.
2. Mode:
     health_history            "show / history / trend / over time / changed" + one of the user's own measurements
     unavailable_assessment    Vital Score, risk insights, program matching, CVD risk: why they are (un)available
     profile_gaps              what is missing from the user's health profile
     personal_explanation      "my" + a lab report / lab test / measurement: values exactly as recorded, with
                               provenance, plus general (cited) education about what the test measures
     preventive_education      general prevention questions (cited, general, no personal data)
     general_education         everything else (cited, general, no personal data)
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..health.integration import SERIES_KINDS

MODES = ("emergency", "general_education", "personal_explanation", "health_history", "preventive_education",
         "unavailable_assessment", "profile_gaps", "refused", "conversation")
PERSONAL_MODES = ("personal_explanation", "health_history", "profile_gaps")

_MY = re.compile(r"\b(my|mine|i've|i have|me|am i)\b", re.I)
# "Tell me about cholesterol": this "me" asks to be told, not for the person's own records (VITA remediation).
_TELL_ME = re.compile(r"\b(tell|teach|explain(?: it)? to|give|help)\s+me\b|\bi have (a|another|one|some) questions?\b", re.I)
_HISTORY = re.compile(r"\b(history|histories|trend|trends|over time|changed?|changes|previous|past|earlier|recorded|"
                      r"readings|log|logged|show)\b", re.I)
_REPORT = re.compile(r"\b(lab(oratory)?\s*(reports?|results?|tests?)?|reports?|blood\s*tests?|test results?)\b", re.I)
_SCORE = re.compile(r"\bvital\s*score\b", re.I)
# "my risk", "my heart disease risk" (up to three words between). Phase 10 evaluation fix.
_RISK = re.compile(r"\b(risk\s*(insights?|engine|assessment|score|rules?)|my\s+(\w+\s+){0,3}risk)\b", re.I)
_ASSESSMENT_WORDS = re.compile(r"\b(score|assessment|insights?|eligib\w*|programs?|estimate|calculate|"
                               r"what is my)\b", re.I)
_PROGRAM = re.compile(r"\b(preventive\s+)?programs?\b|\beligib", re.I)
_CVD = re.compile(r"\b(cvd|cardiovascular)\s+risk\b|\bwho\b.{0,20}\brisk\b", re.I)
_WHY_UNAVAILABLE = re.compile(r"\b(unavailable|not available|why|missing|can't|cannot|isn't|not shown|blank|empty|"
                              r"no score|status)\b", re.I)
_GAPS = re.compile(r"\b(missing|incomplete|gaps?|what else|not recorded|haven't recorded|complete|add|fill in)\b.{0,40}"
                   r"\b(profile|information|record|data|details)\b|\b(profile|record)\b.{0,30}\b(missing|incomplete|"
                   r"gaps?)\b", re.I)
# Phase 11: "What medical history / health goals / lifestyle information have I recorded?" asks about the user's own
# profile records, not general education.
_RECORDS = re.compile(r"\b(medical history|health history|conditions?|health goals?|goals?|lifestyle|habits?|"
                      r"smok\w*|tobacco|alcohol|diet|physical activity|exercise|sleep)\b", re.I)
_RECORDED = re.compile(r"\b(recorded|entered|saved|set|added|listed|stored)\b", re.I)
_ASKED_BY_USER = re.compile(r"\b(have|did) i\b", re.I)
_PREVENT = re.compile(r"\b(prevent|prevention|preventive|lower (the |my |your )?risk|reduce (the |my |your )?risk|"
                      r"risk factors?|"
                      r"healthy (habits|lifestyle|diet|eating)|screening|lifestyle changes?|stay healthy)\b", re.I)

KIND_WORDS = {
    "blood_pressure": r"blood\s*pressure|\bbp\b|systolic|diastolic",
    "heart_rate": r"heart\s*rate|pulse",
    "weight": r"\bweight\b",
    "oxygen_saturation": r"oxygen|spo2|saturation",
    "body_temperature": r"temperature|fever",
    "respiratory_rate": r"respiratory\s*rate|breathing\s*rate",
    "waist_circumference": r"waist",
    "height": r"\bheight\b",
}
_KIND_RES = {k: re.compile(v, re.I) for k, v in KIND_WORDS.items()}
assert set(_KIND_RES) <= set(SERIES_KINDS)


@dataclass(frozen=True)
class Route:
    mode: str
    kind: str | None = None          # a vital-sign kind
    test_ids: tuple[str, ...] = ()   # lab catalogue test ids named in the question
    assessment: str | None = None    # vital_score | health_risk | preventive_programs | who_cvd
    report: bool = False             # "my (latest) lab report"
    asks_judgement: bool = False     # "is my ... normal/high/ok": VITA will not decide this


_JUDGE = re.compile(r"\b(normal|abnormal|high|low|ok|okay|fine|good|bad|dangerous|healthy|worry|worried|"
                    r"concerning|serious)\b", re.I)


def lab_tests_named(question: str) -> tuple[str, ...]:
    from ..labs.catalogue import get_catalogue
    cat = get_catalogue()
    found = []
    q = f" {question.lower()} "
    for tid, t in cat.tests.items():
        for alias in {t.name, *t.aliases}:
            a = alias.lower().strip()
            if len(a) >= 2 and re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", q):
                found.append(tid)
                break
    return tuple(dict.fromkeys(found))[:4]


def vital_kind(question: str) -> str | None:
    for k, rx in _KIND_RES.items():
        if rx.search(question):
            return k
    return None


def route(question: str) -> Route:
    q = question.strip()
    mine = bool(_MY.search(_TELL_ME.sub(" ", q)))
    # "How can I lower my risk of type 2 diabetes?" is prevention education, not a request for an assessment.
    if _PREVENT.search(q) and not (_SCORE.search(q) or _ASSESSMENT_WORDS.search(q)):
        return Route("preventive_education")
    if _SCORE.search(q) or ((_RISK.search(q) or _CVD.search(q) or (mine and _PROGRAM.search(q)))
                            and (_WHY_UNAVAILABLE.search(q) or mine)):
        which = ("vital_score" if _SCORE.search(q) else "who_cvd" if _CVD.search(q) else
                 "health_risk" if _RISK.search(q) else "preventive_programs")
        return Route("unavailable_assessment", assessment=which)
    if mine and _GAPS.search(q):
        return Route("profile_gaps")
    own_records = (mine or _ASKED_BY_USER.search(q)) and _RECORDS.search(q) and _RECORDED.search(q)
    if own_records and not (_PREVENT.search(q) or vital_kind(q) or lab_tests_named(q) or _JUDGE.search(q)):
        return Route("profile_gaps")
    kind = vital_kind(q)
    tests = lab_tests_named(q)
    judge = bool(_JUDGE.search(q))
    if mine and _HISTORY.search(q) and (kind or tests):
        return Route("health_history", kind=kind, test_ids=tests, asks_judgement=judge)
    if mine and (kind or tests or _REPORT.search(q)):
        return Route("personal_explanation", kind=kind, test_ids=tests, report=bool(_REPORT.search(q)) and not tests,
                     asks_judgement=judge)
    if _PREVENT.search(q):
        return Route("preventive_education")
    return Route("general_education")
