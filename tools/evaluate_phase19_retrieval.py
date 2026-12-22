"""
Phase 19 retrieval comparison (AI-02 to AI-04): every candidate on the same chunks, queries and labels.

  PYTHONPATH=.:tools python tools/evaluate_phase19_retrieval.py --records recs.json --vectors DIR --qvectors DIR \
      --sets p19dev,cardiac,validation,p8bdev,bankdev --out FILE

`recs.json` is an export of the records the production retriever uses (eligibility filter applied); the vectors are
cached so no model is run twice. Rankings are ungated, like the frozen Phase 18 retrieval measure, and are produced by
the production `HybridRetriever` with only the vector source replaced.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "knowledge" / "evaluation"


def query_sets() -> dict[str, list[dict]]:
    def items(p, split=None):
        d = json.loads((EV / p).read_text(encoding="utf-8"))
        return [i for i in d["items"] if split is None or i.get("split") == split]

    bank = [i | {"relevant_doc_keys": sorted({e["doc_key"] for e in i.get("supporting_evidence") or []})}
            for i in items("question_bank/question_bank_v1.json", "new_dev")]
    dev = items("phase19/development_v1.json")
    out = {"p19dev": [i for i in dev if i["language"] == "en"],
           "p19dev_regional": [i for i in dev if i["language"] != "en"],
           "cardiac": items("cardiac.json"), "validation": items("validation.json"),
           "p8bdev": items("phase8b/development.json"), "bankdev": bank,
           "frozen": items("phase18/heldout.json")}
    return {k: [i for i in v if i.get("relevant_doc_keys") and i.get("answerable", True)] for k, v in out.items()}


class ArrayStore:
    """Exact cosine search over cached vectors, with the ChromaVectorStore.query interface."""

    def __init__(self, ids, matrix):
        self.ids, self.m = ids, matrix

    def query(self, _collection, vec, n, where=None):
        s = self.m @ np.asarray(vec, dtype=np.float32)
        top = np.argpartition(-s, min(n, len(s) - 1))[:n]
        return [(self.ids[i], float(s[i])) for i in top[np.argsort(-s[top])]]


class CachedQueries:
    """Embedder stand-in: returns the cached vector of a known query text, else calls `fallback`."""

    def __init__(self, texts, matrix, fallback=None):
        self.d = {t: matrix[i] for i, t in enumerate(texts)}
        self.fallback = fallback
        self.name, self.dimension = "cached", matrix.shape[1]

    def embed_query(self, text):
        if text not in self.d:
            if self.fallback is None:
                raise KeyError(text)
            self.d[text] = self.fallback(text)
        return self.d[text]


def metrics(ranked_docs: list[str], rel: set[str], k: int = 4) -> tuple[float, float]:
    hit = float(any(d in rel for d in ranked_docs[:k]))
    rr = next((1.0 / i for i, d in enumerate(ranked_docs[:10], 1) if d in rel), 0.0)
    return hit, rr


def score(search, items) -> dict:
    """search(question) -> ordered doc keys (chunk order, duplicates allowed)."""
    h, m, miss = [], [], []
    for it in items:
        docs = list(dict.fromkeys(search(it["question"])))
        a, b = metrics(docs, set(it["relevant_doc_keys"]))
        h.append(a), m.append(b)
        if not a:
            miss.append(it["id"])
    return {"n": len(h), "hit4": round(float(np.mean(h)), 3), "mrr10": round(float(np.mean(m)), 3), "misses": miss}
