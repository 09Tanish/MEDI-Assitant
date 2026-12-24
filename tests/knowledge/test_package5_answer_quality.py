"""Audit package 5: the passage must be about the condition asked about and about the question (AUD-02-001, AUD-05-002)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from preventvital.knowledge import passages as P
from preventvital.knowledge.answer import quotable
from preventvital.knowledge.documents import Section, chunk_sections, sentences
from preventvital.knowledge.retrieval import index_text


def rec(title, section, text, key=None, n=0, **kw):
    key = key or title.lower().replace(" ", "-")
    return SimpleNamespace(**{"chunk_id": f"{key}-{n}", "doc_key": key, "title": title, "section": section, "text": text,
                              "evidence_type": None, "population": ("general",), **kw})


CORPUS = [
    rec("Stroke: Symptoms", "Symptoms", "Signs of a stroke may include:\nSudden confusion\nSudden trouble seeing\nSudden headache"),
    rec("Stroke", "What causes a stroke?", "A stroke is caused by blocked blood flow or bleeding in the brain."),
    rec("Diabetes", "What is diabetes?", "Diabetes is a disease in which your blood glucose is too high."),
    rec("Diabetes", "What are the symptoms of diabetes?", "Symptoms include:\nThirst\nHunger\nFeeling tired", n=1),
    rec("Hodgkin Lymphoma Treatment", "Survival", "The chance of survival depends on the stage of the lymphoma."),
    rec("Pulmonary Fibrosis: Symptoms", "Symptoms", "The most common symptoms are:\nShortness of breath\nA dry cough"),
    rec("Low Blood Sugar (Hypoglycemia)", "Symptoms", "Common symptoms may include:\nShaking\nSweating\nHunger"),
    rec("High Blood Pressure", "What is high blood pressure?",
        "Your arteries (AR-tuh-reez): A blood vessel that carries blood from the heart. are pipes for blood. "
        "High blood pressure is when the force of the blood is too high."),
    rec("High Blood Pressure in Children", "Symptoms", "Symptoms in children include headache and tiredness."),
    rec("Asthma", "What is asthma?", "Asthma is a long-term lung disease. Call 911 right away if you cannot breathe."),
]


def answer(q):
    asked = P.understand(q)
    return [] if asked is None else P.pick(P.Library(CORPUS), asked, lambda r: True, quotable)


@pytest.mark.parametrize("question", [
    "What are the symptoms of heat stroke?", "What is diabetes insipidus and its symptoms?", "Why does diabetes insipidus happen?",
    "What is the survival rate for non-Hodgkin lymphoma?", "What are the signs of fibromyalgia?", "What is pulmonary hypertension?"])
def test_a_similar_name_is_never_the_condition_asked_about(question):
    asked = P.understand(question)
    assert asked is not None and answer(question) == []
    library = P.Library(CORPUS)
    assert not any(P.usable(r.title, r.text, asked, library) for r in CORPUS)


@pytest.mark.parametrize("question,title", [
    ("What are 5 symptoms of a stroke?", "Stroke: Symptoms"), ("What is the main cause of stroke?", "Stroke"),
    ("What are the first signs of hypoglycaemia?", "Low Blood Sugar (Hypoglycemia)"),
    ("What is hypertension?", "High Blood Pressure"), ("What is diabetes?", "Diabetes")])
def test_the_passage_is_about_the_question_and_the_name_may_be_a_synonym(question, title):
    assert [p.record.title for p in answer(question)] == [title]


def test_a_list_is_quoted_as_a_list_and_a_note_inside_a_sentence_is_left_out():
    unit = answer("What are the symptoms of a stroke?")[0].units[0]
    assert unit.items == ["Sudden confusion", "Sudden trouble seeing", "Sudden headache"]
    assert unit.shown().count("\n• ") == 3
    text = "Your arteries (AR-tuh-reez): A blood vessel that carries blood from the heart. are pipes for blood."
    assert [u.text for u in P.reading_units(text)] == ["Your arteries are pipes for blood."]


def test_a_note_that_cannot_be_removed_safely_drops_the_sentence():
    assert P.reading_units("Genes (jeen): The unit that passes heredity. Genes are pieces of DNA and hold plans.")[0].text \
        == "Genes are pieces of DNA and hold plans."


def test_another_countrys_emergency_number_is_never_quoted():
    assert "911" not in " ".join(u.shown() for p in answer("What is asthma?") for u in p.units)


def test_a_source_for_another_group_is_not_preferred_and_forms_outside_the_rule_are_left_to_the_general_search():
    for q in ("Does stress cause asthma?", "What is a normal blood pressure?", "What is the difference between asthma and COPD?"):
        assert P.understand(q) is None
    assert P.title_name("High Blood Pressure in Children").population == "children"


def test_every_word_of_a_quote_is_in_the_source():
    library = P.Library(CORPUS)
    for q in ("What is hypertension?", "What are the symptoms of diabetes?", "What causes a stroke?"):
        for p in P.pick(library, P.understand(q), lambda r: True, quotable):
            for u in p.units:
                for part in (u.text.rstrip(":"), *u.items):
                    assert part in P.without_glosses(p.record.text)


def test_import_keeps_lines_and_the_index_does_not_change():
    text = "Signs include:\nThirst\nFeeling tired\nAsk your doctor. They can test you."
    chunk = chunk_sections([Section(text, "Symptoms")])[0]
    assert chunk.text == text
    assert index_text("T", "Symptoms", chunk.text) == "T. Symptoms. " + " ".join(sentences(text))
    long = "\n".join(f"Item number {i} of a long list of things." for i in range(80))
    pieces = chunk_sections([Section(long, "S")])
    assert len(pieces) > 1 and all("\n" in p.text for p in pieces)


def test_the_release_searches_with_the_semantic_model_in_its_image(tmp_path):
    from pathlib import Path

    from preventvital.knowledge.embeddings import build_embedder
    root = Path(__file__).resolve().parents[2]
    assert "PREVENTVITAL_EMBEDDING_BACKEND=onnx" in (root / "Dockerfile").read_text()
    render = (root / "render.yaml").read_text().split("key: PREVENTVITAL_EMBEDDING_BACKEND")[1].splitlines()[1]
    assert render.split()[:2] == ["value:", "onnx"]
    embedder = build_embedder({"KNOWLEDGE_EMBEDDING_BACKEND": "onnx", "EMERGENCY_MODEL_DIR": str(tmp_path)})
    assert "onnx" in embedder.name and embedder.dimension == 384


@pytest.mark.parametrize("question", [
    "What is a healthy diet according to WHO?", "How many deaths each year are caused by stroke?", "How does tobacco cause cancer?",
    "What are the dangers of secondhand smoke?", "What are the risks of cancer screening tests?", "What is metformin used for?"])
def test_a_question_about_something_else_than_the_condition_goes_to_the_general_search(question):
    assert P.understand(question) is None


@pytest.mark.parametrize("question", ["What is measured by a serum creatinine test?", "What is the purpose of a creatinine test?",
                                      "What does a creatinine blood test show?"])
def test_questions_about_what_a_test_is_for(question):
    pages = [rec("Creatinine Test", "What is a creatinine test?", "This test measures creatinine levels in your blood.",
                 "medlineplus/test/creatinine-test"),
             rec("Kidney Disease", "What is kidney disease?", "Kidney disease is damage to the kidneys. Creatinine may rise.")]
    asked = P.understand(question)
    assert asked.facets == ["purpose"]
    assert [p.record.title for p in P.pick(P.Library(pages), asked, lambda r: True, quotable)] == ["Creatinine Test"]


def test_what_something_is_not_is_no_definition():
    asked = P.understand("What are kidney stones?")
    assert P.defines("Kidney stones are hard pieces of material that form in your kidneys.", asked)
    assert not P.defines("Complications of kidney stones are rare if you seek treatment.", asked)
    assert not P.defines("For most people, kidney stones are preventable.", asked)


def test_a_page_about_the_group_asked_about_comes_first():
    asked = P.understand("What are the symptoms of high blood pressure in children?")
    pages = [*CORPUS, rec("Hypertension", "Symptoms", "Symptoms of hypertension may include:\nHeadache\nNosebleeds\nDizziness")]
    assert [p.record.title for p in P.pick(P.Library(pages), asked, lambda r: True, quotable)] == ["High Blood Pressure in Children"]
