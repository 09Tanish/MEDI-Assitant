"""
ChromaDB vector storage.

Two logical collections, each namespaced by the embedding fingerprint:
  approved        documents a clinical reviewer approved: the only source for production answers
  unreviewed_dev  pending_review documents, for development and testing only
Rejected, superseded and deleted documents are never in either collection.

Chroma stores the embedding plus filter metadata (doc_key, organization,
category, review status). The text and provenance live in the database
registry, which is the source of truth for re-indexing.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

COLLECTIONS = ("approved", "unreviewed_dev")


class VectorStoreUnavailable(RuntimeError):
    pass


class ChromaVectorStore:
    def __init__(self, cfg: dict, fingerprint: str) -> None:
        try:
            import chromadb
            from chromadb.config import Settings
        except ImportError as exc:
            raise VectorStoreUnavailable("chromadb is not installed") from exc
        settings = Settings(anonymized_telemetry=False, allow_reset=False)
        mode = cfg["KNOWLEDGE_VECTOR_STORE"]
        try:
            if mode == "chroma-http":
                if not cfg.get("KNOWLEDGE_CHROMA_HOST"):
                    raise VectorStoreUnavailable("PREVENTVITAL_CHROMA_HOST is not set")
                self.client = chromadb.HttpClient(
                    host=cfg["KNOWLEDGE_CHROMA_HOST"], port=cfg["KNOWLEDGE_CHROMA_PORT"], settings=settings
                )
            elif mode == "chroma-persistent":
                if not cfg.get("KNOWLEDGE_DIR"):
                    raise VectorStoreUnavailable("PREVENTVITAL_KNOWLEDGE_DIR is not set")
                path = Path(cfg["KNOWLEDGE_DIR"]) / "chroma"
                path.mkdir(parents=True, exist_ok=True)
                self.client = chromadb.PersistentClient(path=str(path), settings=settings)
            else:
                raise VectorStoreUnavailable(f"Unknown KNOWLEDGE_VECTOR_STORE '{mode}'")
        except VectorStoreUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreUnavailable(f"Chroma could not be opened: {type(exc).__name__}") from exc
        self.fingerprint = fingerprint
        self._collections = {}

    def _name(self, collection: str) -> str:
        if collection not in COLLECTIONS:
            raise ValueError(collection)
        return f"pv_{collection}_{self.fingerprint}"

    def collection(self, collection: str):
        if collection not in self._collections:
            self._collections[collection] = self.client.get_or_create_collection(
                self._name(collection), metadata={"hnsw:space": "cosine"}, embedding_function=None
            )
        return self._collections[collection]

    def upsert(self, collection: str, ids: list[str], embeddings: np.ndarray, metadatas: list[dict]) -> None:
        if not ids:
            return
        self.collection(collection).upsert(ids=ids, embeddings=embeddings.tolist(), metadatas=metadatas)

    def delete_document(self, doc_key: str) -> None:
        for c in COLLECTIONS:
            self.collection(c).delete(where={"doc_key": doc_key})

    def query(
        self, collection: str, embedding: np.ndarray, n: int, where: dict | None = None
    ) -> list[tuple[str, float]]:
        col = self.collection(collection)
        count = col.count()
        if count == 0:
            return []
        res = col.query(
            query_embeddings=[embedding.tolist()], n_results=min(n, count), where=where or None, include=["distances"]
        )
        # cosine distance = 1 - cosine similarity (embeddings are normalised)
        return [(cid, 1.0 - float(d)) for cid, d in zip(res["ids"][0], res["distances"][0], strict=True)]

    def ids(self, collection: str) -> set[str]:
        col = self.collection(collection)
        return set(col.get(include=[])["ids"])

    def count(self, collection: str) -> int:
        return self.collection(collection).count()

    def heartbeat(self) -> bool:
        try:
            self.client.heartbeat()
            return True
        except Exception:  # noqa: BLE001
            return False
