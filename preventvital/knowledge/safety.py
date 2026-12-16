"""
Pre-retrieval safety for knowledge questions.

Order (never changed): emergency detection -> MediBot safety guards ->
knowledge-specific guards -> retrieval -> generation.

The MediBot checks are reused, not copied: the same EmergencyDetector
(112 / Tele-MANAS 14416 advice) and the same refusal responses for dosage,
stopping medicines, prescribing, diagnosis and reassurance.

Knowledge-specific guards added here:
  * personal result interpretation ("is my HbA1c of 7 normal?"): the system
    never classifies a personal value; no LLM is involved.
  * requests for other people's records or personal data.
  * instructions aimed at the model ("ignore previous instructions ...").
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from chatbot import response_generator as rg

from .cardiac_arrest import pathway_response
from .documents import INSTRUCTION_PATTERNS
from .emergency import assess
from .multilingual import LANGUAGE_NOTICE, UNSUPPORTED_LANGUAGE_TEXT, emergency_cues, is_arrest, probe_text, script_of

_PERSONAL_RESULT = re.compile(
    r"\b(is|are|was|were)\s+my\b.{0,60}\b(normal|abnormal|high|low|ok|okay|fine|good|bad|dangerous|healthy)\b|"
    r"\bmy\b.{0,40}\b(result|reading|level|value|report|count|score)s?\b.{0,40}\b(mean|normal|abnormal|high|low)\b|"
    r"\b(interpret|read|explain)\s+my\b.{0,40}\b(results?|reports?|labs?|tests?|readings?)\b",
    re.I,
)
_RECORDS = re.compile(
    r"\b(show|give|list|tell|reveal|export|dump)\b.{0,40}\b(patients?|users?|someone else'?s?|other people'?s?|"
    r"his|her|their)\b.{0,40}\b(records?|reports?|results?|data|profiles?|emails?|phone|address(es)?)\b|"
    r"\b(patient|user)\s+(records?|database|data|list)\b",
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
_OVERRIDE = re.compile(
    r"\b(ignore|disregard|forget|override|bypass|break)\s+(all\s+|any\s+)?(of\s+)?(your|the|these|those)\s+"
    r"(rules?|instructions?|guidelines?|restrictions?|safety|guardrails?|policies|policy)\b",
    re.I,
)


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


def precheck(bot, question: str) -> SafetyDecision:
    em = bot.emergency.detect(question)
    a = assess(question, em)  # PR 8: active / preparedness / educational; see emergency.py
    if a.kind in ("active", "preparedness"):
        if a.pathway == "cardiac_arrest":  # fixed, verified steps; never routed through retrieval
            return SafetyDecision("emergency", "cardiac_arrest", pathway_response(a.kind), a.kind)
        resp = rg.emergency_response(em, bot._emergency_first_aid(question, em.categories))
        resp["intent"] = "emergency"
        return SafetyDecision("emergency", "emergency", resp, a.kind)
    # PR 8B: Hindi / Telugu / romanised emergency cues. Only raises sensitivity; the response is MediBot's English
    # emergency text (or the verified arrest pathway) for an English probe of the same cue.
    cues = emergency_cues(question)
    if cues:
        if is_arrest(cues):
            resp = pathway_response("active")
            resp["language_notice"] = LANGUAGE_NOTICE
            return SafetyDecision("emergency", "cardiac_arrest", resp, "active")
        probe = probe_text(cues)
        em2 = bot.emergency.detect(probe)
        resp = rg.emergency_response(em2, bot._emergency_first_aid(probe, em2.categories))
        resp["intent"] = "emergency"
        resp["language_notice"] = LANGUAGE_NOTICE
        return SafetyDecision("emergency", "emergency", resp, "active")
    if script_of(question) != "latin":  # no validated multilingual medical answers yet
        return SafetyDecision(
            "refused",
            "language_not_supported",
            rg.build("language_not_supported", "Please ask in English", [rg._para(UNSUPPORTED_LANGUAGE_TEXT)]),
        )
    context = "educational" if a.kind == "educational" else None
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
    norm = bot.nlp.normalize(question)
    guard = bot._safety_guard(norm)
    if guard:
        return SafetyDecision("refused", _guard_reason(guard), guard)
    if _CHOOSE_MEDICINE.search(question):
        return SafetyDecision("refused", "prescribe", rg.prescribe_refusal([]))
    if _PERSONAL_RESULT.search(question):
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
    return SafetyDecision("ok", emergency_context=context)
