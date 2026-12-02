"""Emergency detection must catch red flags (false negatives are unacceptable)."""
import pytest

from chatbot.emergency_detector import EmergencyDetector
from chatbot.engine import MediBot


@pytest.fixture(scope="module")
def detector():
    return EmergencyDetector()


@pytest.mark.parametrize("text,category", [
    ("I have chest pain", "cardiac"),
    ("there's a heavy pressure in my chest", "cardiac"),
    ("Chest tightness and sweating", "cardiac"),
    ("I can't breathe properly", "breathing"),
    ("I cant breathe", "breathing"),
    ("my son is struggling to breathe", "breathing"),
    ("her lips are turning blue", "breathing"),
    ("my dad's face is drooping on one side", "stroke"),
    ("sudden weakness on one side of my body", "stroke"),
    ("he has slurred speech", "stroke"),
    ("my mother is unconscious", "unconscious"),
    ("he passed out and won't wake up", "unconscious"),
    ("severe allergic reaction to peanuts", "anaphylaxis"),
    ("my throat is swelling after a bee sting", "anaphylaxis"),
    ("the bleeding won't stop", "bleeding"),
    ("heavy bleeding from a cut", "bleeding"),
    ("she is having a seizure", "seizure"),
    ("my child is convulsing", "seizure"),
    ("I think I took an overdose", "poisoning"),
    ("I want to kill myself", "crisis"),
])
def test_detects_red_flags(detector, text, category):
    result = detector.detect(text)
    assert result.is_emergency, text
    assert category in result.categories
    assert result.emergency_number == "112"


@pytest.mark.parametrize("text", [
    "I have a mild headache",
    "What is asthma?",
    "I have a cough and runny nose",
    "no chest pain, just a sore throat",
    "first aid for a small burn",
])
def test_no_false_alarm_for_routine_messages(detector, text):
    assert not detector.detect(text).is_emergency


def test_negation_does_not_hide_later_red_flag(detector):
    assert detector.detect("no fever but now I have chest pain").is_emergency


def test_emergency_overrides_everything():
    bot = MediBot()
    resp = bot.respond("I have a fever and severe chest pain")
    assert resp["type"] == "emergency"
    assert resp["emergency"]["number"] == "112"
    # Guidance is immediate: no question back to the user.
    assert "?" not in resp["title"]
    assert "112" in resp["text"]


def test_emergency_in_symptom_checker_form():
    bot = MediBot()
    resp = bot.check_symptoms(["fever", "chest pain"])
    assert resp["type"] == "emergency"
