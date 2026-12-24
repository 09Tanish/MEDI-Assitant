"""
Vector index in the application's own database (audit package 6; replaces ChromaDB, AUD-06-007 and AUD-07-001).

Two logical collections, each kept apart by the embedding fingerprint:
  approved        documents a clinical reviewer approved: the only source for production answers
  unreviewed_dev  pending_review documents, for development and testing only
Rejected, superseded and deleted documents are never in either collection.

A row holds the embedding plus filter fields (doc_key, organization, category). Text and provenance live in the
registry, which is the source of truth for re-indexing. Writes join the caller's transaction, so a document and its
vectors are committed or rolled back together, and every application instance sees the same index.

Search is exact: the vectors of a collection are held in memory (about 1.5 KB each) and compared with one matrix
product. The copy in memory is replaced when the rows change.
"""

from __future__ import annotations

import threading
import time

import numpy as np
from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .models import KnowledgeVector

COLLECTIONS = ("approved", "unreviewed_dev")
FILTERS = ("doc_key", "organization", "category")


class VectorStoreUnavailable(RuntimeError):
    pass


class DatabaseVectorStore:
    def __init__(self, session_factory, fingerprint: str) -> None:
        self._sessions = session_factory
        self.fingerprint = fingerprint
        self._lock = threading.Lock()
        self._loaded: dict[str, tuple[tuple, list[str], np.ndarray, list[tuple]]] = {}

    def _in(self, collection: str):
        if collection not in COLLECTIONS:
            raise ValueError(collection)
        return KnowledgeVector.space == self.fingerprint, KnowledgeVector.collection == collection

    def _run(self, s: Session | None, work):
        """`work` in the caller's transaction, or in a short one of its own."""
        try:
            if s is not None:
                return work(s)
            with self._sessions() as own:
                out = work(own)
                own.commit()
                return out
        except SQLAlchemyError as exc:
            raise VectorStoreUnavailable(f"The vector index could not be used: {type(exc).__name__}") from exc

    # ------------------------------------------------------------ writes
    def upsert(self, collection: str, ids: list[str], embeddings: np.ndarray, metadatas: list[dict],
               s: Session | None = None) -> None:
        if not ids:
            return
        self._in(collection)
        stamp = time.time_ns()
        rows = [{"space": self.fingerprint, "collection": collection, "chunk_id": i, "stamp": stamp + n,
                 "vector": np.asarray(v, dtype="<f4").tobytes(), **{k: m.get(k) or "" for k in FILTERS}}
                for n, (i, v, m) in enumerate(zip(ids, embeddings, metadatas, strict=True))]

        def work(s: Session) -> None:
            self._delete_ids(s, collection, ids)
            s.execute(insert(KnowledgeVector), rows)
        self._run(s, work)

    def _delete_ids(self, s: Session, collection: str, ids: list[str]) -> None:
        for i in range(0, len(ids), 500):
            s.execute(delete(KnowledgeVector).where(*self._in(collection), KnowledgeVector.chunk_id.in_(ids[i:i + 500]))
                      .execution_options(synchronize_session=False))

    def delete_ids(self, collection: str, ids: list[str], s: Session | None = None) -> None:
        self._run(s, lambda s: self._delete_ids(s, collection, ids))

    def delete_document(self, doc_key: str, s: Session | None = None) -> None:
        self._run(s, lambda s: s.execute(
            delete(KnowledgeVector).where(KnowledgeVector.space == self.fingerprint, KnowledgeVector.doc_key == doc_key)
            .execution_options(synchronize_session=False)))

    def drop_other_spaces(self, s: Session | None = None) -> int:
        """Vectors of an embedding model that is no longer used."""
        return self._run(s, lambda s: s.execute(
            delete(KnowledgeVector).where(KnowledgeVector.space != self.fingerprint)
            .execution_options(synchronize_session=False)).rowcount)

    # ------------------------------------------------------------ reads
    def _matrix(self, s: Session, collection: str) -> tuple[list[str], np.ndarray, list[tuple]]:
        where = self._in(collection)
        # Answered from the index ix_knowledge_vectors_stamp alone: no vector is read.
        stamp = tuple(s.execute(select(func.count(), func.max(KnowledgeVector.stamp), func.min(KnowledgeVector.stamp))
                                .where(*where)).one())
        with self._lock:
            held = self._loaded.get(collection)
            if held is None or held[0] != stamp:
                rows = s.execute(select(KnowledgeVector.chunk_id, KnowledgeVector.vector,
                                        *(getattr(KnowledgeVector, k) for k in FILTERS))
                                 .where(*where).order_by(KnowledgeVector.chunk_id)).all()
                matrix = np.frombuffer(b"".join(r[1] for r in rows), dtype="<f4").reshape(len(rows), -1) if rows \
                    else np.zeros((0, 0), dtype="<f4")
                held = (stamp, [r[0] for r in rows], matrix, [tuple(r[2:]) for r in rows])
                self._loaded[collection] = held
            return held[1], held[2], held[3]

    def query(self, collection: str, embedding: np.ndarray, n: int, where: dict | None = None,
              s: Session | None = None) -> list[tuple[str, float]]:
        """The `n` nearest chunks with their cosine similarity (embeddings are normalised). `where`: equal fields."""
        ids, matrix, fields = self._run(s, lambda s: self._matrix(s, collection))
        if not ids or n < 1:
            return []
        scores = matrix @ np.asarray(embedding, dtype="<f4")
        for key, value in (where or {}).items():
            pos = FILTERS.index(key)
            scores = np.where([f[pos] == value for f in fields], scores, -np.inf)
        n = min(n, len(ids))
        top = np.argpartition(-scores, n - 1)[:n]
        top = top[np.lexsort((top, -scores[top]))]
        return [(ids[i], float(scores[i])) for i in top if np.isfinite(scores[i])]

    def ids(self, collection: str, s: Session | None = None) -> set[str]:
        return self._run(s, lambda s: set(s.scalars(select(KnowledgeVector.chunk_id).where(*self._in(collection)))))

    def count(self, collection: str, s: Session | None = None) -> int:
        return self._run(s, lambda s: int(s.scalar(select(func.count()).select_from(KnowledgeVector)
                                                   .where(*self._in(collection)))))

    def heartbeat(self, s: Session | None = None) -> bool:
        try:
            self._run(s, lambda s: s.execute(text("SELECT 1")))
            return True
        except VectorStoreUnavailable:
            return False
