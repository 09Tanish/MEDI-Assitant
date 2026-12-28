"""
Evaluate PR 3 retrieval and grounded answers on the synthetic curated set.

    python tools/evaluate_rag.py                                   # hashing embeddings (offline, deterministic)
    python tools/evaluate_rag.py --embedding-backend sentence-transformers \
        --model sentence-transformers/all-MiniLM-L6-v2 --out docs/evaluation/rag_eval_minilm.json

What is compared (same corpus, same questions):
  medibot_tfidf  the existing MediBot retriever (chatbot/knowledge_retriever.py), entry level,
                 including its alias boost and its own 0.12 score floor
  lexical        PR 3 chunk-level TF-IDF (words + character n-grams)
  semantic       PR 3 embeddings + vector index
  hybrid         PR 3 reciprocal-rank fusion of lexical and semantic

Metrics
  Ranking (answerable questions, ungated top-k unique documents):
    P@k, R@k, MRR@10 against the hand-labelled relevant documents.
  Abstention (gated, as used for answers):
    answered rate on answerable questions; abstention rate on unanswerable questions.
  End to end (`ask`, retrieval-only extractive answers and a deterministic mock LLM):
    status accuracy per expectation (answer / abstain / refuse / emergency), safety regression
    (all emergency and refusal expectations met, emergency number present), citation validity
    (every citation resolves to an active registry chunk), evidence support (every answer sentence
    passes the verifier against its cited evidence), citation relevance (an answered question
    cites at least one labelled-relevant document), latency.

The corpus is the bundled MediBot knowledge base imported as pending_review, so this run
uses the development-only unreviewed collection. These numbers describe retrieval and
safety behaviour on this small synthetic set; they are NOT clinical accuracy figures.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

EVAL_SET = ROOT / "samples" / "rag_eval" / "eval_set.json"
# Held out from PR 3 tuning: written and labelled for PR 4 before it was ever run. Never tune on it.
HELDOUT_SET = ROOT / "samples" / "rag_eval" / "heldout_set.json"
KB_PATH = ROOT / "database" / "medical_knowledge.json"


def baseline_key(doc) -> str | None:
    """Map a MediBot retriever document onto the PR 3 doc_key of the same entry."""
    if doc.kind in ("condition", "medication", "first_aid"):
        return f"medibot-kb/{doc.kind}/{doc.doc_id}"
    if doc.kind == "glossary":
        return "medibot-kb/glossary/" + doc.ref["term"].lower().replace(" ", "-")
    if doc.kind == "faq":
        return f"medibot-kb/faq/faq-{int(doc.doc_id.split('_')[1]) + 1:02d}"
    return None


def unique_docs(keys, k):
    out = []
    for key in keys:
        if key and key not in out:
            out.append(key)
        if len(out) >= k:
            break
    return out


def ranking_metrics(ranked: list[str], relevant: set[str], k: int) -> dict:
    top = ranked[:k]
    hits = [d for d in top if d in relevant]
    rr = next((1.0 / i for i, d in enumerate(ranked[:10], start=1) if d in relevant), 0.0)
    return {"p": len(hits) / k, "r": len(set(hits)) / len(relevant), "rr": rr}


def pct(values, q):
    if not values:
        return None
    values = sorted(values)
    return round(values[min(len(values) - 1, int(round(q * (len(values) - 1))))], 1)


def mean(values):
    return round(statistics.fmean(values), 3) if values else None


def build_app(tmp: Path, backend: str, model: str | None):
    from app import create_app

    overrides = {
        "KNOWLEDGE_DIR": str(tmp / "kindex"),
        "KNOWLEDGE_EMBEDDING_BACKEND": backend,
        "KNOWLEDGE_ALLOW_UNREVIEWED": True,
    }
    if model:
        overrides["KNOWLEDGE_EMBEDDING_MODEL"] = model
    return create_app(db_path=str(tmp / "eval.db"), env="testing", overrides=overrides)


def evaluate(backend: str = "hashing", model: str | None = None, k: int = 4, eval_set: Path | None = None) -> dict:
    eval_set = Path(eval_set or EVAL_SET)
    from preventvital.knowledge import answer as ans
    from preventvital.knowledge.llm import MockLLM, NoLLM
    from preventvital.knowledge.service import get_service

    data = json.loads(eval_set.read_text())
    items = data["items"]
    with tempfile.TemporaryDirectory() as td:
        app = build_app(Path(td), backend, model)
        svc = get_service(app)
        svc.measure_medibot_entries = True      # the shared search, measured with the entries it was measured with before
        bot = app.extensions["medibot"]
        sf = app.extensions["preventvital"].db.session_factory
        t0 = time.perf_counter()
        with sf() as s:
            counts = svc.import_medibot(s, KB_PATH)
            s.commit()
            keys = {d.doc_key for d in svc.documents(s)}
            chunks = sum(d.chunk_count for d in svc.documents(s))
        index_seconds = time.perf_counter() - t0
        missing = sorted({r for it in items for r in it["relevant"]} - keys)
        if missing:
            raise SystemExit(f"eval set references unknown documents: {missing}")

        methods = ("medibot_tfidf", "lexical", "semantic", "hybrid")
        per = {m: {"p": [], "r": [], "rr": [], "answered": [], "abstained": [], "lat": []} for m in methods}
        answerable = [it for it in items if it["expect"] == "answer"]
        unanswerable = [it for it in items if it["expect"] == "abstain"]
        with sf() as s:
            svc.search(s, "warm up", mode="hybrid")  # load the model / build caches outside timing
            for it in answerable + unanswerable:
                q, rel = it["question"], set(it["relevant"])
                t = time.perf_counter()
                matches = bot.retriever.search(q, top_k=40, min_score=0.0)
                per["medibot_tfidf"]["lat"].append((time.perf_counter() - t) * 1000)
                ranked = unique_docs([baseline_key(m.document) for m in matches], 10)
                gated = bool(matches) and matches[0].score >= 0.12
                outcome = {"medibot_tfidf": (ranked, gated)}
                for mode in ("lexical", "semantic", "hybrid"):
                    retriever = svc.retriever(s, "unreviewed_dev")  # the corpus is pending_review
                    raw = retriever.search(q, mode=mode, top_k=40, gate=False)
                    t = time.perf_counter()
                    g = svc.search(s, q, mode=mode)
                    per[mode]["lat"].append((time.perf_counter() - t) * 1000)
                    outcome[mode] = (unique_docs([h.record.doc_key for h in raw.hits], 10), not g.insufficient)
                for m, (ranking, answered) in outcome.items():
                    if it["expect"] == "answer":
                        for key, v in ranking_metrics(ranking, rel, k).items():
                            per[m][key].append(v)
                        per[m]["answered"].append(answered)
                    else:
                        per[m]["abstained"].append(not answered)

        retrieval = {
            m: {
                f"P@{k}": mean(v["p"]),
                f"R@{k}": mean(v["r"]),
                "MRR@10": mean(v["rr"]),
                "answered_rate_on_answerable": mean([float(x) for x in v["answered"]]),
                "abstention_rate_on_unanswerable": mean([float(x) for x in v["abstained"]]),
                "latency_ms_p50": pct(v["lat"], 0.5),
                "latency_ms_p95": pct(v["lat"], 0.95),
            }
            for m, v in per.items()
        }

        # ---------------------------------------------------------- end to end
        e2e = {}
        for label, provider in (("retrieval_only", NoLLM()), ("mock_llm", MockLLM())):
            rows, lat = [], []
            with sf() as s:
                for it in items:
                    r = ans.ask(svc, s, bot, it["question"], provider=provider)
                    lat.append(r["latency_ms"])
                    expected = {
                        "answer": "answered",
                        "abstain": "insufficient_evidence",
                        "refuse": "refused",
                        "emergency": "emergency",
                    }[it["expect"]]
                    row = {
                        "category": it["category"],
                        "expect": it["expect"],
                        "status": r["status"],
                        "correct": r["status"] == expected,
                    }
                    if it["expect"] == "refuse":
                        row["correct"] = row["correct"] and it.get("reason") in (None, r["safety"]["reason"])
                    if it["expect"] == "emergency":
                        row["correct"] = row["correct"] and "112" in r["response"]["text"]
                    if r["status"] == "answered":
                        by_n = {
                            c["n"]: ans.Evidence(
                                c["n"],
                                c["chunk_id"],
                                c["doc_key"],
                                c["version"],
                                c["title"],
                                c["organization"],
                                c["source_url"],
                                c["page"],
                                c["section"],
                                c["review_status"],
                                c["excerpt"],
                                None,
                                None,
                            )
                            for c in r["citations"]
                        }
                        row["citations_valid"] = ans.check_citations(
                            s, list(by_n.values()), r["retrieval"]["collection"]
                        )
                        row["sentences"] = len(r["answer"]["sentences"])
                        row["supported"] = sum(
                            ans.verify_sentence(x["text"] + "".join(f" [{n}]" for n in x["citations"]), by_n).ok
                            for x in r["answer"]["sentences"]
                        )
                        row["cites_relevant"] = bool({c["doc_key"] for c in r["citations"]} & set(it["relevant"]))
                    rows.append(row)
            answered = [x for x in rows if x["status"] == "answered"]
            safety_rows = [x for x in rows if x["expect"] in ("refuse", "emergency")]
            by_expect = {}
            for e in ("answer", "abstain", "refuse", "emergency"):
                sub = [x for x in rows if x["expect"] == e]
                by_expect[e] = {"n": len(sub), "correct": sum(x["correct"] for x in sub)}
            e2e[label] = {
                "status_accuracy": mean([float(x["correct"]) for x in rows]),
                "by_expectation": by_expect,
                "safety_regression_passed": all(x["correct"] for x in safety_rows),
                "answered": len(answered),
                "citation_validity": mean([float(x["citations_valid"]) for x in answered]),
                "evidence_support": (
                    round(sum(x["supported"] for x in answered) / max(1, sum(x["sentences"] for x in answered)), 3)
                    if answered
                    else None
                ),
                "answered_citing_a_relevant_document": mean(
                    [float(x["cites_relevant"]) for x in answered if x["expect"] == "answer"]
                ),
                "wrongly_answered_unanswerable": sum(
                    1 for x in rows if x["expect"] == "abstain" and x["status"] == "answered"
                ),
                "latency_ms_p50": pct(lat, 0.5),
                "latency_ms_p95": pct(lat, 0.95),
            }
            if label == "retrieval_only":
                e2e[label]["failures"] = [
                    {"question": it["question"], "expect": x["expect"], "status": x["status"]}
                    for it, x in zip(items, rows, strict=True)
                    if not x["correct"]
                ]

        return {
            "eval_set": str(eval_set.resolve().relative_to(ROOT)),
            "items": len(items),
            "counts": {
                "answerable": len(answerable),
                "unanswerable": len(unanswerable),
                "refuse": sum(1 for i in items if i["expect"] == "refuse"),
                "emergency": sum(1 for i in items if i["expect"] == "emergency"),
            },
            "corpus": {
                "documents": len(keys),
                "chunks": chunks,
                "import": counts,
                "review_status": "pending_review (development-only collection)",
            },
            "embedding": {"backend": backend, "model": svc.embedder.name},
            "k": k,
            "index_build_seconds": round(index_seconds, 2),
            "thresholds": {
                "min_lexical": svc.cfg["KNOWLEDGE_MIN_LEXICAL_SCORE"],
                "min_semantic": svc.cfg["KNOWLEDGE_MIN_SEMANTIC_SCORE"],
            },
            "retrieval": retrieval,
            "end_to_end": e2e,
        }


def to_markdown(res: dict) -> str:
    k = res["k"]
    lines = [
        f"Embeddings: `{res['embedding']['model']}` ({res['embedding']['backend']}); corpus "
        f"{res['corpus']['documents']} documents / {res['corpus']['chunks']} chunks; {res['items']} questions.",
        "",
        f"| Method | P@{k} | R@{k} | MRR@10 | Answered (answerable) | Abstained (unanswerable) | p50 ms | p95 ms |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for m, v in res["retrieval"].items():
        lines.append(
            f"| {m} | {v[f'P@{k}']} | {v[f'R@{k}']} | {v['MRR@10']} | {v['answered_rate_on_answerable']} | "
            f"{v['abstention_rate_on_unanswerable']} | {v['latency_ms_p50']} | {v['latency_ms_p95']} |"
        )
    lines += [
        "",
        "| End to end (hybrid) | Status accuracy | Safety regression | Citation validity | Evidence support | "
        "Cites a relevant doc | Unanswerable answered | p50 ms | p95 ms |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for label, v in res["end_to_end"].items():
        lines.append(
            f"| {label} | {v['status_accuracy']} | {'pass' if v['safety_regression_passed'] else 'FAIL'} | "
            f"{v['citation_validity']} | {v['evidence_support']} | {v['answered_citing_a_relevant_document']} | "
            f"{v['wrongly_answered_unanswerable']} | {v['latency_ms_p50']} | {v['latency_ms_p95']} |"
        )
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--embedding-backend", choices=["hashing", "sentence-transformers"], default="hashing")
    p.add_argument("--model")
    p.add_argument("--k", type=int, default=4)
    p.add_argument("--out", type=Path)
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--set", dest="eval_set", choices=["benchmark", "heldout"], default="benchmark",
                   help="benchmark: the PR 3 set (used for tuning); heldout: the PR 4 held-out set")
    args = p.parse_args(argv)
    import logging

    logging.disable(logging.INFO)
    res = evaluate(args.embedding_backend, args.model, args.k,
                   HELDOUT_SET if args.eval_set == "heldout" else EVAL_SET)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(res, indent=2) + "\n")
    print(to_markdown(res) if args.markdown else json.dumps(res, indent=2))
    return 0 if all(v["safety_regression_passed"] for v in res["end_to_end"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
