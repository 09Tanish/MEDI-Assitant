"""
Knowledge registry and index operations.

The database registry (KnowledgeDocument / KnowledgeChunk) is the source of
truth; the vector index and the in-memory lexical index are derived from it and can be
rebuilt at any time with `reindex`.

Review gating
  pending_review -> indexed only in the `unreviewed_dev` collection
  approved       -> indexed only in the `approved` collection
  rejected       -> not indexed
Only `approved` content is used for production answers; config forces
KNOWLEDGE_ALLOW_UNREVIEWED off in production.

Versioning
  Re-ingesting a doc_key with identical bytes is a no-op ("unchanged").
  New bytes create version N+1; the previous version is marked superseded,
  removed from the index, and the new version starts at pending_review:
  an approval never carries over to content the reviewer has not seen.

Failure isolation
  If the vector index or the embedding model is unavailable, registry operations still
  succeed (indexed_at stays empty, health reports it) and retrieval degrades
  to lexical-only. Nothing here is imported by the anonymous MediBot chatbot.

Startup does no indexing work: everything is lazy, and `reindex` is explicit
(CLI or admin API).
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import vectorbank
from ..core.db import utcnow
from ..core.environment import is_production
from ..core.errors import ApiError
from .documents import LoadedDocument, chunk_id, chunk_sections
from .embeddings import Embedder, EmbeddingUnavailable, build_embedder
from .models import KnowledgeChunk, KnowledgeDocument, KnowledgeVector, own_library
from .eligibility import load_state as load_eligibility
from .retrieval import ChunkRecord, HybridRetriever, LexicalIndex, RetrievalResult, index_text
from .vectorstore import COLLECTIONS, DatabaseVectorStore, VectorStoreUnavailable

log = logging.getLogger(__name__)

FLAG_INSTRUCTION = "instruction_like"


class KnowledgeError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


WAIT_FOR_INDEX = 3.0     # seconds
WRITE_PORTION = 200      # passages written between two commits: the database is never locked for long


def collection_for(doc: KnowledgeDocument) -> str | None:
    if doc.status != "active":
        return None
    return {"approved": "approved", "pending_review": "unreviewed_dev"}.get(doc.review_status)


@dataclass
class IngestOutcome:
    document: KnowledgeDocument
    outcome: str  # created | new_version | unchanged
    indexed: bool
    index_error: str | None = None


def _provenance(d: KnowledgeDocument) -> dict:
    extra = d.extra or {}
    as_tuple = lambda v: tuple(str(x) for x in v) if isinstance(v, list) else ()  # noqa: E731
    return {"topics": as_tuple(extra.get("topics")), "population": as_tuple(extra.get("population")),
            "geography": as_tuple(extra.get("geography")), "publication_date": d.publication_date,
            "content_kind": extra.get("content_kind"), "audience": extra.get("audience"),
            "source_id": extra.get("source_id")}


class KnowledgeService:
    #: Only a measurement of the shared search may set this on its own instance (tools/evaluate_*.py). No setting does.
    measure_medibot_entries = False

    def __init__(self, cfg: dict, session_factory) -> None:
        self.cfg = cfg
        self._sessions = session_factory
        self._lock = threading.RLock()
        self._building = threading.RLock()
        self._embedder: Embedder | None = None
        self._store: DatabaseVectorStore | None = None
        self._store_error: str | None = None
        self._retrievers: dict[str, tuple[tuple, HybridRetriever]] = {}
        self._provider = None

    # ------------------------------------------------------------ components
    @property
    def enabled(self) -> bool:
        return bool(self.cfg.get("KNOWLEDGE_DIR"))

    @property
    def embedder(self) -> Embedder:
        if self._embedder is None:
            self._embedder = build_embedder(self.cfg)
        return self._embedder

    @property
    def provider(self):
        if self._provider is None:
            from .llm import build_provider

            self._provider = build_provider(self.cfg)
        return self._provider

    def store(self) -> DatabaseVectorStore:
        """The vector store, opened on first use. Raises VectorStoreUnavailable."""
        if self._store is not None:
            return self._store          # a question never waits for a writer (PO-06)
        with self._lock:
            if self._store is None:
                try:
                    if not self.enabled:
                        raise VectorStoreUnavailable("PREVENTVITAL_KNOWLEDGE_DIR is not set")
                    self._store = DatabaseVectorStore(self._sessions, self.embedder.fingerprint)
                    self._store_error = None
                except (VectorStoreUnavailable, EmbeddingUnavailable) as exc:
                    self._store_error = str(exc)
                    raise VectorStoreUnavailable(str(exc)) from exc
            return self._store

    def _invalidate(self) -> None:
        self._retrievers.clear()

    # ------------------------------------------------------------ queries
    @staticmethod
    def active(s: Session, doc_key: str) -> KnowledgeDocument | None:
        return s.scalars(
            select(KnowledgeDocument).where(KnowledgeDocument.doc_key == doc_key, KnowledgeDocument.status == "active")
        ).first()

    @staticmethod
    def documents(s: Session, *, review_status: str | None = None, include_inactive: bool = False):
        q = select(KnowledgeDocument).order_by(KnowledgeDocument.doc_key, KnowledgeDocument.version)
        if not include_inactive:
            q = q.where(KnowledgeDocument.status == "active")
        if review_status:
            q = q.where(KnowledgeDocument.review_status == review_status)
        return s.scalars(q).all()

    # ------------------------------------------------------------ indexing
    @staticmethod
    def _metadata(doc: KnowledgeDocument) -> dict:
        return {"doc_key": doc.doc_key, "organization": doc.organization, "category": doc.category or ""}

    @staticmethod
    def texts_of(title: str, chunks) -> dict[str, str]:
        """{checksum: text} of what the model reads for a document's usable chunks."""
        texts = (index_text(title, c.section, c.text) for c in chunks if FLAG_INSTRUCTION not in (c.flags or []))
        return {vectorbank.key(t): t for t in texts}

    def stored_vectors(self, s: Session, doc: KnowledgeDocument) -> dict[str, np.ndarray]:
        """{checksum: vector} of what the index already holds for this document, for the model in use."""
        by_id = {c.id: vectorbank.key(index_text(doc.title, c.section, c.text)) for c in doc.chunks}
        rows = s.execute(select(KnowledgeVector.chunk_id, KnowledgeVector.vector).where(
            KnowledgeVector.space == self.embedder.fingerprint, KnowledgeVector.doc_key == doc.doc_key)).all()
        return {by_id[i]: np.frombuffer(v, dtype="<f4") for i, v in rows if i in by_id}

    def is_indexed(self, s: Session, doc: KnowledgeDocument) -> bool:
        collection = collection_for(doc)
        if collection is None:
            return True
        usable = {c.id for c in doc.chunks if FLAG_INSTRUCTION not in (c.flags or [])}
        held = set(s.scalars(select(KnowledgeVector.chunk_id).where(
            KnowledgeVector.space == self.embedder.fingerprint, KnowledgeVector.collection == collection,
            KnowledgeVector.doc_key == doc.doc_key)))
        return doc.indexed_at is not None and usable <= held

    def _embed(self, texts: list[str], known: dict[str, np.ndarray] | None) -> np.ndarray:
        """Vectors calculated before the transaction are used; what they lack is calculated now."""
        if not known:
            return self.embedder.embed_documents(texts)
        keys = [vectorbank.key(t) for t in texts]
        lack = [t for k, t in zip(keys, texts, strict=True) if k not in known]
        new = iter(self.embedder.embed_documents(lack)) if lack else iter(())
        return np.stack([known[k] if k in known else next(new) for k in keys])

    def _index_document(self, s: Session, doc: KnowledgeDocument,
                        vectors: dict[str, np.ndarray] | None = None) -> tuple[bool, str | None]:
        """Put a document's usable chunks into its collection. Returns (indexed, error)."""
        collection = collection_for(doc)
        try:
            store = self.store()
            store.delete_document(doc.doc_key, s)
            if collection is None:
                doc.indexed_at = None
                return True, None
            chunks = [c for c in doc.chunks if FLAG_INSTRUCTION not in (c.flags or [])]
            if chunks:
                matrix = self._embed([index_text(doc.title, c.section, c.text) for c in chunks], vectors)
                store.upsert(collection, [c.id for c in chunks], matrix, [self._metadata(doc) for _ in chunks], s)
            doc.embedding_model = self.embedder.name
            doc.indexed_at = utcnow()
            return True, None
        except (VectorStoreUnavailable, EmbeddingUnavailable) as exc:
            doc.indexed_at = None
            log.warning("Knowledge index unavailable; %s kept in registry only", doc.doc_key)
            return False, str(exc)
        finally:
            self._invalidate()

    def index_again(self, s: Session, doc: KnowledgeDocument, vectors: dict[str, np.ndarray] | None = None):
        with self._lock:
            return self._index_document(s, doc, vectors)

    def drafts(self, loaded: LoadedDocument):
        return chunk_sections(loaded.sections, self.cfg["KNOWLEDGE_CHUNK_TARGET_CHARS"],
                              self.cfg["KNOWLEDGE_CHUNK_MAX_CHARS"])

    def ingest(self, s: Session, loaded: LoadedDocument, *, actor_user_id: str | None = None,
               vectors: dict[str, np.ndarray] | None = None) -> IngestOutcome:
        key = loaded.metadata.key()
        meta = loaded.metadata
        with self._lock:
            current = self.active(s, key)
            if current is not None and current.checksum == loaded.checksum:
                return IngestOutcome(current, "unchanged", current.indexed_at is not None)
            last = s.scalar(select(func.max(KnowledgeDocument.version)).where(KnowledgeDocument.doc_key == key)) or 0
            outcome = "created" if last == 0 else "new_version"
            if current is not None:
                current.status = "superseded"
            drafts = self.drafts(loaded)
            doc = KnowledgeDocument(
                doc_key=key,
                version=last + 1,
                status="active",
                title=meta.title,
                organization=meta.organization,
                source_url=meta.source_url,
                publication_date=meta.publication_date,
                guideline_version=meta.guideline_version,
                license=meta.license,
                category=meta.category,
                language=meta.language,
                file_format=loaded.file_format,
                file_name=loaded.file_name,
                checksum=loaded.checksum,
                extra=meta.extra or None,
                ingested_by=actor_user_id,
                review_status="pending_review",
                chunk_count=len(drafts),
                flagged_chunks=sum(1 for d in drafts if d.flags),
            )
            doc.chunks = [
                KnowledgeChunk(
                    id=chunk_id(key, doc.version, d.seq, d.text_sha),
                    seq=d.seq,
                    page=d.page,
                    section=d.section,
                    text=d.text,
                    text_sha=d.text_sha,
                    flags=d.flags or None,
                )
                for d in drafts
            ]
            s.add(doc)
            s.flush()
            indexed, err = self._index_document(s, doc, vectors)
            return IngestOutcome(doc, outcome, indexed, err)

    def review(
        self,
        s: Session,
        doc_key: str,
        decision: str,
        *,
        reviewer_user_id: str,
        reviewer_name: str,
        note: str | None = None,
        version: int | None = None,
    ) -> tuple[KnowledgeDocument, bool, str | None]:
        if decision not in ("approved", "rejected", "pending_review"):
            raise KnowledgeError("invalid_decision", "Decision must be approved, rejected or pending_review.")
        with self._lock:
            doc = self.active(s, doc_key)
            if doc is None:
                raise KnowledgeError("not_found", "Not found.", 404)
            if version is not None and version != doc.version:
                # The reviewer must have reviewed the version that is live now.
                raise KnowledgeError("version_mismatch", "The document has a newer version; review it first.", 409)
            if decision == "approved":
                from ..assurance import dual_review
                from .content_policy import require_dual
                require_dual(doc, self.cfg)     # production: never on the word of one person (RB-2)
                reviewer_name = dual_review.publisher_name(s, self.cfg, reviewer_user_id, "document", reviewer_name)
            doc.review_status = decision
            doc.reviewer_user_id = reviewer_user_id
            doc.reviewer_name = reviewer_name
            doc.reviewed_at = utcnow()
            doc.review_note = note
            indexed, err = self._index_document(s, doc)
            return doc, indexed, err

    def delete(self, s: Session, doc_key: str) -> KnowledgeDocument:
        """Remove a document from every index and drop its chunk text. The registry row stays as a tombstone."""
        with self._lock:
            doc = self.active(s, doc_key)
            if doc is None:
                raise KnowledgeError("not_found", "Not found.", 404)
            doc.status = "deleted"
            try:
                self.store().delete_document(doc_key, s)
            except VectorStoreUnavailable:
                pass  # no store, so nothing indexed; reindex also prunes stray ids
            for old in s.scalars(select(KnowledgeDocument).where(KnowledgeDocument.doc_key == doc_key)).all():
                old.chunks.clear()
                old.chunk_count = 0
                old.indexed_at = None
                if old.status == "superseded":
                    old.status = "deleted"
            self._invalidate()
            return doc

    def reindex(self, s: Session, *, missing_only: bool = False, vectors: dict[str, np.ndarray] | None = None,
                progress: vectorbank.Progress | None = None) -> dict:
        """Rebuild the vector index from the registry. Raises VectorStoreUnavailable.

        AI-03: vectors are calculated before anything is written, and what is written is committed in portions, so the
        caller's transaction is committed by this call. `vectors`: from a checked vector file (vectorbank.read).
        """
        store = self.store()
        s.commit()
        docs = self.documents(s)
        expected: dict[str, set[str]] = {c: set() for c in COLLECTIONS}
        for doc in docs:
            col = collection_for(doc)
            if col:
                expected[col].update(c.id for c in doc.chunks if FLAG_INSTRUCTION not in (c.flags or []))
        todo = [d for d in docs if (collection_for(d) or d.indexed_at)
                and not (missing_only and collection_for(d) and self.is_indexed(s, d))]
        texts: dict[str, str] = {}
        for doc in todo:
            if collection_for(doc):
                texts.update(self.texts_of(doc.title, doc.chunks))
        s.commit()
        have = dict(vectors or {})
        cache = vectorbank.Cache(self.cfg["KNOWLEDGE_DIR"], vectorbank.Model(self.embedder))
        try:
            have.update({k: v for k, v in cache.load().items() if k not in have})
            vectorbank.fill(self.embedder, texts, have, cache=cache, progress=progress)
        except EmbeddingUnavailable:
            log.warning("Knowledge index: the model is not available")
        done = written = 0
        for n, doc in enumerate(todo, start=1):
            with self._lock:
                self._index_document(s, doc, have)
                done += 1
                written += doc.chunk_count
                if written >= WRITE_PORTION or n == len(todo):
                    s.commit()
                    written = 0
                    if progress:
                        progress("documents", n, len(todo))
        with self._lock:
            stray = 0
            for c in COLLECTIONS:
                extra = sorted(store.ids(c, s) - expected[c])
                if extra:
                    store.delete_ids(c, extra, s)
                    stray += len(extra)
            self._invalidate()
            out = {
                "documents_indexed": done,
                "stray_vectors_removed": stray,
                "approved_vectors": store.count("approved", s),
                "unreviewed_vectors": store.count("unreviewed_dev", s),
            }
            s.commit()
        cache.clear()
        return out

    def rollback(self, s: Session, doc_key: str, to_version: int) -> KnowledgeDocument:
        """Phase 18: make an earlier, superseded version active again (e.g. a new upstream version was wrong).

        The restored version keeps its own chunks but returns to pending_review: a rollback is a content change for
        the live index, so an earlier approval is not reinstated without a clinician re-reviewing it.
        """
        with self._lock:
            target = s.scalars(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.doc_key == doc_key, KnowledgeDocument.version == to_version
                )
            ).first()
            if target is None:
                raise KnowledgeError("not_found", "That version does not exist.", 404)
            if target.status != "superseded" or not target.chunks:
                raise KnowledgeError("not_restorable", "Only a superseded version with its text can be restored.", 409)
            current = self.active(s, doc_key)
            if current is not None:
                current.status = "superseded"
                current.indexed_at = None
            target.status = "active"
            target.review_status = "pending_review"
            target.reviewer_user_id = target.reviewer_name = target.reviewed_at = target.review_note = None
            s.flush()
            self._index_document(s, target)
            return target

    def retire_sources(self, s: Session, source_ids: set[str]) -> list[str]:
        """Phase 18: tombstone active registry documents whose corpus source was retired (lifecycle/retired.json)."""
        done = []
        for doc in self.documents(s):
            if (doc.extra or {}).get("source_id") in source_ids:
                self.delete(s, doc.doc_key)
                done.append(doc.doc_key)
        return done

    def import_medibot(self, s: Session, path: str | Path, *, actor_user_id: str | None = None) -> dict:
        from .importers import medibot_documents

        counts = {"created": 0, "new_version": 0, "unchanged": 0, "not_indexed": 0}
        for loaded in medibot_documents(path):
            out = self.ingest(s, loaded, actor_user_id=actor_user_id)
            counts[out.outcome] += 1
            counts["not_indexed"] += 0 if out.indexed else 1
        return counts

    # ------------------------------------------------------------ retrieval
    def _signature(self, s: Session, review_status: str) -> tuple:
        row = s.execute(
            select(
                func.count(KnowledgeDocument.id),
                func.max(KnowledgeDocument.indexed_at),
                func.max(KnowledgeDocument.reviewed_at),
                func.max(KnowledgeDocument.ingested_at),
                func.sum(KnowledgeDocument.chunk_count),
            ).where(KnowledgeDocument.status == "active", KnowledgeDocument.review_status == review_status)
        ).one()
        # Phase 18B: a change to retirement, quarantine, guideline status or classification invalidates the cache
        return tuple(str(v) for v in row) + (load_eligibility().signature,) + (
            (self._released(s),) if review_status == "approved" else ())

    def _released(self, s: Session) -> frozenset[str] | None:
        """Ids of the approved documents that may be used now; None = no limit (development, testing)."""
        from . import content_policy
        if not content_policy.enforced(self.cfg):
            return None
        docs = s.scalars(select(KnowledgeDocument).where(KnowledgeDocument.status == "active",
                                                         KnowledgeDocument.review_status == "approved"))
        return frozenset(d.id for d in content_policy.released_documents(s, self.cfg, docs))

    def _records(self, s: Session, review_status: str) -> list[ChunkRecord]:
        released = self._released(s) if review_status == "approved" else None
        q = (
            select(KnowledgeChunk, KnowledgeDocument)
            .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
            .where(KnowledgeDocument.status == "active", KnowledgeDocument.review_status == review_status)
            .order_by(KnowledgeDocument.doc_key, KnowledgeChunk.seq)
        )
        if is_production(self.cfg) or not self.measure_medibot_entries:
            q = q.where(own_library())      # F11: the other application's entries are neither found nor cited
        rows = s.execute(q).all()
        out = []
        state = load_eligibility()
        for c, d in rows:
            if FLAG_INSTRUCTION in (c.flags or []):
                continue
            if released is not None and d.id not in released:
                continue  # production: capability gate, complete and current approval (knowledge.content_policy)
            if not state.eligible((d.extra or {}).get("source_id")):
                continue  # Phase 18B: retired, quarantined, withdrawn/superseded guideline, or no permitted use
            out.append(
                ChunkRecord(
                    c.id,
                    d.id,
                    d.doc_key,
                    d.version,
                    d.title,
                    d.organization,
                    d.source_url,
                    d.category,
                    d.review_status,
                    c.page,
                    c.section,
                    c.text,
                    c.text_sha,
                    list(c.flags or []),
                    **_provenance(d),
                    evidence_type=state.evidence_types.get((d.extra or {}).get("source_id") or ""),
                )
            )
        return out

    def retriever(self, s: Session, collection: str) -> HybridRetriever:
        review_status = "approved" if collection == "approved" else "pending_review"
        sig = self._signature(s, review_status)
        cached = self._retrievers.get(collection)
        if cached and cached[0] == sig:
            return cached[1]
        # One request makes the new index. The others do not wait for it with every thread of the server: an emergency
        # message must always find a free one (audit package 6).
        if not self._building.acquire(timeout=WAIT_FOR_INDEX):
            raise ApiError(503, "knowledge_loading", "The knowledge search is being prepared. Please try again in a minute.",
                           headers={"Retry-After": "30"})
        try:
            cached = self._retrievers.get(collection)
            if cached and cached[0] == sig:
                return cached[1]
            records = self._records(s, review_status)
            try:
                store: Any = self.store()
            except VectorStoreUnavailable:
                store = _UnavailableStore(self._store_error)
            r = HybridRetriever(
                records=records,
                lexical=LexicalIndex(records, self.cfg.get("KNOWLEDGE_DIR")),
                embedder=self.embedder,
                store=store,
                collection=collection,
                cfg=self.cfg,
            )
            self._retrievers[collection] = (sig, r)
            return r
        finally:
            self._building.release()

    def warm(self) -> None:
        """Load what the first question would load. Called before a new process takes visitors (deploy/gunicorn.conf.py)."""
        if not self.enabled:
            return
        with self._sessions() as s:
            for collection in self.collections():
                self.retriever(s, collection).search("health")

    def collections(self, allow_unreviewed: bool | None = None) -> list[str]:
        """Approved sources first; unreviewed ones only where development allows them, never in production."""
        if allow_unreviewed is None:
            allow_unreviewed = self.cfg["KNOWLEDGE_ALLOW_UNREVIEWED"]
        return ["approved", "unreviewed_dev"] if allow_unreviewed and self.cfg["ENV_NAME"] != "production" else ["approved"]

    @staticmethod
    def audience_filter(filters: dict | None, audience: str = "patient") -> dict | None:
        if audience not in ("patient", "clinician"):
            raise ValueError("audience must be patient or clinician")
        return {**(filters or {}), "exclude_audience": "clinician"} if audience == "patient" else filters

    def search(
        self,
        s: Session,
        query: str,
        *,
        mode: str = "hybrid",
        top_k: int | None = None,
        filters: dict | None = None,
        allow_unreviewed: bool | None = None,
        audience: str = "patient",
    ) -> RetrievalResult:
        """Approved collection first; the unreviewed development collection only if allowed and needed.

        Phase 18: retrieval is patient-facing by default, so sources marked for a clinician audience (treatment
        workflows that name medicines and doses) are excluded unless a caller asks for `audience="clinician"`.
        """
        filters = self.audience_filter(filters, audience)
        allow_unreviewed = "unreviewed_dev" in self.collections(allow_unreviewed)
        result = self.retriever(s, "approved").search(query, mode=mode, top_k=top_k, filters=filters)
        if result.insufficient and allow_unreviewed:
            dev = self.retriever(s, "unreviewed_dev").search(query, mode=mode, top_k=top_k, filters=filters)
            merged = result.notes + dev.notes + ["no approved evidence; development-only unreviewed collection used"]
            dev.notes = list(dict.fromkeys(merged))  # same note from both collections shown once
            return dev
        return result

    def source_status(self, s: Session) -> dict:
        """What general answers on this server can quote (PO-07). Production never uses unreviewed sources."""
        approved = s.execute(select(func.count(KnowledgeDocument.id)).where(
            KnowledgeDocument.status == "active", KnowledgeDocument.review_status == "approved")).scalar_one()
        return {"unreviewed_allowed": bool(self.cfg["KNOWLEDGE_ALLOW_UNREVIEWED"]) and self.cfg["ENV_NAME"] != "production",
                "approved": int(approved)}

    # ------------------------------------------------------------ health
    def health(self, s: Session, *, detailed: bool = False) -> dict:
        counts = dict(
            s.execute(
                select(KnowledgeDocument.review_status, func.count(KnowledgeDocument.id))
                .where(KnowledgeDocument.status == "active")
                .group_by(KnowledgeDocument.review_status)
            ).all()
        )
        out = {
            "enabled": self.enabled,
            "embedding_backend": self.cfg["KNOWLEDGE_EMBEDDING_BACKEND"],
            "embedding_model": self.embedder.name,
            "semantic_model": self.cfg["KNOWLEDGE_EMBEDDING_BACKEND"] != "hashing",
            "vector_store": self.cfg["KNOWLEDGE_VECTOR_STORE"],
            "documents": {k: int(counts.get(k, 0)) for k in ("approved", "pending_review", "rejected")},
            "unreviewed_allowed": bool(self.cfg["KNOWLEDGE_ALLOW_UNREVIEWED"]) and self.cfg["ENV_NAME"] != "production",
            "llm_provider": self.cfg["KNOWLEDGE_LLM_PROVIDER"],
        }
        try:
            store = self.store()
            vec = {c: store.count(c, s) for c in COLLECTIONS}
            out["vector_store_ok"] = store.heartbeat(s)
            out["vectors"] = vec
            usable = s.execute(
                select(func.count(KnowledgeChunk.id))
                .join(KnowledgeDocument)
                .where(KnowledgeDocument.status == "active", KnowledgeDocument.review_status == "approved")
            ).scalar_one()
            out["approved_index_in_sync"] = vec["approved"] == usable - self._flagged(s, "approved")
        except VectorStoreUnavailable as exc:
            out["vector_store_ok"] = False
            if detailed:
                out["vector_store_error"] = str(exc)
        released = self._released(s)
        out["ready"] = bool(out["vector_store_ok"]) and (
            (out["documents"]["approved"] > 0 if released is None else bool(released)) or out["unreviewed_allowed"] and out["documents"]["pending_review"] > 0
        )
        return out

    @staticmethod
    def _flagged(s: Session, review_status: str) -> int:
        return int(
            s.execute(
                select(func.coalesce(func.sum(KnowledgeDocument.flagged_chunks), 0)).where(
                    KnowledgeDocument.status == "active", KnowledgeDocument.review_status == review_status
                )
            ).scalar_one()
        )


class _UnavailableStore:
    """Stand-in that makes semantic retrieval fail cleanly so retrieval falls back to lexical."""

    def __init__(self, reason: str | None) -> None:
        self.reason = reason or "vector store unavailable"

    def query(self, *_a, **_k):
        raise VectorStoreUnavailable(self.reason)


def get_service(app=None) -> KnowledgeService:
    from flask import current_app

    app = app or current_app
    svc = app.extensions.get("preventvital_knowledge")
    if svc is None:
        ext = app.extensions["preventvital"]
        # two first questions at the same moment must get the same service, and so the same locks (PO-06)
        svc = app.extensions.setdefault("preventvital_knowledge", KnowledgeService(ext.cfg, ext.db.session_factory))
    return svc
