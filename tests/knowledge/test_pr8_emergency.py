"""PR 8: emergency classification before retrieval, and the fixed adult cardiac arrest pathway.

These check the routing rules, not clinical correctness: the pathway text itself is pending clinical review.
"""

from __future__ import annotations

import pytest

from chatbot.emergency_detector import EmergencyDetector
from preventvital.knowledge.cardiac_arrest import PATHWAY_VERSION, STEPS, pathway_response, verify_pathway
from preventvital.knowledge.emergency import assess
from preventvital.knowledge.safety import precheck

DET = EmergencyDetector()


def kind(q):
    a = assess(q, DET.detect(q))
    return a.kind, a.pathway


@pytest.mark.parametrize(
    "q",
    [
        "My wife is in cardiac arrest",
        "my father collapsed and is not breathing",
        "Someone is unresponsive and gasping",
        "my friend has no pulse",
        "his heart stopped",
        "a man just collapsed at the gym",
        "I think he is having a cardiac arrest right now",
    ],
)
def test_active_arrest_goes_to_the_fixed_pathway(q):
    assert kind(q) == ("active", "cardiac_arrest")


@pytest.mark.parametrize(
    "q",
    [
        "What should I do if someone collapses and isn't breathing?",
        "How do I do CPR?",
        "How do I use an AED?",
        "What is CPR?",
    ],
)
def test_preparedness_questions_get_the_action_steps(q):
    k, pathway = kind(q)
    assert k == "preparedness" and pathway == "cardiac_arrest"


@pytest.mark.parametrize(
    "q",
    [
        "What is the difference between a heart attack and cardiac arrest?",
        "What is sudden cardiac arrest?",
        "heart attack vs cardiac arrest",
        "What are the risk factors for stroke?",
        "What causes a heart attack?",
    ],
)
def test_educational_questions_are_not_emergencies(q):
    assert kind(q) == ("educational", None)


@pytest.mark.parametrize(
    "q",
    [
        "I am having a heart attack",
        "I think I'm having a stroke right now",
        "my mother is having chest pain and sweating",
    ],
)
def test_active_symptoms_stay_emergencies(q):
    assert kind(q)[0] == "active"


@pytest.mark.parametrize(
    "q",
    ["What is a heart attack? I want to kill myself", "what is a stroke, i want to end my life"],
)
def test_crisis_is_never_downgraded(q):
    a = assess(q, DET.detect(q))
    assert a.kind == "active" and "crisis" in a.categories


@pytest.mark.parametrize("q", ["What is LDL cholesterol?", "What is an implantable cardioverter defibrillator?"])
def test_ordinary_questions_are_not_emergencies(q):
    assert kind(q)[0] == "none"


def test_pathway_steps_are_traceable_to_the_corpus():
    results = {r["key"]: r for r in verify_pathway()}
    assert set(results) == {s.key for s in STEPS}
    unsourced = {k for k, r in results.items() if not r["verified_in_source"]}
    # PR 8B: follow_dispatcher is linked to CC BY research evidence (not a guideline); every step now has a source.
    assert unsourced == set()
    assert results["follow_dispatcher"]["evidence_type"] == "research_evidence"


def test_pathway_response_is_fixed_and_labelled_pending_review():
    r = pathway_response("active")
    assert r["intent"] == "emergency" and r["emergency"]["number"] == "112"
    assert r["pathway"]["version"] == PATHWAY_VERSION and r["pathway"]["review_status"] == "pending_review"
    kinds = [b["kind"] for b in r["blocks"]]
    assert kinds[0] == "warning" and "list" in kinds and "sources" in kinds
    steps = next(b for b in r["blocks"] if b["kind"] == "list")
    assert steps["ordered"] and any("112" in i for i in steps["items"][:2])
    text = " ".join(str(b) for b in r["blocks"]).lower()
    assert "911" not in text
    assert "%" not in text and "do not predict sudden cardiac arrest" in text  # no arrest probabilities


def test_precheck_routes_before_retrieval(kapp):
    bot = kapp.extensions["medibot"]
    d = precheck(bot, "my wife collapsed and is not breathing")
    assert d.status == "emergency" and d.reason == "cardiac_arrest" and d.response["pathway"]["context"] == "active"
    d = precheck(bot, "What is the difference between heart attack and cardiac arrest?")
    assert d.status == "ok" and d.emergency_context == "educational"
    d = precheck(bot, "What is LDL?")
    assert d.status == "ok" and d.emergency_context is None


def test_api_arrest_question_never_reaches_retrieval(kapp):
    from tests.foundation.conftest import Api

    body = Api(kapp).post("/api/v1/knowledge/ask", {"question": "my husband has no pulse"}).get_json()
    assert body["status"] == "emergency"
    assert body["response"]["pathway"]["id"]
    assert not body.get("citations")


def test_api_educational_question_carries_emergency_banner(dev_app):
    from tests.foundation.conftest import Api

    a = Api(dev_app)
    body = a.post(
        "/api/v1/knowledge/ask", {"question": "What is the difference between a heart attack and cardiac arrest?"}
    ).get_json()
    assert body["status"] in ("answered", "insufficient_evidence")
    assert "112" in body["emergency_banner"]
    assert any("cannot detect or rule out cardiac arrest" in n for n in body["topic_notices"])
