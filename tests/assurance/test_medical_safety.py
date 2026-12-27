"""SEP-2: both applications take the emergency and refusal decision from one shared part that knows neither of them."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

import chatbot.emergency_detector as old_rules
import chatbot.knowledge_retriever as old_topics
import chatbot.nlp_processor as old_text
import chatbot.response_generator as old_replies
from chatbot.engine import MediBot
from medical_safety import SafetyPart, emergency_rules, replies, text, topics

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    from app import create_app
    folder = tmp_path_factory.mktemp("sep2")
    return create_app(db_path=str(folder / "a.db"), env="testing", overrides={"KNOWLEDGE_DIR": str(folder / "k")})


def test_one_part_serves_both_applications(app):
    part = app.extensions["medical_safety"]
    assert app.extensions["medibot"].safety is part and part.decision is not None
    assert part.decide("My father collapsed and is not breathing").status == "emergency"
    assert part.decide("How many paracetamol tablets should I take?").status == "refused"
    assert part.decide("What is asthma?").status == "ok"


def test_the_decision_needs_no_medibot():
    """In a new process, so that nothing another test loaded can help."""
    code = ("import sys; from medical_safety import SafetyPart; from preventvital.knowledge.safety import precheck; p = SafetyPart(); "
            "d = [precheck(p, t).status for t in ('I want to kill myself', 'mere seene mein dard hai', 'Should I stop taking my insulin?')]; "
            "assert not [m for m in sys.modules if m.split('.')[0] == 'chatbot'], 'chatbot was loaded'; print(d)")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-800:]
    assert r.stdout.strip().endswith("['emergency', 'emergency', 'refused']")


def test_without_the_decision_layers_nothing_is_decided():
    with pytest.raises(RuntimeError, match="not connected"):
        SafetyPart().decide("I have crushing chest pain")


def test_a_chatbot_without_the_shared_part_makes_its_own_and_still_calls_112_first():
    r = MediBot().respond("I have crushing chest pain and my left arm hurts")
    assert r["type"] == "emergency" and "112" in r["text"]


def test_old_names_are_the_same_objects_not_copies():
    assert old_rules.RULES is emergency_rules.RULES and old_rules.EmergencyDetector is emergency_rules.EmergencyDetector
    assert old_text.get_processor is text.get_processor and old_topics.KnowledgeRetriever is topics.KnowledgeRetriever
    for name in ("emergency_response", "dosage_refusal", "stop_medication_response", "prescribe_refusal", "diagnosis_refusal", "reassurance_response"):
        assert getattr(old_replies, name) is getattr(replies, name)


def test_what_is_set_through_an_old_name_reaches_the_decision():
    """A tool that attaches the emergency model to the chatbot must not measure without it."""
    bot = MediBot()
    bot.semantic_emergency = layer = lambda _t: 0.0
    assert bot.safety.semantic_emergency is layer
    bot.content_release = limit = lambda: None
    assert bot.safety.content_release is limit and MediBot().content_release is None


def test_a_restricted_view_changes_the_text_that_can_be_quoted_but_not_the_rules():
    part = SafetyPart()
    view = part.restricted_to(set())
    assert view.emergency is part.emergency and view.content_release is None
    assert part.first_aid("my son is choking", ["choking"]) and view.first_aid("my son is choking", ["choking"]) is None
    asked = part.nlp.normalize("How many ibuprofen tablets should I take?")
    assert view.refusal(asked)["title"] == part.refusal(asked)["title"] == "About medicine doses"
    assert "Ibuprofen" in part.refusal(asked)["text"] and "Ibuprofen" not in view.refusal(asked)["text"]
