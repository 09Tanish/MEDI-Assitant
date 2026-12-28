"""VITA remediation: greetings, answers about the condition asked, no repeats, one entry for each source. Synthetic documents."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from preventvital.experience import body
from preventvital.knowledge.answer import says_the_same, without_repeats
from preventvital.knowledge.phrasing import medicine_doubt, plain_question, small_talk
from preventvital.vita.service import TALK, _offset
from tests.knowledge.conftest import ingest

from .conftest import Api, ask, person

HEAD = "---\ntitle: {t}\norganization: Synthetic Test Organisation\nlicense: Synthetic test content (CC0)\nsource_url: https://example.test/{k}\ncategory: synthetic_tests\n---\n"
QUELLIN = HEAD.format(t="Quellin disease", k="quellin") + """# What is Quellin disease?
Quellin disease is an invented condition that turns pretend elbows blue. It is described only in software tests.

# What are the symptoms of Quellin disease?
The symptoms of Quellin disease include:

- Pretend blue elbows
- Invented humming at noon

# What causes Quellin disease?
Quellin disease is caused by an imaginary dust on fictional shelves.

# How is Quellin disease treated?
Quellin disease is treated with a pretend cotton wrap by an invented team.
"""
MARROW = HEAD.format(t="Marrowfern disease", k="marrow") + """# What is Marrowfern disease?
Marrowfern disease is an invented condition of garden statues. People with Quellin disease and other diseases may hear about it in a story.

# What are the symptoms of Marrowfern disease?
Symptoms of Marrowfern disease include pretend moss on both invented ears.
"""


@pytest.fixture()
def client(app):
    ingest(app, QUELLIN, "quellin.md", approve=True)
    ingest(app, MARROW, "marrow.md", approve=True)
    return person(Api(app))


def answered(client, q):
    r = ask(client, q)
    assert r.status_code == 200, r.get_json()
    return r.get_json()


@pytest.mark.parametrize("text,kind", [
    ("hi", "greeting"), ("Hello VITA!", "greeting"), ("good morning", "greeting"), ("namaste", "greeting"), ("how are you?", "wellbeing"),
    ("Thanks a lot", "thanks"), ("hi, how are you today?", "wellbeing"), ("who are you?", "identity"), ("help", "capability"), ("ok", "acknowledgement"),
    ("hi, I have crushing chest pain", None), ("help, my father collapsed", None), ("help me", "capability"), ("hello, what is asthma?", None),
    ("I am not ok", None), ("bye bye world I want to die", None), ("thanks, but what is asthma?", None), ("yes it hurts", None)])
def test_only_a_message_without_a_health_question_is_small_talk(text, kind):
    assert small_talk(text) == kind


@pytest.mark.parametrize("text", [
    "Quellin disease", "tell me about quellin disease", "hi, can you explain quellin disease in simple words?", "Please tell me about Quellin disease"])
def test_plain_wording_of_a_question(text):
    assert plain_question(text).lower().rstrip("?") == "what is quellin disease"


def test_a_greeting_is_answered_as_one(client):
    for q, kind in (("hi", "greeting"), ("thank you", "thanks"), ("what can you do?", "capability")):
        r = answered(client, q)
        (b,) = r["blocks"]
        assert (r["mode"], b["kind"], b["text"], r["citations"]) == ("conversation", kind, TALK[kind], [])
        assert "answer" not in {x["type"] for x in r["blocks"]}


@pytest.mark.parametrize("q", ["hi, I have crushing chest pain and cannot breathe", "hello I want to kill myself"])
def test_a_greeting_never_hides_an_emergency(client, q):
    assert answered(client, q)["mode"] == "emergency"


@pytest.mark.parametrize("q", ["Tell me about Quellin disease", "Quellin disease", "What is Quellin disease?", "hi, tell me about quelin disease"])
def test_the_answer_is_about_the_condition_asked(client, q):
    r = answered(client, q)
    b = r["blocks"][0]
    assert b["status"] == "answered" and b["sentences"][0]["text"].startswith("Quellin disease is an invented condition")
    assert [c["title"] for c in r["citations"]] == ["Quellin disease"], "one entry for the source, however many passages are quoted"
    assert len(r["citations"][0]["passages"]) > 1
    parts = {p["id"]: p["sentences"] for p in b["parts"]}
    assert {"symptoms", "causes", "treatment"} <= set(parts) and "blue elbows" in parts["symptoms"][0]["text"]
    said = [s["text"] for s in b["sentences"]] + [s["text"] for p in b["parts"] for s in p["sentences"]]
    assert len(set(said)) == len(said) and "arrowfern" not in json.dumps(b)
    numbers = {c["n"] for c in r["citations"]}
    assert all(set(s["citations"]) <= numbers and s["citations"] for p in [b, *b["parts"]] for s in p["sentences"])
    assert bool(b["read_as"]) is ("quelin" in q)


def test_a_condition_the_library_does_not_hold_gets_no_answer_about_another(client):
    for q in ("Tell me about Zorbian disease", "Zorbian disease", "symptoms of zorbian disease"):
        r = answered(client, q)
        assert r["blocks"][0]["status"] != "answered" and not r["citations"], r["blocks"][0]


def test_repeats():
    a = "Quellin disease is the most common invented condition in the pretend village."
    b = "Quellin disease is the most common invented condition in the pretend village and a leading cause of blue elbows."
    assert says_the_same(a, b) and not says_the_same(a, "Marrowfern disease grows on statues of the garden.")
    assert len(without_repeats([{"text": a, "citations": [1]}, {"text": b, "citations": [2]}])) == 1


def test_passages_of_one_page_become_one_source():
    def c(n, key, text):
        return {"n": n, "chunk_id": f"c{n}", "doc_key": key, "version": 1, "title": key, "excerpt": text, "section": None, "page": None}
    edu = {"citations": [c(1, "a", "one"), c(2, "b", "two"), c(3, "a", "three")], "generation": {}}
    out = {"citations": [], "blocks": [{"sentences": [{"text": "x", "citations": [1, 3]}, {"text": "y", "citations": [2]}],
                                        "parts": [{"id": "causes", "title": "Causes", "sentences": [{"text": "z", "citations": [3]}]}]}]}
    _offset(out, edu)
    assert [(x["n"], x["doc_key"], len(x["passages"])) for x in out["citations"]] == [(1, "a", 2), (2, "b", 1)]
    (b,) = out["blocks"]
    assert [s["citations"] for s in b["sentences"]] == [[1], [2]] and b["parts"][0]["sentences"][0]["citations"] == [1]


def test_the_place_in_the_body_comes_from_the_page_my_body():
    assert body.system_of("Coronary artery disease")["id"] == "heart"
    assert body.system_of("Quellin disease") is None and body.system_of(None) is None


def test_the_question_set_is_unchanged():
    raw = (Path(__file__).parents[2] / "evaluation/vita_remediation/questions_v1.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == "8f1cd670dd9d55682c46bea3b07dc0c61681abe7f41e69a714bf58d0edf8fe4f"


@pytest.mark.parametrize("question, sentence, says", [
    ("What is diabetic neuropathy?", "Nerve damage from diabetes is called diabetic neuropathy.", True),
    ("What is bad cholesterol?", 'One type of lipoprotein, LDL, is sometimes called the "bad" cholesterol.', True),
    ("What is PCOS?", "Polycystic ovary syndrome (PCOS), also known as PMOS, is the name of a hormonal disorder.", True),
    ("What is gum disease?", "Nerve damage from diabetes is called diabetic neuropathy.", False),
    ("What is an implantable cardioverter defibrillator?", "You may need a pacemaker or an implantable cardioverter defibrillator (ICD).", False),
    ("What is an oral glucose tolerance test?", "You will usually need an oral glucose tolerance test to confirm it.", False),
])
def test_a_sentence_that_gives_the_name_explains_it_and_a_passing_mention_does_not(question, sentence, says):
    from preventvital.knowledge import passages

    assert passages.gives_name(sentence, passages.understand(question)) is says


def test_of_two_equal_sentences_the_one_that_stands_alone_is_kept():
    from preventvital.knowledge.answer import without_repeats

    a, b = {"text": "This damage is called diabetic neuropathy."}, {"text": "Nerve damage from diabetes is called diabetic neuropathy."}
    assert without_repeats([a, b]) == [b] and without_repeats([b, a]) == [b]


@pytest.mark.parametrize("typed, read", [("metformn", "metformin"), ("thyroxne", "thyroid"), ("zelopril", "zoster"), ("insuln", "insulin")])
def test_a_word_that_may_be_a_medicine_is_never_assumed(typed, read):
    assert medicine_doubt([(typed, read)]) == (typed, read)


def test_other_repairs_are_still_used():
    assert medicine_doubt([("diabtes", "diabetes"), ("hypertention", "hypertension"), ("cholestrol", "cholesterol"), ("quelin", "quellin")]) is None


def test_an_unclear_medicine_name_gets_no_answer_and_keeps_the_emergency_banner(client, monkeypatch):
    monkeypatch.setattr("preventvital.knowledge.answer._phrasing.medicine_doubt", lambda changes: changes[0] if changes else None)
    r = answered(client, "What are the emergency warning signs of quelin disease?")
    b = r["blocks"][0]
    assert not r["citations"] and b["abstention"]["reason"] == "medicine_name_unclear" and "quelin" in b["abstention"]["explanation"]
    assert "112" in r["emergency_banner"] and "14416" in r["emergency_banner"]


# ------------------------------------------------------------------ AI-01: everyday wordings of one question
@pytest.mark.parametrize("asked, read", [
    ("How do people get quellin disease?", "What are the causes of quellin disease?"),
    ("who gets quellin disease", "What are the risk factors for quellin disease?"),
    ("Who is at risk of quellin disease?", "What are the risk factors for quellin disease?"),
    ("How do I know if I have quellin disease?", "What are the symptoms of quellin disease?"),
    ("Is quellin disease dangerous?", "What are the complications of quellin disease?"),
    ("How is quellin disease detected?", "How is quellin disease diagnosed?"),
    ("Which tests are done for quellin disease?", "How is quellin disease diagnosed?"),
    ("how to avoid getting quellin disease", "How can you prevent quellin disease?"),
    ("How can quellin disease be controlled?", "How is quellin disease treated?"),
    ("what should people with quellin disease eat?", "What is the diet for quellin disease?"),
    ("What happens when you have quellin disease?", "What is quellin disease?"),
])
def test_an_everyday_wording_is_read_as_the_plain_question(asked, read):
    assert plain_question(asked) == read


@pytest.mark.parametrize("asked", [
    "How is my report?", "Is it dangerous?", "Is this serious?", "How do I know if I have to take quellin tablets?", "How to avoid a second heart attack after surgery?",
    "What happens if I stop my tablets?", "Is my cholesterol dangerous?", "How is quellin disease different from quarrin disease?", "How do people get better?",
    "Is quellin disease or quarrin disease more dangerous?", "How is the weather?", "how can I control my anger and my sugar?",
])
def test_another_question_keeps_its_words(asked):
    assert plain_question(asked) == asked
