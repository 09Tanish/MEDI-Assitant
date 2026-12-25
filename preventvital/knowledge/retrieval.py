"""
Hybrid retrieval: lexical TF-IDF + semantic vectors, fused with reciprocal rank fusion.

* Lexical: the same design as MediBot's existing retriever (chatbot/knowledge_retriever.py):
  word (1-2 gram) and character (3-5 gram) TF-IDF, weighted 0.65 / 0.35, cosine
  similarity, but over chunks and without lemmatisation, so exact terms and
  abbreviations (HbA1c, LDL, 25-OH, ORS) are matched as written (case-folded).
* Semantic: the configured embedder + the vector index in the database.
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

import math
import re
import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

from . import lexical_cache, spelling
from .passages import Library, words
from .spelling import canonical

MODES = ("hybrid", "lexical", "semantic", "topic")  # topic = PR 8 topic-aware hybrid (see _topic_search)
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
    toks = re.findall(TOKEN_PATTERN, canonical(text))  # Phase 19: oesophageal = esophageal
    return [t for t in toks if len(t) > 2 and t not in ENGLISH_STOP_WORDS and t not in _QUESTION_WORDS]


def index_text(title: str, section: str | None, text: str) -> str:
    """What is indexed and embedded for a chunk: line breaks, kept for display, are read as spaces."""
    return f"{title}. {section or ''}. {text.replace(chr(10), ' ')}"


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
    # PR 8 provenance used for filtering and display (from the document's `extra`; empty for older documents)
    topics: tuple[str, ...] = ()
    population: tuple[str, ...] = ()
    geography: tuple[str, ...] = ()
    publication_date: str | None = None
    content_kind: str | None = None
    # Phase 18: intended audience of the source (patient | clinician | public_health | research; None = not stated)
    audience: str | None = None
    # Phase 18B: register identity and evidence classification (None for documents outside the acquired corpus)
    source_id: str | None = None
    evidence_type: str | None = None

    @property
    def index_text(self) -> str:
        return index_text(self.title, self.section, self.text)


class LexicalIndex:
    def __init__(self, records: list[ChunkRecord], folder: str | None = None) -> None:
        """`folder`: where a finished index is kept (lexical_cache). It gives the same scores as a new one."""
        self.records = records
        self._word = self._char = None
        self._idf: dict[str, float] = {}
        if not records:
            return
        texts = [r.index_text for r in records]
        word: dict[str, Any] = {"ngram_range": (1, 2), "sublinear_tf": True, "token_pattern": TOKEN_PATTERN,
                                "stop_words": "english", "preprocessor": canonical}
        char: dict[str, Any] = {"analyzer": "char_wb", "ngram_range": (3, 5), "sublinear_tf": True, "preprocessor": canonical}
        name = lexical_cache.key([TOKEN_PATTERN, repr(word["ngram_range"]), repr(char["ngram_range"]),
                                  *sorted(_QUESTION_WORDS), *texts], LexicalIndex, spelling, content_terms, _stem) if folder else ""
        kept = lexical_cache.load(folder, name) if folder else None
        if kept:
            self._word = TfidfVectorizer(**word, vocabulary={t: i for i, t in enumerate(kept["word_terms"])})
            self._char = TfidfVectorizer(**char, vocabulary={t: i for i, t in enumerate(kept["char_terms"])})
            self._word.idf_, self._char.idf_ = kept["word_idf"], kept["char_idf"]
            self._wm, self._cm = kept["word"], kept["char"]
            self._stems = [set(x.split()) for x in kept["stems"]]
        else:
            self._word, self._char = TfidfVectorizer(**word), TfidfVectorizer(**char)
            self._wm = self._word.fit_transform(texts).tocsr()
            self._cm = self._char.fit_transform(texts).tocsr()
            self._stems = [{_stem(t) for t in content_terms(x)} for x in texts]
            if folder:
                lexical_cache.save(folder, name, word=self._wm, char=self._cm, word_idf=self._word.idf_, char_idf=self._char.idf_,
                                   word_terms=self._word.get_feature_names_out().tolist(),
                                   char_terms=self._char.get_feature_names_out().tolist(),
                                   stems=[" ".join(sorted(x)) for x in self._stems])
        self._idf = {term: float(self._word.idf_[i]) for term, i in self._word.vocabulary_.items() if " " not in term}
        self._max_idf = float(self._word.idf_.max())

    def passages_with(self, word: str) -> int:
        idf = self._idf.get(word)
        return 0 if idf is None else round((1 + len(self.records)) / math.exp(idf - 1)) - 1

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
        # TF-IDF rows are already L2-normalised (TfidfVectorizer norm="l2"), so cosine similarity is a sparse dot
        # product. PR 8B: avoids re-normalising the whole matrix per query (sklearn.cosine_similarity does), which
        # dominated latency once the corpus grew past ~10k chunks. Scores are unchanged.
        try:
            w = np.asarray((self._wm @ self._word.transform([query]).T).todense()).ravel()
        except ValueError:
            w = np.zeros(len(self.records))
        c = np.asarray((self._cm @ self._char.transform([query]).T).todense()).ravel()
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
    adjusted: float | None = None  # PR 8 topic-aware score (fused x topic/population factors); None = not reranked
    applicability: list[str] = field(default_factory=list)  # e.g. ["population_not_stated:children"]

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


_LIST_FILTERS = ("topics", "population", "geography")


def matches_filters(r: ChunkRecord, filters: dict | None) -> bool:
    """Equality filters; list fields (topics/population/geography) match when they share any value.

    A document without population/geography metadata does not match a population/geography filter: absence of
    applicability metadata is not evidence of applicability.
    """
    if not filters:
        return True
    for k, v in filters.items():
        if v is None:
            continue
        if k == "permitted_use":  # Phase 18B: quality-aware eligibility (evidence classification permits this use)
            from .evidence_quality import use_permitted

            if r.evidence_type is not None and not use_permitted(r.evidence_type, v):
                return False
            continue
        if k == "exclude_audience":  # Phase 18: keep clinician-only sources out of patient-facing retrieval
            if r.audience in ({v} if isinstance(v, str) else set(v)):
                return False
            continue
        if k in _LIST_FILTERS:
            wanted = {v} if isinstance(v, str) else set(v)
            if not wanted & set(getattr(r, k)):
                return False
        elif getattr(r, k) != v:
            return False
    return True


class HybridRetriever:
    def __init__(
        self, *, records: list[ChunkRecord], lexical: LexicalIndex, embedder, store, collection: str, cfg: dict
    ) -> None:
        self.records = {r.chunk_id: r for r in records}
        self.lexical = lexical
        # PR 8: stems of every word in the indexed text, to notice questions about things no source mentions
        self.vocabulary_stems = {t[:5] for r in records for t in content_terms(r.index_text)}
        self.library = Library(records)  # audit package 5: the same eligible records, by the name of what they are about
        in_names = {w for n in self.library.names.values() for x in n.names for w in x}
        titles = {r.title for r in records}
        self.name_words = {w for t in titles for w in re.findall(r"[a-z]+", canonical(t)) if in_names & set(words(w))}
        self.embedder = embedder
        self.store = store
        self.collection = collection
        self.cfg = cfg

    def word_count(self, word: str) -> int:
        """How many passages hold the word or its singular (0 = the library does not know it)."""
        w = canonical(word)
        if w in ENGLISH_STOP_WORDS:
            return len(self.records)
        return max(self.lexical.passages_with(w), self.lexical.passages_with(w.rstrip("s")))

    def _lexical(self, query: str, filters: dict | None, n: int) -> list[tuple[str, float, float, float]]:
        scores, word = self.lexical.scores(query)
        order = np.argsort(-scores, kind="stable")
        out = []
        for i in order:
            r = self.lexical.records[i]
            if scores[i] <= 0 or not matches_filters(r, filters):
                continue
            out.append((r.chunk_id, float(scores[i]), float(word[i]), self.lexical.coverage(query, i)))
            if len(out) >= n:
                break
        return out

    def _semantic(self, query: str, filters: dict | None, n: int) -> list[tuple[str, float]]:
        where = None
        if filters:
            where = {k: v for k, v in filters.items() if v is not None and k in ("doc_key", "organization", "category")}
        vec = self.embedder.embed_query(query)
        post = {k: v for k, v in (filters or {}).items() if k not in ("doc_key", "organization", "category")}
        # filters the index does not hold (list fields) are applied here, so over-fetch to keep n candidates
        raw = self.store.query(self.collection, vec, n * 4 if post else n, where)
        return [(cid, s) for cid, s in raw if cid in self.records and matches_filters(self.records[cid], post)][:n]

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
        if mode == "topic":
            return self._topic_search(query, top_k=top_k, filters=filters, gate=gate)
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
            h.fused += cfg.get("KNOWLEDGE_LEXICAL_WEIGHT", 1.0) / (k + rank)
        for rank, (cid, s) in enumerate(sem, start=1):
            h = hits.setdefault(cid, Hit(self.records[cid]))
            h.semantic, h.semantic_rank = s, rank
            h.fused += cfg.get("KNOWLEDGE_SEMANTIC_WEIGHT", 1.0) / (k + rank)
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


# ------------------------------------------------------------------------------------------ PR 8: topic-aware search
TOPIC_BOOST = 1.5  # evidence whose topics match the question's topics (retrieval ordering only)
CONFUSION_PENALTY = 0.4  # evidence only about a known look-alike topic (heart attack vs cardiac arrest, ...)
POPULATION_PENALTY = 0.8  # question names a population the source does not state it covers


def title_match(query_stems: set[str], title: str) -> float:
    """How well a document title matches the question's words (F1 of word stems, 0..1); ordering only (Phase 19)."""
    t = {x[:5] for x in content_terms(title)}
    shared = len(t & query_stems)
    return 2 * shared / (len(t) + len(query_stems)) if shared else 0.0


def _record_topics(r: ChunkRecord) -> set[str]:
    from .terminology import query_topics

    return set(r.topics) | query_topics(r.title)


# Source family = a topic split into subpages (nhlbi/angina, nhlbi/angina/types, ...). Depth is the number of
# doc_key segments that name the topic; other sources are their own family (the per-document cap applies).
FAMILY_DEPTH = {"nhlbi": 2, "niddk": 3}


def source_family(doc_key: str) -> str:
    parts = doc_key.split("/")
    depth = FAMILY_DEPTH.get(parts[0])
    return "/".join(parts[:depth]) if depth else doc_key


def applicability(source: set[str], asked: set[str]) -> list[str]:
    """What the source does not say about the groups named in the question.

    A general-audience page is "not specific"; one written for another group (e.g. adults) is "not stated", so that it
    does not pass as guidance for this one.
    """
    return [f"population_not_{'specific' if 'general' in source else 'stated'}:{p}" for p in sorted(asked - source)]


def _topic_search(self, query: str, *, top_k: int | None = None, filters: dict | None = None,
                  gate: bool = True) -> RetrievalResult:
    """Abbreviation expansion + comparison decomposition + hybrid retrieval + topic-aware reranking.

    Reranking only reorders evidence that already passed the hybrid gate (or the raw ranking when gate=False);
    it never adds text and never changes what a source says.
    """
    from .terminology import CONFUSIONS, decompose, expand_abbreviations, query_populations, query_topics

    t0 = time.perf_counter()
    top_k = top_k or self.cfg["KNOWLEDGE_TOP_K"]
    pool = max(top_k * 4, 16)
    expanded, used = expand_abbreviations(query)
    subjects = decompose(query)
    notes: list[str] = []
    if used:
        notes.append("abbreviations expanded: " + ", ".join(used))
    runs = [HybridRetriever.search(self, expanded, mode="hybrid", top_k=pool, filters=filters, gate=gate)]
    if subjects:
        notes.append("comparison question decomposed into: " + " | ".join(subjects))
        runs += [HybridRetriever.search(self, expand_abbreviations(sub)[0], mode="hybrid", top_k=pool,
                                        filters=filters, gate=gate) for sub in subjects]
    result = RetrievalResult(query, "topic", self.collection,
                             semantic_available=all(r.semantic_available for r in runs))
    for r in runs:
        result.notes += [n for n in r.notes if n not in result.notes]
    q_topics = query_topics(query) | {t for sub in subjects for t in query_topics(sub)}
    q_pops = query_populations(query) - {"women", "men"}
    confusable = {c for t in q_topics for c in CONFUSIONS.get(t, ())} - q_topics
    title_weight = self.cfg.get("KNOWLEDGE_TITLE_WEIGHT", 0.0)
    q_stems = {t[:5] for t in content_terms(expanded)}
    hits: dict[str, Hit] = {}
    for r in runs:
        for h in r.hits:
            if h.record.chunk_id not in hits:
                hits[h.record.chunk_id] = h
                h.adjusted = 0.0
            hits[h.record.chunk_id].adjusted = max(hits[h.record.chunk_id].adjusted, h.fused)
    for h in hits.values():
        rt = _record_topics(h.record)
        factor = 1.0
        if q_topics & rt:
            factor *= TOPIC_BOOST
        elif confusable & rt:
            factor *= CONFUSION_PENALTY
        factor *= 1.0 + title_weight * title_match(q_stems, h.record.title)
        pops = set(h.record.population)
        h.applicability = applicability(pops, q_pops)
        factor *= POPULATION_PENALTY ** sum(x.startswith("population_not_stated") for x in h.applicability)
        h.adjusted = (h.adjusted or 0.0) * factor
    ranked = sorted(hits.values(), key=lambda h: (-(h.adjusted or 0.0), h.record.chunk_id))
    # For comparison questions make sure each subject is represented in the evidence.
    if subjects and len(runs) == 3:
        ordered: list[Hit] = []
        firsts = [next((h for h in run.hits if h.record.chunk_id in hits), None) for run in runs[1:]]
        for h in firsts + ranked:
            if h is not None and h not in ordered:
                ordered.append(h)
        ranked = ordered
    per_doc: dict[str, int] = {}
    family_docs: dict[str, set[str]] = {}
    family_cap = self.cfg.get("KNOWLEDGE_MAX_DOCS_PER_FAMILY", 0)
    seen_text: set[str] = set()
    for h in ranked:
        cap = self.cfg["KNOWLEDGE_MAX_CHUNKS_PER_DOC"]
        if h.record.text_sha in seen_text or per_doc.get(h.record.doc_key, 0) >= cap:
            continue
        fam = family_docs.setdefault(source_family(h.record.doc_key), set())
        if family_cap and h.record.doc_key not in fam and len(fam) >= family_cap:
            continue
        fam.add(h.record.doc_key)
        seen_text.add(h.record.text_sha)
        per_doc[h.record.doc_key] = per_doc.get(h.record.doc_key, 0) + 1
        result.hits.append(h)
        if len(result.hits) >= top_k:
            break
    if q_topics:
        notes.append("question topics: " + ", ".join(sorted(q_topics)))
    if q_pops and result.hits and all(h.applicability for h in result.hits):
        notes.append("no retrieved source states that it applies specifically to: " + ", ".join(sorted(q_pops)))
    result.notes = notes + result.notes
    result.candidates = len(hits)
    result.insufficient = not result.hits
    result.latency_ms = (time.perf_counter() - t0) * 1000
    return result


HybridRetriever._topic_search = _topic_search
