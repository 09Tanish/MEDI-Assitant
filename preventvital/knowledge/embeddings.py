"""
Embedding backends.

* SentenceTransformerEmbedder: local Sentence Transformers model (default
  `sentence-transformers/all-MiniLM-L6-v2`), loaded lazily on first use, run on
  this server. Nothing is sent to an external service.
* HashingEmbedder: deterministic feature hashing of word and character
  n-grams. It is LEXICAL, not semantic, and exists so the test suite and
  offline/CI runs are reproducible without downloading a model. Health output
  and every answer name the backend in use, so it is never mistaken for
  semantic retrieval.

Embeddings are L2-normalised, so the vector store's cosine distance is
1 - dot product. A similarity score is a retrieval signal only: it is NOT a
measure of clinical confidence or correctness.
"""

from __future__ import annotations

import hashlib
import threading

import numpy as np


class EmbeddingUnavailable(RuntimeError):
    pass


class Embedder:
    name: str
    dimension: int

    @property
    def fingerprint(self) -> str:
        """Identifies the vector space; collections are namespaced by it so models never mix."""
        return hashlib.sha256(f"{self.name}|{self.dimension}".encode()).hexdigest()[:10]

    def embed_documents(self, texts: list[str]) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_documents([text])[0]


class HashingEmbedder(Embedder):
    def __init__(self, dimension: int = 768) -> None:
        from sklearn.feature_extraction.text import HashingVectorizer

        self.name = f"hashing-ngrams-{dimension}"
        self.dimension = dimension
        self._word = HashingVectorizer(
            n_features=dimension,
            ngram_range=(1, 2),
            alternate_sign=False,
            norm=None,
            token_pattern=r"(?u)\b\w[\w\-]*\b",
        )
        self._char = HashingVectorizer(
            n_features=dimension, analyzer="char_wb", ngram_range=(3, 5), alternate_sign=False, norm=None
        )

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        m = (self._word.transform(texts) * 0.65 + self._char.transform(texts) * 0.35).toarray()
        m = np.log1p(m)
        norms = np.linalg.norm(m, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return (m / norms).astype(np.float32)


class SentenceTransformerEmbedder(Embedder):
    def __init__(self, model_name: str, device: str = "cpu") -> None:
        self.name = model_name
        self.device = device
        self._model = None
        self._lock = threading.Lock()
        self._dimension: int | None = None

    def _load(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from sentence_transformers import SentenceTransformer
                    except ImportError as exc:
                        raise EmbeddingUnavailable(
                            "sentence-transformers is not installed (pip install -r requirements-rag.txt)"
                        ) from exc
                    try:
                        self._model = SentenceTransformer(self.name, device=self.device)
                    except Exception as exc:  # noqa: BLE001 - network/model errors become a clear status
                        raise EmbeddingUnavailable(f"embedding model '{self.name}' could not be loaded") from exc
                    getter = (
                        getattr(self._model, "get_embedding_dimension", None)
                        or self._model.get_sentence_embedding_dimension
                    )
                    self._dimension = int(getter())
        return self._model

    @property
    def dimension(self) -> int:  # type: ignore[override]
        self._load()
        return self._dimension or 0

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        model = self._load()
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        return np.asarray(
            model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False), dtype=np.float32
        )


def build_embedder(cfg: dict) -> Embedder:
    backend = cfg["KNOWLEDGE_EMBEDDING_BACKEND"]
    if backend == "hashing":
        return HashingEmbedder()
    if backend == "sentence-transformers":
        return SentenceTransformerEmbedder(cfg["KNOWLEDGE_EMBEDDING_MODEL"], cfg["KNOWLEDGE_EMBEDDING_DEVICE"])
    if backend == "onnx":  # audit package 5: the same model from the files already in the release image, without PyTorch
        from .emergency_model import DEFAULT_DIR, OnnxEmbedder
        return OnnxEmbedder(cfg.get("EMERGENCY_MODEL_DIR") or DEFAULT_DIR)
    raise ValueError(f"Unknown KNOWLEDGE_EMBEDDING_BACKEND '{backend}'")
