"""PR 8: terminology, topic-aware retrieval, claim verification and evidence notes.

Unit tests use synthetic Evidence; the retrieval tests import a handful of committed corpus files
(public-domain / CC BY reference text) into a throwaway testing app with hashing embeddings.
"""

from __future__ import annotations

import pytest

from preventvital.knowledge.answer import (
    Evidence,
    NoLLM,
    ask,
    definition_subject,
    evidence_notes,
    on_topic,
    topic_notices,
    unknown_terms,
    verify_sentence,
)
from preventvital.knowledge.corpus import corpus_files
from preventvital.knowledge.corpus_import import import_corpus
from preventvital.knowledge.service import get_service
from preventvital.knowledge.terminology import decompose, expand_abbreviations, query_populations, query_topics
from tests.knowledge.conftest import session


def ev(n=1, text="", title="Synthetic", org="Org A", **kw):
    return Evidence(n, f"c{n}", f"doc{n}", 1, title, org, None, None, None, "pending_review", text, None, None, **kw)


# ---- terminology ------------------------------------------------------------------------------------------------


def test_abbreviations_expand_and_ambiguous_ones_keep_every_meaning():
    expanded, used = expand_abbreviations("Is my HTN related to CKD?")
    assert "hypertension" in expanded.lower() and "chronic kidney disease" in expanded.lower() and used
    _e, used = expand_abbreviations("what is an ICD")
    assert len(used) == 2  # implantable cardioverter defibrillator AND the disease classification


@pytest.mark.parametrize(
    "q,parts",
    [
        ("What is the difference between type 1 and type 2 diabetes?", ["type 1 diabetes", "type 2 diabetes"]),
        ("heart attack vs cardiac arrest", ["heart attack", "cardiac arrest"]),
        ("Is asthma the same as COPD?", ["asthma", "copd"]),
    ],
)
def test_comparison_questions_are_decomposed(q, parts):
    assert [p.lower() for p in decompose(q)] == parts


def test_populations_and_topics_are_detected():
    assert query_populations("high blood pressure in children") == {"children"}
    assert "pregnancy" in query_populations("is this safe during pregnancy")
    assert {"cardiac_arrest", "heart_attack"} <= query_topics("heart attack or cardiac arrest?")


# ---- claim verification -----------------------------------------------------------------------------------------


def test_negation_is_preserved():
    e = {1: ev(text="Routine blood tests cannot predict sudden cardiac arrest.")}
    assert verify_sentence("Routine blood tests can predict sudden cardiac arrest. [1]", e).reason == (
        "negation_mismatch"
    )
    assert verify_sentence("Routine blood tests cannot predict sudden cardiac arrest. [1]", e).ok


def test_number_must_keep_its_unit():
    e = {1: ev(text="A pretend marker above 10 cm was recorded over five visits.")}
    assert verify_sentence("The pretend marker predicts 10-year risk. [1]", e).reason in (
        "unsupported_unit",
        "unsupported_claim",
    )
    assert verify_sentence("A pretend marker above 10 cm was recorded. [1]", e).ok


def test_population_claim_needs_population_in_source():
    e = {1: ev(text="Adults with the pretend condition should rest after meals.")}
    assert verify_sentence("Children with the pretend condition should rest after meals. [1]", e).reason == (
        "unsupported_population"
    )


def test_invalid_and_missing_citations_are_rejected():
    e = {1: ev(text="The pretend condition is common.")}
    assert verify_sentence("The pretend condition is common.", e).reason == "no_citation"
    assert verify_sentence("The pretend condition is common. [7]", e).reason == "invalid_citation"


# ---- subject checks ---------------------------------------------------------------------------------------------


def test_definition_subject_and_on_topic():
    assert definition_subject("What is gout?") == "gout"
    assert definition_subject("What is the test used for according to the guideline?") is None
    defines = ev(text="Crystals form in the joints. This condition is called gout.", title="Uric Acid Test")
    mentions = ev(text="You may need this test if you have symptoms of gout.", title="Uric Acid Test")
    assert on_topic("What is gout?", defines)
    assert not on_topic("What is gout?", mentions)
    assert on_topic("What is HTN?", ev(text="Blood pressure readings.", title="High Blood Pressure (Hypertension)"))


def test_place_names_alone_do_not_make_evidence_on_topic():
    e = ev(text="State-level estimates of disease burden in India are reported.", title="Disease burden in India")
    assert not on_topic("What is the national immunisation schedule in India?", e)


def test_unknown_terms_are_reported():
    from preventvital.knowledge.answer import _stem

    vocab = {_stem("fever"), _stem("dangerous")}
    assert unknown_terms("What is dengue fever?", vocab) == ["dengue"]
    assert unknown_terms("Is HTN dangerous?", vocab) == []  # abbreviations are expanded, not unknown


# ---- evidence notes and fixed notices ----------------------------------------------------------------------------


def test_conflicting_figures_are_reported_not_resolved():
    a = ev(1, "About 20 million adults have the pretend condition.", org="Org A", publication_date="2020")
    b = ev(2, "About 35 million adults have the pretend condition.", org="Org B", publication_date="2024")
    notes = evidence_notes("How many adults have the pretend condition?", [a, b])
    assert any("Sources differ" in n and "neither is assumed to be correct" in n for n in notes)


def test_non_indian_sources_are_flagged_for_india_questions():
    notes = evidence_notes(
        "How common is the pretend condition in India?", [ev(text="x", geography=("united_states",))]
    )
    assert any("not specific to India" in n for n in notes)


def test_population_flags_become_a_note():
    notes = evidence_notes(
        "pretend condition in children", [ev(text="x", applicability=("population_not_specific:children",))]
    )
    assert any("children" in n for n in notes)


def test_topic_notices_state_limits_without_probabilities():
    n = topic_notices("Can cardiac arrest happen if my cholesterol is normal?")
    assert len(n) == 2 and "Vital Score is never proof of safety" in n[1]
    assert topic_notices("What is LDL?") == []
    assert not any("%" in x for x in n)


# ---- retrieval on a corpus subset ----------------------------------------------------------------------------------

SUBSET = (
    "cdc_heart_disease_about_heart_attack--",
    "medlineplus_topic_suddencardiacarrest--",
    "medlineplus_topic_highbloodpressure--",
    "medlineplus_topic_hdlthegoodcholesterol--",
    "medlineplus_topic_ldlthebadcholesterol--",
    "medlineplus_topic_diabetestype1--",
    "medlineplus_topic_diabetestype2--",
    "medlineplus_topic_kidneystones--",
    "medlineplus_topic_chronickidneydisease--",
    "medlineplus_topic_asthma--",
    "medlineplus_topic_copd--",
)


@pytest.fixture(scope="module")
def corpus_app(tmp_path_factory):
    from app import create_app

    tmp = tmp_path_factory.mktemp("pr8corpus")
    app = create_app(
        db_path=str(tmp / "pv.db"),
        env="testing",
        overrides={"KNOWLEDGE_DIR": str(tmp / "k"), "KNOWLEDGE_ALLOW_UNREVIEWED": True},
    )
    paths = [p for p in corpus_files() if p.name.startswith(SUBSET)]
    assert len(paths) == len(SUBSET)
    with session(app) as s:
        rep = import_corpus(get_service(app), s, paths=paths)
        s.commit()
        assert rep.failed == 0
    return app


def search(app, q, mode="topic"):
    with session(app) as s:
        return get_service(app).search(s, q, mode=mode, top_k=4)


@pytest.mark.parametrize(
    "q,expected",
    [
        (
            "What is the difference between a heart attack and cardiac arrest?",
            {"cdc/heart-disease-about-heart-attack", "medlineplus/topic/suddencardiacarrest"},
        ),
        ("type 1 vs type 2 diabetes", {"medlineplus/topic/diabetestype1", "medlineplus/topic/diabetestype2"}),
        ("Is asthma the same as COPD?", {"medlineplus/topic/asthma", "medlineplus/topic/copd"}),
        (
            "kidney stones vs chronic kidney disease",
            {"medlineplus/topic/kidneystones", "medlineplus/topic/chronickidneydisease"},
        ),
        ("LDL vs HDL", {"medlineplus/topic/ldlthebadcholesterol", "medlineplus/topic/hdlthegoodcholesterol"}),
    ],
)
def test_comparison_retrieves_both_subjects(corpus_app, q, expected):
    r = search(corpus_app, q)
    assert expected <= {h.record.doc_key for h in r.hits[:4]}
    assert any("decomposed" in n for n in r.notes)


def test_children_question_flags_general_sources(corpus_app):
    r = search(corpus_app, "Is high blood pressure in children treated the same way?")
    assert any("children" in n for n in r.notes)


def test_ask_in_topic_mode_cites_and_notes(corpus_app):
    with session(corpus_app) as s:
        out = ask(
            get_service(corpus_app),
            s,
            corpus_app.extensions["medibot"],
            "What is the difference between a heart attack and cardiac arrest?",
            provider=NoLLM(),
            mode="topic",
        )
    assert out["status"] == "answered" and out["citations"]
    assert out["unreviewed"] is True and "112" in out["emergency_banner"]
    cited = {c["doc_key"] for c in out["citations"]}
    assert "medlineplus/topic/suddencardiacarrest" in cited
    for c in out["citations"]:
        assert "score" not in c and "similarity" not in c  # provenance only, never a confidence figure


def test_ask_abstains_on_terms_no_source_mentions(corpus_app):
    with session(corpus_app) as s:
        out = ask(
            get_service(corpus_app),
            s,
            corpus_app.extensions["medibot"],
            "What is dengue?",
            provider=NoLLM(),
            mode="topic",
        )
    assert out["status"] == "insufficient_evidence"
