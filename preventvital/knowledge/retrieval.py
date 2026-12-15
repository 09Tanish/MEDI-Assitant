"""
Hybrid retrieval: lexical TF-IDF + semantic vectors, fused with reciprocal rank fusion.

* Lexical: the same design as MediBot's existing retriever (chatbot/knowledge_retriever.py):
  word (1-2 gram) and character (3-5 gram) TF-IDF, weighted 0.65 / 0.35, cosine
  similarity, but over chunks and without lemmatisation, so exact terms and
  abbreviations (HbA1c, LDL, 25-OH, ORS) are matched as written (case-folded).
* Semantic: the configured embedder + Chroma.
* Fusion: reciprocal rank fusion (k = KNOWLEDGE_RRF_K) over the two ranked lists.
  Raw scores are also reported, min-max normalised per list.
* Evidence gate: a chunk is usable evidence only if (a) its lexical score reaches
  the floor, it shares at least one word with the question and it covers enough of
  the question's IDF-weighted content terms, or (b) its semantic similarity reaches
  the semantic floor. If nothing passes, the
  result is `insufficient` and the answer step abstains. These floors are
  retrieval-quality thresholds, NOT clinical confidence.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

MODES = ("hybrid", "lexical", "semantic")
TOKEN_PATTERN = r"(?u)\b\w[\w\-]*\w\b|\b\w\b"
_QUESTION_WORDS = {
    "what",
    "which",
    "who",
    "whom",
    "when",
    "where",
    "why",
    "how",
    "does",
    "do",
    "is",
    "are",
    "can",
    "should",
    "could",
    "would",
    "will",
    "tell",
    "explain",
    "mean",
    "means",
    "meaning",
    "about",
    "know",
    "please",
    "need",
    "much",
    "many",
    "get",
    "people",
    "someone",
    "person",
    "use",
    "used",
}


def _stem(term: str) -> str:
    return term[:5]


def content_terms(text: str) -> list[str]:
    toks = re.findall(TOKEN_PATTERN, text.lower())
    return [t for t in toks if len(t) > 2 and t not in ENGLISH_STOP_WORDS and t not in _QUESTION_WORDS]


@dataclass
class ChunkRecord:
    chunk_id: str
    document_id: str
    doc_key: str
    version: int
    title: str
    organization: str
    source_url: str | None
    category: str | None
    review_status: str
    page: int | None
    section: str | None
    text: str
    text_sha: str
    flags: list[str]

    @property
    def index_text(self) -> str:
        return f"{self.title}. {self.section or ''}. {self.text}"


class LexicalIndex:
    def __init__(self, records: list[ChunkRecord]) -> None:
        self.records = records
        self._word = self._char = None
        if records:
            texts = [r.index_text for r in records]
            self._word = TfidfVectorizer(
                ngram_range=(1, 2), sublinear_tf=True, token_pattern=TOKEN_PATTERN, stop_words="english", lowercase=True
            )
            self._char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, lowercase=True)
            self._wm = self._word.fit_transform(texts)
            self._cm = self._char.fit_transform(texts)
            vocab = self._word.vocabulary_
            self._idf = {term: float(self._word.idf_[i]) for term, i in vocab.items() if " " not in term}
            self._max_idf = float(self._word.idf_.max())
            self._stems = [{_stem(t) for t in content_terms(x)} for x in texts]

    def coverage(self, query: str, index: int) -> float:
        """IDF-weighted share of the question's content terms found in a chunk (prefix-stemmed).

        Terms the corpus has never seen weigh the most, so a question about something the
        sources do not mention (e.g. a test name absent from the corpus) cannot pass on
        generic words alone.
        """
        terms = set(content_terms(query))
        if not terms or not self.records:
            return 0.0
        weights = {t: self._idf.get(t, self._max_idf + 1.0) for t in terms}
        found = sum(w for t, w in weights.items() if _stem(t) in self._stems[index])
        return found / sum(weights.values())

    def scores(self, query: str) -> tuple[np.ndarray, np.ndarray]:
        """(combined score, word-level score). Character n-grams alone never make a chunk evidence."""
        if not self.records:
            return np.zeros(0), np.zeros(0)
        try:
            w = cosine_similarity(self._word.transform([query]), self._wm)[0]
        except ValueError:
            w = np.zeros(len(self.records))
        c = cosine_similarity(self._char.transform([query]), self._cm)[0]
        return 0.65 * w + 0.35 * c, w


@dataclass
class Hit:
    record: ChunkRecord
    lexical: float | None = None
    lexical_word: float = 0.0
    coverage: float = 0.0
    semantic: float | None = None
    lexical_rank: int | None = None
    semantic_rank: int | None = None
    fused: float = 0.0
    lexical_norm: float | None = None
    semantic_norm: float | None = None

    def passes(self, min_lexical: float, min_semantic: float, min_coverage: float = 0.0) -> bool:
        lexical_ok = (self.lexical or 0) >= min_lexical and self.lexical_word > 0 and self.coverage >= min_coverage
        return lexical_ok or (self.semantic or 0) >= min_semantic


@dataclass
class RetrievalResult:
    query: str
    mode: str
    collection: str
    hits: list[Hit] = field(default_factory=list)  # evidence that passed the gate, best first
    candidates: int = 0
    insufficient: bool = True
    semantic_available: bool = True
    latency_ms: float = 0.0
    notes: list[str] = field(default_factory=list)


def _minmax(values: dict[str, float]) -> dict[str, float]:
    if not values:
        return {}
    lo, hi = min(values.values()), max(values.values())
    return {k: (v - lo) / (hi - lo) if hi > lo else 1.0 for k, v in values.items()}


def _matches(r: ChunkRecord, filters: dict | None) -> bool:
    if not filters:
        return True
    return all(getattr(r, k) == v for k, v in filters.items() if v is not None)


class HybridRetriever:
    def __init__(
        self, *, records: list[ChunkRecord], lexical: LexicalIndex, embedder, store, collection: str, cfg: dict
    ) -> None:
        self.records = {r.chunk_id: r for r in records}
        self.lexical = lexical
        self.embedder = embedder
        self.store = store
        self.collection = collection
        self.cfg = cfg

    def _lexical(self, query: str, filters: dict | None, n: int) -> list[tuple[str, float, float, float]]:
        scores, word = self.lexical.scores(query)
        order = np.argsort(-scores, kind="stable")
        out = []
        for i in order:
            r = self.lexical.records[i]
            if scores[i] <= 0 or not _matches(r, filters):
                continue
            out.append((r.chunk_id, float(scores[i]), float(word[i]), self.lexical.coverage(query, i)))
            if len(out) >= n:
                break
        return out

    def _semantic(self, query: str, filters: dict | None, n: int) -> list[tuple[str, float]]:
        where = None
        if filters:
            clauses = [
                {k: v} for k, v in filters.items() if v is not None and k in ("doc_key", "organization", "category")
            ]
            where = clauses[0] if len(clauses) == 1 else ({"$and": clauses} if clauses else None)
        vec = self.embedder.embed_query(query)
        return [(cid, s) for cid, s in self.store.query(self.collection, vec, n, where) if cid in self.records]

    def search(
        self,
        query: str,
        *,
        mode: str = "hybrid",
        top_k: int | None = None,
        filters: dict | None = None,
        gate: bool = True,
    ) -> RetrievalResult:
        """`gate=False` returns the raw fused ranking (used by the evaluation to measure ranking separately)."""
        if mode not in MODES:
            raise ValueError(mode)
        t0 = time.perf_counter()
        cfg = self.cfg
        top_k = top_k or cfg["KNOWLEDGE_TOP_K"]
        n = cfg["KNOWLEDGE_CANDIDATES"]
        result = RetrievalResult(query, mode, self.collection)
        lex = self._lexical(query, filters, n) if mode in ("hybrid", "lexical") else []
        sem: list[tuple[str, float]] = []
        if mode in ("hybrid", "semantic"):
            try:
                sem = self._semantic(query, filters, n)
            except Exception as exc:  # noqa: BLE001 - degrade to lexical rather than fail the request
                result.semantic_available = False
                result.notes.append(f"semantic retrieval unavailable ({type(exc).__name__}); lexical only")
                if mode == "semantic":
                    result.latency_ms = (time.perf_counter() - t0) * 1000
                    return result
        hits: dict[str, Hit] = {}
        k = cfg["KNOWLEDGE_RRF_K"]
        for rank, (cid, s, w, cov) in enumerate(lex, start=1):
            h = hits.setdefault(cid, Hit(self.records[cid]))
            h.lexical, h.lexical_word, h.coverage, h.lexical_rank = s, w, cov, rank
            h.fused += 1.0 / (k + rank)
        for rank, (cid, s) in enumerate(sem, start=1):
            h = hits.setdefault(cid, Hit(self.records[cid]))
            h.semantic, h.semantic_rank = s, rank
            h.fused += 1.0 / (k + rank)
        lex_norm = _minmax({cid: s for cid, s, _w, _c in lex})
        sem_norm = _minmax({cid: s for cid, s in sem})
        for cid, h in hits.items():
            h.lexical_norm, h.semantic_norm = lex_norm.get(cid), sem_norm.get(cid)
        ranked = sorted(hits.values(), key=lambda h: (-h.fused, h.record.chunk_id))
        result.candidates = len(ranked)

        min_lex, min_sem = cfg["KNOWLEDGE_MIN_LEXICAL_SCORE"], cfg["KNOWLEDGE_MIN_SEMANTIC_SCORE"]
        min_cov = cfg.get("KNOWLEDGE_MIN_TERM_COVERAGE", 0.0)
        seen_text, per_doc, chosen = set(), {}, []
        for h in ranked:
            r = h.record
            if r.text_sha in seen_text:  # duplicate text (e.g. repeated boilerplate)
                continue
            if per_doc.get(r.doc_key, 0) >= cfg["KNOWLEDGE_MAX_CHUNKS_PER_DOC"]:
                continue
            if gate and not h.passes(min_lex, min_sem, min_cov):
                continue
            seen_text.add(r.text_sha)
            per_doc[r.doc_key] = per_doc.get(r.doc_key, 0) + 1
            chosen.append(h)
            if len(chosen) >= top_k:
                break
        result.hits = chosen
        result.insufficient = not chosen
        result.latency_ms = (time.perf_counter() - t0) * 1000
        return result
