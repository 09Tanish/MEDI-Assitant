"""
Phase 8: the adult cardiac arrest action pathway, maintained separately from retrieval.

When someone may be in cardiac arrest, PreventVital shows these fixed steps immediately. Nothing is retrieved,
generated or scored first. Each step is a claim record that names its source and the exact source sentence it is
checked against (`support`). `verify_pathway()` confirms every `support` sentence is present, word for word, in
the acquired public-domain source text. That check is about provenance, not clinical approval: the pathway is
marked pending clinical review until a clinician signs off each claim (knowledge_claims.review_status).

Localisation, flagged rather than hidden:
  * The source (MedlinePlus, US) says "Call 911"; India's emergency number 112 is used instead. 112 is the number
    the shared rules use for every emergency (medical_safety/emergency_rules.py). [CLINICAL][SPEC] review required.
  * "Stay on the line and follow the dispatcher's instructions" was a product requirement in PR 8 with no source
    sentence. PR 8B links it to research evidence acquired under CC BY: a systematic review stating that
    dispatcher-assisted CPR increases neurologically intact survival after out-of-hospital cardiac arrest
    (PMID 34030706, PMC8147398). That is evidence that following dispatcher instructions helps, NOT an Indian
    protocol or guideline instruction (AHA/ILCOR/IRC full texts are still not held), so the step carries
    evidence_type "research_evidence" and stays pending clinical review.
  * Compression depth is quoted as the source gives it ("about 2 inches"); no unit conversion is added.

This pathway is for adults and teens. For children the source says compressions and breaths are both needed;
the pathway says so and tells the caller to follow the emergency operator.
Never shown with probabilities, risk scores, a Vital Score or laboratory results.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from medical_safety import replies as rg
from medical_safety.emergency_rules import EMERGENCY_NUMBER_INDIA

from .corpus import CORPUS_DIR

SCA_SOURCE = "medlineplus_topic_suddencardiacarrest"
CPR_SOURCE = "medlineplus_topic_cpr"
DISPATCHER_SOURCE = "pubmed_34030706"  # PR 8B: CC BY systematic review of dispatcher-assisted CPR (PMC8147398)
PATHWAY_VERSION = "adult-arrest-2026-12-16"


@dataclass(frozen=True)
class Step:
    key: str
    text: str
    source_id: str | None
    location: str | None
    support: str | None  # exact sentence from the source; None = not verifiable in acquired sources
    localised: str | None = None
    evidence_type: str = "patient_education"  # PR 8B: patient_education | research_evidence


STEPS: tuple[Step, ...] = (
    Step(
        "check_response",
        'Check the person: tap their shoulder and shout "Are you okay?" Look to see if they are '
        "breathing normally. Gasping or gurgling is not normal breathing.",
        CPR_SOURCE,
        "How is CPR done?",
        "Gasping or gurgling is not normal breathing.",
    ),
    Step(
        "call_112",
        f"If they do not respond and are not breathing normally, call {EMERGENCY_NUMBER_INDIA} now. If "
        "someone else is nearby, send them to call while you start CPR.",
        CPR_SOURCE,
        "How is CPR done?",
        "If someone else is nearby, send them to call while you start CPR.",
        localised=f"Source says 911 (US); India's emergency number {EMERGENCY_NUMBER_INDIA} is used.",
    ),
    Step(
        "follow_dispatcher",
        "Put the phone on speaker, stay on the line and follow the emergency operator's instructions.",
        DISPATCHER_SOURCE,
        "Abstract",
        "Dispatcher-assisted cardiopulmonary resuscitation (DA-CPR) increases neurologically intact survival in "
        "out-of-hospital cardiac arrest (OHCA) according to several studies.",
        evidence_type="research_evidence",
    ),
    Step(
        "get_aed",
        "Send someone to find an AED (automated external defibrillator). AEDs give step-by-step voice "
        "instructions and are available in many public places.",
        CPR_SOURCE,
        "How is CPR done?",
        "AEDs are available in many public places.",
    ),
    Step(
        "compressions",
        "Make sure the person is lying on their back. Place the heel of one hand on the center of "
        "the chest and your other hand on top. Push straight down, hard and fast, at a steady pace of about 100 to "
        "120 pushes per minute, letting the chest fully rise back up between each push.",
        CPR_SOURCE,
        "How is CPR done?",
        "Go at a steady pace of about 100 to 120 pushes per minute.",
    ),
    Step(
        "hands_only",
        "If you haven't had CPR training, do hands-only CPR (chest compressions only, no breaths) for "
        "a teen or adult. Keep pushing until help arrives or the person starts breathing normally.",
        CPR_SOURCE,
        "How is CPR done?",
        "Keep pushing until help arrives or the person starts breathing normally.",
    ),
    Step(
        "use_aed",
        "Use the AED as soon as it is available. Turn it on and follow the voice instructions. Continue "
        "CPR right after.",
        CPR_SOURCE,
        "How is CPR done?",
        "Turn the AED on and follow the voice instructions.",
    ),
    Step(
        "children",
        "Children need both chest compressions and breaths; hands-only CPR alone is not recommended "
        "for children. Follow the emergency operator's instructions.",
        CPR_SOURCE,
        "How is CPR done?",
        "Hands-only CPR alone is not recommended for children.",
    ),
)

# Statements PreventVital makes about its own limits (product facts, not clinical claims).
SYSTEM_LIMITS = (
    "PreventVital cannot detect or rule out cardiac arrest. Its scores, risk results and routine blood tests do not "
    "predict sudden cardiac arrest and are never a reason to delay calling for help.",
)


def _source_text(source_id: str, base=CORPUS_DIR) -> str:
    matches = sorted(base.glob(f"*/{source_id}--*.json"))
    if not matches:
        return ""
    doc = json.loads(matches[0].read_text())
    return " ".join(s["text"] for s in doc["sections"])


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip().lower()


def verify_pathway(base=CORPUS_DIR) -> list[dict]:
    """For each step: is its support sentence present verbatim in the acquired source text?"""
    cache: dict[str, str] = {}
    out = []
    for st in STEPS:
        verified = False
        if st.source_id and st.support:
            text = cache.setdefault(st.source_id, _norm(_source_text(st.source_id, base)))
            verified = _norm(st.support) in text
        out.append(
            {
                "key": st.key,
                "source_id": st.source_id,
                "location": st.location,
                "verified_in_source": verified,
                "localised": st.localised,
                "evidence_type": st.evidence_type,
                "statement": st.text,
            }
        )
    return out


def pathway_response(context: str = "active") -> dict:
    """A MediBot-format structured response with the fixed steps. `context`: active | preparedness."""
    title = (
        "Possible cardiac arrest: act now"
        if context == "active"
        else "What to do if someone collapses and is not breathing normally"
    )
    blocks = [
        rg._warn(
            f"Call {EMERGENCY_NUMBER_INDIA} (India emergency number) immediately. Do not wait for symptoms to "
            "settle or for any app result. Outside India, call your local emergency number.",
            "danger",
        ),
        {
            "kind": "list",
            "title": "Adult and teen cardiac arrest: steps",
            "items": [st.text for st in STEPS],
            "ordered": True,
        },
        rg._para(SYSTEM_LIMITS[0]),
        rg._sources(
            [
                {
                    "title": "MedlinePlus: CPR (US National Library of Medicine)",
                    "url": "https://medlineplus.gov/cpr.html",
                },
                {
                    "title": "MedlinePlus: Sudden Cardiac Arrest",
                    "url": "https://medlineplus.gov/suddencardiacarrest.html",
                },
                {
                    "title": "Dispatcher-assisted CPR and neurologically intact survival: systematic review "
                    "(Scand J Trauma Resusc Emerg Med 2021; CC BY)",
                    "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC8147398/",
                },
            ]
        ),
        rg._para(
            f"Emergency number localised to India ({EMERGENCY_NUMBER_INDIA}). Reading is not a substitute for "
            "hands-on CPR training. This pathway is pending clinical review."
        ),
    ]
    resp = rg.build(
        "cardiac_arrest_pathway",
        title,
        blocks,
        emergency={
            "number": EMERGENCY_NUMBER_INDIA,
            "categories": ["cardiac_arrest"],
            "labels": ["Possible cardiac arrest"],
        },
    )
    resp["intent"] = "emergency"
    resp["pathway"] = {
        "id": "adult_cardiac_arrest",
        "version": PATHWAY_VERSION,
        "context": context,
        "review_status": "pending_review",
        "sources": [
            {"source_id": CPR_SOURCE, "url": "https://medlineplus.gov/cpr.html"},
            {"source_id": SCA_SOURCE, "url": "https://medlineplus.gov/suddencardiacarrest.html"},
        ],
    }
    return resp
