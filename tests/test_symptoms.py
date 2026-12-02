"""Symptom extraction and educational matching."""
import re

import pytest

from chatbot.engine import MediBot


@pytest.fixture(scope="module")
def bot():
    return MediBot()


def test_extracts_synonyms_and_variations(bot):
    ext = bot.checker.extract("I've been throwing up, have a tummy ache and feel really tired")
    assert {"vomiting", "abdominal_pain", "fatigue"} <= set(ext.found)


def test_tolerates_typos(bot):
    ext = bot.checker.extract("i hav a feaver and caugh")
    assert {"fever", "cough"} <= set(ext.found)


def test_handles_negation(bot):
    ext = bot.checker.extract("I have a sore throat but no fever")
    assert "sore_throat" in ext.found
    assert "fever" in ext.negated and "fever" not in ext.found


def test_matches_respiratory_conditions(bot):
    ids = [m.condition_id for m in bot.checker.match_conditions(["fever", "cough", "sore_throat", "body_aches"])]
    assert "influenza" in ids or "common_cold" in ids


def test_matches_uti(bot):
    ids = [m.condition_id for m in bot.checker.match_conditions(["burning_urination", "frequent_urination"])]
    assert ids[0] == "uti"


def test_hypertension_never_suggested_from_symptoms(bot):
    for m in bot.checker.match_conditions(["headache", "nosebleed", "dizziness"]):
        assert m.condition_id != "hypertension"


def test_response_never_claims_certainty_or_probability(bot):
    resp = bot.respond("I have a fever, headache, cough and body aches")
    text = resp["text"].lower()
    assert "not a diagnosis" in text
    assert not re.search(r"\d+\s?%", text), "no probabilities allowed"
    for phrase in ("you have influenza", "you have the flu", "you definitely", "you probably have", "has been ruled out"):
        assert phrase not in text
    assert "consult" in text or "healthcare professional" in text


def test_conversation_memory_accumulates_symptoms(bot):
    state = {}
    bot.respond("I have a fever", state)
    bot.respond("I also have a sore throat and headache", state)
    assert {"fever", "sore_throat", "headache"} <= set(state["symptoms"])


def test_negation_removes_remembered_symptom(bot):
    state = {}
    bot.respond("I have a fever and cough", state)
    bot.respond("actually I have no fever, but I have a headache", state)
    assert "fever" not in state["symptoms"]
    assert "headache" in state["symptoms"]


def test_clear_symptoms(bot):
    state = {}
    bot.respond("I have a fever", state)
    bot.respond("clear my symptoms", state)
    assert state["symptoms"] == []


def test_form_input_accepts_ids_and_free_text(bot):
    resp = bot.check_symptoms(["fever", "burning when I pee"])
    assert resp["type"] == "symptom_check"
    assert "Burning urination" in resp["symptoms"]


def test_unrecognised_form_input(bot):
    resp = bot.check_symptoms(["xyzzy"])
    assert "couldn't recognise" in resp["text"].lower()
