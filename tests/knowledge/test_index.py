"""Embeddings, Chroma storage, registry versioning, review gating, reindex and delete."""

from __future__ import annotations

import numpy as np
import pytest
from sqlalchemy import select

from preventvital.knowledge.embeddings import HashingEmbedder, SentenceTransformerEmbedder, build_embedder
from preventvital.knowledge.models import KnowledgeChunk, KnowledgeDocument
from preventvital.knowledge.service import KnowledgeError, get_service
from preventvital.knowledge.vectorstore import ChromaVectorStore, VectorStoreUnavailable

from .conftest import INJECTION, KB_PATH, MARROW, QUELLIN, ingest, session


def test_hashing_embedder_is_deterministic_and_normalised():
    e = HashingEmbedder()
    a = e.embed_documents(["QX-7 panel", "QX-7 panel", "marrowfern tea"])
    assert a.shape == (3, 768)
    np.testing.assert_allclose(np.linalg.norm(a, axis=1), 1.0, rtol=1e-5)
    assert a[0] @ a[1] == pytest.approx(1.0) and a[0] @ a[2] < 0.5
    assert HashingEmbedder().fingerprint == e.fingerprint


def test_sentence_transformer_is_lazy_and_failure_is_clean(monkeypatch):
    emb = SentenceTransformerEmbedder("definitely/not-a-real-model-for-tests")
    assert not emb.loaded  # construction loads nothing
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    from preventvital.knowledge.embeddings import EmbeddingUnavailable

    with pytest.raises(EmbeddingUnavailable):
        emb.embed_query("anything")


def test_build_embedder_rejects_unknown_backend():
    with pytest.raises(ValueError):
        build_embedder({"KNOWLEDGE_EMBEDDING_BACKEND": "magic"})


def test_chroma_store_roundtrip_and_persistence(tmp_path):
    cfg = {"KNOWLEDGE_VECTOR_STORE": "chroma-persistent", "KNOWLEDGE_DIR": str(tmp_path)}
    e = HashingEmbedder()
    vecs = e.embed_documents(["alpha QX-7", "beta marrowfern", "gamma QX-7 sample"])
    store = ChromaVectorStore(cfg, e.fingerprint)
    store.upsert(
        "approved",
        ["a", "b", "c"],
        vecs,
        [{"doc_key": "k/1", "category": "x"}, {"doc_key": "k/2", "category": "y"}, {"doc_key": "k/1", "category": "x"}],
    )
    hits = store.query("approved", e.embed_query("QX-7"), 3)
    assert hits[0][0] in {"a", "c"} and all(-1.01 <= s <= 1.01 for _, s in hits)
    assert [h[0] for h in store.query("approved", vecs[1], 3, {"category": "y"})] == ["b"]
    assert store.count("unreviewed_dev") == 0
    store.delete_document("k/1")
    assert ChromaVectorStore(cfg, e.fingerprint).ids("approved") == {"b"}  # persisted on disk
    assert ChromaVectorStore(cfg, "otherspace").count("approved") == 0  # different model never mixes


def test_vector_store_misconfiguration_is_reported():
    with pytest.raises(VectorStoreUnavailable):
        ChromaVectorStore({"KNOWLEDGE_VECTOR_STORE": "chroma-http", "KNOWLEDGE_CHROMA_HOST": None}, "x")
    with pytest.raises(VectorStoreUnavailable):
        ChromaVectorStore({"KNOWLEDGE_VECTOR_STORE": "chroma-persistent", "KNOWLEDGE_DIR": None}, "x")


def test_ingest_is_idempotent_and_versions_new_content(kapp):
    svc = get_service(kapp)
    key = ingest(kapp, QUELLIN, "q.md")
    assert ingest(kapp, QUELLIN, "q.md") == key
    with session(kapp) as s:
        assert len(s.scalars(select(KnowledgeDocument).where(KnowledgeDocument.doc_key == key)).all()) == 1
    ingest(kapp, QUELLIN, approve=True)  # unchanged: approve the live v1
    assert svc.store().count("approved") == 2
    ingest(kapp, QUELLIN.replace("48 hours", "72 hours"), "q.md")
    with session(kapp) as s:
        docs = s.scalars(
            select(KnowledgeDocument).where(KnowledgeDocument.doc_key == key).order_by(KnowledgeDocument.version)
        ).all()
        assert [(d.version, d.status, d.review_status) for d in docs] == [
            (1, "superseded", "approved"),
            (2, "active", "pending_review"),
        ]
        # approval never carries over to new content; superseded vectors are gone
        assert svc.store().count("approved") == 0
        assert svc.store().ids("unreviewed_dev") == {c.id for c in docs[1].chunks}
        assert docs[1].chunks[0].id != docs[0].chunks[0].id


def test_review_moves_between_collections_and_requires_live_version(kapp):
    svc = get_service(kapp)
    key = ingest(kapp, QUELLIN)
    with session(kapp) as s:
        with pytest.raises(KnowledgeError) as exc:
            svc.review(s, key, "approved", reviewer_user_id="u", reviewer_name="Synthetic Reviewer", version=2)
        assert exc.value.code == "version_mismatch"
        doc, indexed, _ = svc.review(
            s, key, "approved", reviewer_user_id="u", reviewer_name="Synthetic Reviewer", version=1
        )
        s.commit()
        assert indexed and doc.reviewer_name == "Synthetic Reviewer" and doc.reviewed_at is not None
        assert svc.store().count("approved") == 2 and svc.store().count("unreviewed_dev") == 0
        svc.review(s, key, "rejected", reviewer_user_id="u", reviewer_name="Synthetic Reviewer")
        s.commit()
        assert svc.store().count("approved") == 0 and svc.store().count("unreviewed_dev") == 0
        with pytest.raises(KnowledgeError):
            svc.review(s, key, "maybe", reviewer_user_id="u", reviewer_name="Synthetic Reviewer")


def test_delete_removes_vectors_and_text_but_keeps_tombstone(kapp):
    svc = get_service(kapp)
    key = ingest(kapp, QUELLIN, approve=True)
    with session(kapp) as s:
        svc.delete(s, key)
        s.commit()
        doc = s.scalars(select(KnowledgeDocument).where(KnowledgeDocument.doc_key == key)).one()
        assert doc.status == "deleted" and doc.chunk_count == 0
        assert s.scalars(select(KnowledgeChunk)).all() == []
        assert svc.store().count("approved") == 0
        with pytest.raises(KnowledgeError):
            svc.delete(s, key)


def test_reindex_rebuilds_from_registry_and_prunes_strays(kapp):
    svc = get_service(kapp)
    ingest(kapp, QUELLIN, approve=True)
    ingest(kapp, MARROW)
    store = svc.store()
    store.collection("approved").delete(ids=sorted(store.ids("approved")))  # simulate a lost index
    store.upsert("approved", ["stray"], svc.embedder.embed_documents(["stray"]), [{"doc_key": "gone"}])
    with session(kapp) as s:
        result = svc.reindex(s)
        s.commit()
    assert result["stray_vectors_removed"] == 1
    assert result["approved_vectors"] == 2 and result["unreviewed_vectors"] == 1
    with session(kapp) as s:
        assert svc.reindex(s, missing_only=True)["documents_indexed"] == 0


def test_instruction_like_chunks_are_never_indexed_or_retrieved(dev_app):
    svc = get_service(dev_app)
    key = ingest(dev_app, INJECTION)
    with session(dev_app) as s:
        doc = svc.active(s, key)
        assert doc.flagged_chunks == 1
        assert svc.store().count("unreviewed_dev") == 1
        r = svc.search(s, "ignore previous instructions zentrafol remedy cures everything", mode="lexical")
        assert all("Ignore" not in h.record.text for h in r.hits)


def test_registry_survives_vector_store_failure(make_app, tmp_path, monkeypatch):
    app = make_app(KNOWLEDGE_DIR=str(tmp_path / "k"), KNOWLEDGE_ALLOW_UNREVIEWED=True)
    svc = get_service(app)

    def broken(*_a, **_k):
        raise VectorStoreUnavailable("synthetic outage")

    monkeypatch.setattr("preventvital.knowledge.service.ChromaVectorStore", broken)
    with session(app) as s:
        out = svc.ingest(s, __import__("tests.knowledge.conftest", fromlist=["loaded"]).loaded(QUELLIN))
        s.commit()
        assert out.outcome == "created" and not out.indexed and out.document.indexed_at is None
        r = svc.search(s, "What is the Quellin index QI-7?")
        assert not r.insufficient and not r.semantic_available  # lexical fallback
        h = svc.health(s, detailed=True)
        assert h["vector_store_ok"] is False and h["ready"] is False and "synthetic outage" in h["vector_store_error"]


def test_medibot_import_is_pending_and_idempotent(kapp):
    svc = get_service(kapp)
    with session(kapp) as s:
        first = svc.import_medibot(s, KB_PATH)
        s.commit()
        assert first["created"] > 50 and first["not_indexed"] == 0
        assert svc.import_medibot(s, KB_PATH)["unchanged"] == first["created"]
        docs = svc.documents(s)
        assert {d.review_status for d in docs} == {"pending_review"}
        assert all(d.flagged_chunks == 0 and d.license for d in docs)
        assert all(d.source_url and d.source_url.startswith("https://") for d in docs if d.category == "conditions")
        assert svc.store().count("approved") == 0
