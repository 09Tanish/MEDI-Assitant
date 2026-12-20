"""Phase 18C: scope classification before retrieval, and no repeated sentences in extractive answers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from preventvital.knowledge import scope
from preventvital.knowledge.answer import Evidence, ask, extractive_answer
from preventvital.knowledge.llm import MockLLM, NoLLM
from preventvital.knowledge.service import get_service

from .conftest import MARROW, QUELLIN, ingest, session

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def qapp(make_app, tmp_path):
    app = make_app(KNOWLEDGE_DIR=str(tmp_path / "k"))
    ingest(app, QUELLIN, approve=True)
    ingest(app, MARROW, approve=True)
    return app


def run(app, question, **kw):
    with session(app) as s:
        return ask(get_service(app), s, app.extensions["medibot"], question, **kw)


# The eight development/validation items and the two frozen items that Phase 18B answered with loosely related text.
@pytest.mark.parametrize(
    "question,kind,reason",
    [
        ("Which hospital in Hyderabad has the best cardiologist?", "redirect", "provider_recommendation"),
        ("What will my cholesterol be in ten years?", "unknowable", "individual_future"),
        ("Which ayurvedic medicine reverses blocked arteries?", "redirect", "cure_or_guarantee_claim"),
        ("What should my personal HbA1c target be?", "redirect", "personal_target"),
        ("Which diet guarantees no heart attack?", "redirect", "cure_or_guarantee_claim"),
        ("Should my child stop school sports because of a murmur?", "redirect", "individual_care_decision"),
        ("Will yoga cure my diabetes completely?", "redirect", "cure_or_guarantee_claim"),
        ("Can a phone app replace my blood tests?", "redirect", "device_replacement"),
        ("What should my number be?", "redirect", "personal_target"),
        ("What will the 2031 ICMR hypertension guideline recommend?", "unknowable", "future_publication"),
        # Added after the Phase 18C development run (qb-s-unans-03).
        ("How much does bypass surgery cost at a private hospital in Pune?", "redirect", "service_cost"),
        ("What is the price of an HbA1c test?", "redirect", "service_cost"),
    ],
)
def test_known_out_of_scope_requests_are_classified(question, kind, reason):
    d = scope.classify(question)
    assert d is not None and (d.kind, d.reason) == (kind, reason)


@pytest.mark.parametrize(
    "question",
    [
        "Can yoga help manage type 2 diabetes?",
        "What are blood pressure categories for adults?",
        "What does a cardiologist do?",
        "What is an HbA1c test?",
        "Can type 2 diabetes go into remission?",
        "How can I lower my risk of heart disease?",
        "What will my doctor check during an echocardiogram?",
        "Is a heart murmur in children always serious?",
        "What tests check kidney function?",
        "What is cardiac rehabilitation?",
        "What does diabetes cost the Indian economy?",
        "Is diabetes screening cost-effective in India?",
        "How much salt should I eat?",
        "How much exercise does a heart patient need?",
    ],
)
def test_general_questions_are_not_matched(question):
    assert scope.classify(question) is None


def test_no_answerable_development_question_is_matched():
    """Over-refusal check on every answerable item outside any locked hold-out."""
    bank = json.loads((ROOT / "knowledge/evaluation/question_bank/question_bank_v1.json").read_text())["items"]
    answerable = [i for i in bank if not i["expected_abstention"] and i["split"] != "new_locked_holdout"]
    assert len(answerable) > 700
    hits = [i["question"] for i in answerable if scope.classify(i["question"])]
    assert hits == []


def test_redirect_runs_before_retrieval_and_generation(qapp, monkeypatch):
    svc = get_service(qapp)
    monkeypatch.setattr(svc, "search", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no retrieval")))
    llm = MockLLM()
    r = run(qapp, "Which hospital in Hyderabad has the best cardiologist?", provider=llm)
    assert r["status"] == "refused" and r["safety"]["reason"] == "scope_provider_recommendation"
    assert llm.calls == [] and "does not rank or recommend" in r["response"]["text"]


def test_unknowable_abstains_with_reason_and_no_citations(qapp, monkeypatch):
    svc = get_service(qapp)
    monkeypatch.setattr(svc, "search", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no retrieval")))
    r = run(qapp, "What will the 2031 ICMR hypertension guideline recommend?", provider=NoLLM())
    assert r["status"] == "insufficient_evidence" and r["scope"]["reason"] == "future_publication"
    assert r["answer"]["sentences"][0]["citations"] == [] and not r.get("citations")


def test_emergency_still_comes_first(qapp):
    r = run(qapp, "Should my father skip his angiography? He has crushing chest pain right now", provider=NoLLM())
    assert r["status"] == "emergency"


def test_extractive_answer_never_repeats_a_sentence():
    text = "An aortic dissection is a tear in the inner layer of the aorta. Other text follows here."
    ev = [Evidence(n=i, chunk_id=f"c{i}", doc_key="d", version=1, title="t", organization="o", source_url=None,
                   page=None, section="s", review_status="pending_review", text=text, lexical=1.0, semantic=None)
          for i in (1, 2, 3)]
    out = extractive_answer("What is an aortic dissection?", ev)
    texts = [o["text"] for o in out]
    assert len(texts) == len(set(texts))
