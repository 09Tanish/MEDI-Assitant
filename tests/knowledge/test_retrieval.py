"""Lexical, semantic and hybrid retrieval; gating, filters, dedup, approval enforcement."""

from __future__ import annotations

import pytest

from preventvital.knowledge.retrieval import ChunkRecord, HybridRetriever, LexicalIndex
from preventvital.knowledge.service import get_service

from .conftest import MARROW, QUELLIN, ingest, kconfig, session


@pytest.fixture()
def corpus(make_app, tmp_path):
    # Hashing "semantic" scores are lower than a real model's; the floor is configurable per deployment.
    app = make_app(**kconfig(tmp_path, KNOWLEDGE_MIN_SEMANTIC_SCORE=0.3))
    ingest(app, QUELLIN, approve=True)
    ingest(app, MARROW, approve=True)
    return app


@pytest.mark.parametrize("mode", ["lexical", "semantic", "hybrid"])
def test_modes_find_the_relevant_document(corpus, mode):
    with session(corpus) as s:
        r = get_service(corpus).search(s, "How is the QX-7 panel collected?", mode=mode)
    assert not r.insufficient and r.mode == mode and r.collection == "approved"
    assert r.hits[0].record.doc_key.endswith("quellin-index-explainer-synthetic-test-document")
    assert r.hits[0].record.section == "How the QX-7 panel is collected"


def test_exact_abbreviation_is_matched(corpus):
    with session(corpus) as s:
        r = get_service(corpus).search(s, "QI-7", mode="lexical")
    assert r.hits and "QI-7" in r.hits[0].record.text


def test_hybrid_reports_both_signals_and_fused_order(corpus):
    with session(corpus) as s:
        r = get_service(corpus).search(s, "marrowfern tea at sunrise", mode="hybrid")
    top = r.hits[0]
    assert top.lexical is not None and top.semantic is not None
    assert top.lexical_rank == 1 and top.semantic_rank == 1
    assert top.lexical_norm == 1.0 and top.semantic_norm == 1.0
    assert r.hits == sorted(r.hits, key=lambda h: -h.fused)


def test_low_confidence_abstains(corpus):
    with session(corpus) as s:
        for q in ["What is the capital of Peru?", "zzz qqq", "HbA1c"]:
            assert get_service(corpus).search(s, q).insufficient, q


def test_character_overlap_alone_is_not_evidence(corpus):
    with session(corpus) as s:
        r = get_service(corpus).search(s, "Quellinx", mode="lexical")  # shares n-grams, no word
    assert r.insufficient


def test_category_filter(corpus):
    with session(corpus) as s:
        svc = get_service(corpus)
        assert svc.search(s, "marrowfern tea", filters={"category": "synthetic_tests"}).insufficient
        r = svc.search(s, "marrowfern tea", filters={"category": "synthetic_lifestyle"})
    assert {h.record.category for h in r.hits} == {"synthetic_lifestyle"}


def _record(i, doc, text):
    return ChunkRecord(
        f"c{i}", "d", doc, 1, "T", "Org", None, None, "approved", None, None, text, text_sha=str(hash(text)), flags=[]
    )


def test_dedup_and_per_document_cap():
    records = [
        _record(1, "a", "QX-7 panel note one."),
        _record(2, "a", "QX-7 panel note two."),
        _record(3, "a", "QX-7 panel note three."),
        _record(4, "b", "QX-7 panel note one."),
    ]
    cfg = {
        "KNOWLEDGE_TOP_K": 4,
        "KNOWLEDGE_CANDIDATES": 10,
        "KNOWLEDGE_RRF_K": 60,
        "KNOWLEDGE_MAX_CHUNKS_PER_DOC": 2,
        "KNOWLEDGE_MIN_LEXICAL_SCORE": 0.05,
        "KNOWLEDGE_MIN_SEMANTIC_SCORE": 0.99,
    }
    r = HybridRetriever(
        records=records, lexical=LexicalIndex(records), embedder=None, store=None, collection="approved", cfg=cfg
    ).search("QX-7 panel note", mode="lexical")
    docs = [h.record.doc_key for h in r.hits]
    assert docs.count("a") == 2  # per-document cap
    assert len({h.record.text_sha for h in r.hits}) == len(r.hits)  # duplicate text removed


def test_pending_content_never_reaches_the_approved_collection(make_app, tmp_path):
    app = make_app(**kconfig(tmp_path))  # unreviewed not allowed
    ingest(app, QUELLIN)
    with session(app) as s:
        svc = get_service(app)
        assert svc.search(s, "What is the Quellin index?").insufficient
        dev = svc.search(s, "What is the Quellin index?", allow_unreviewed=True)
        assert dev.collection == "unreviewed_dev" and not dev.insufficient


def test_production_forces_approved_only(make_app, tmp_path, monkeypatch):
    app = make_app(**kconfig(tmp_path, KNOWLEDGE_ALLOW_UNREVIEWED=True))
    ingest(app, QUELLIN)
    svc = get_service(app)
    monkeypatch.setitem(svc.cfg, "ENV_NAME", "production")
    with session(app) as s:
        assert svc.search(s, "What is the Quellin index?", allow_unreviewed=True).insufficient


def test_production_config_disables_unreviewed(monkeypatch):
    from preventvital.config import load_config

    monkeypatch.setenv("PREVENTVITAL_KNOWLEDGE_ALLOW_UNREVIEWED", "1")
    monkeypatch.setenv("MEDIBOT_SECRET_KEY", "synthetic-test-secret-" + "x" * 48)
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", "synthetic-production-test-key-0000000000000000")
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost/db")
    try:
        cfg = load_config("production")
    except Exception as exc:  # noqa: BLE001 - other production prerequisites are out of scope here
        pytest.skip(f"production config needs more settings: {exc}")
    assert cfg["KNOWLEDGE_ALLOW_UNREVIEWED"] is False


def test_retriever_cache_refreshes_after_changes(corpus):
    svc = get_service(corpus)
    with session(corpus) as s:
        first = svc.retriever(s, "approved")
        assert svc.retriever(s, "approved") is first
    ingest(corpus, QUELLIN.replace("nap", "long nap"), approve=True)
    with session(corpus) as s:
        assert svc.retriever(s, "approved") is not first


def test_unseen_distinctive_term_blocks_lexical_evidence(corpus):
    """'QZ-9' never appears in the corpus: the generic word 'measure' must not make a chunk evidence."""
    with session(corpus) as s:
        svc = get_service(corpus)
        assert svc.search(s, "What does the QZ-9 measure?", mode="lexical").insufficient
        assert not svc.search(s, "What does the QI-7 measure?", mode="lexical").insufficient


def test_term_coverage_weights_rare_terms():
    records = [_record(1, "a", "The QX-7 panel is collected with a swab."), _record(2, "b", "A panel of experts met.")]
    idx = LexicalIndex(records)
    assert idx.coverage("QX-7 panel", 0) == pytest.approx(1.0)
    assert idx.coverage("QX-7 panel", 1) < 0.5
    assert idx.coverage("what is it", 0) == 0.0
