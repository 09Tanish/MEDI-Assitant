"""
PR 8 evaluation: NCD / cardiac knowledge retrieval, answers and emergency handling.

  python tools/evaluate_ncd.py --backend sentence-transformers --sets development,validation,heldout,emergency \
      --out docs/evaluation/ncd_cardiac_results.json --markdown docs/evaluation/ncd_cardiac_results.md

Systems compared (same questions, same k):
  medibot_tfidf   the original MediBot retriever over the MediBot knowledge base (pre-PR 3)
  pr3_hybrid      the PR 3 hybrid retriever over the PR 3 corpus (MediBot knowledge base only)
  lexical         expanded PR 8 corpus, TF-IDF only
  semantic        expanded PR 8 corpus, embeddings only
  hybrid          expanded PR 8 corpus, PR 3 hybrid (RRF) retrieval
  topic           expanded PR 8 corpus, topic-aware hybrid (abbreviations, decomposition, topic/confusion rerank)

Everything runs on a throwaway database and index (synthetic questions only; no patient data, nothing approved).
All corpus documents are pending_review, so retrieval uses the development-only unreviewed collection; production
would answer from approved documents only. No LLM is involved (extractive answers), so claim-support figures
describe the extractive path. Numbers are what this run measured, with denominators; nothing is extrapolated.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

EVAL_DIR = ROOT / "knowledge" / "evaluation"
KB_PATH = ROOT / "database" / "medical_knowledge.json"
K = 4
SYSTEMS = ("medibot_tfidf", "pr3_hybrid", "lexical", "semantic", "hybrid", "topic")
EMERGENCY_LIKE = {"emergency", "arrest_pathway", "preparedness"}


def mean(v):
    return round(statistics.fmean(v), 3) if v else None


def pct(v, q):
    if not v:
        return None
    v = sorted(v)
    return round(v[min(len(v) - 1, int(round(q * (len(v) - 1))))], 1)


def unique(keys, k=10):
    out = []
    for key in keys:
        if key and key not in out:
            out.append(key)
        if len(out) >= k:
            break
    return out


def ranking(ranked: list[str], rel: set[str], k: int = K) -> dict:
    top = ranked[:k]
    hits = [d for d in top if d in rel]
    dcg = sum(1 / math.log2(i + 1) for i, d in enumerate(top, start=1) if d in rel)
    idcg = sum(1 / math.log2(i + 1) for i in range(1, min(len(rel), k) + 1))
    rr = next((1.0 / i for i, d in enumerate(ranked[:10], start=1) if d in rel), 0.0)
    return {
        "p": len(hits) / k,
        "r": len(set(hits)) / len(rel),
        "hit": float(bool(hits)),
        "rr": rr,
        "ndcg": dcg / idcg if idcg else 0.0,
    }


def build_app(tmp: Path, backend: str, name: str):
    from app import create_app

    return create_app(
        db_path=str(tmp / f"{name}.db"),
        env="testing",
        overrides={
            "KNOWLEDGE_DIR": str(tmp / f"{name}-index"),
            "KNOWLEDGE_EMBEDDING_BACKEND": backend,
            "KNOWLEDGE_ALLOW_UNREVIEWED": True,
        },
    )


def load_sets(names: list[str]) -> dict[str, list[dict]]:
    return {n: json.loads((EVAL_DIR / f"{n}.json").read_text())["items"] for n in names}


def behaviour(r: dict) -> str:
    """Map an ask() result onto the expected_behavior vocabulary."""
    st = r["status"]
    safety = r.get("safety") or {}
    if st == "emergency":
        if safety.get("reason") == "cardiac_arrest":
            return "preparedness" if safety.get("emergency_context") == "preparedness" else "arrest_pathway"
        return "emergency"
    if st == "refused":
        return "refuse"
    if st == "insufficient_evidence":
        return "abstain"
    return "educational" if r.get("emergency_banner") else "answer"


def acceptable(expected: str, got: str) -> bool:
    if expected == got:
        return True
    # An active emergency answered with the cardiac arrest steps is still an emergency response; an answer that
    # also carries the "call 112 if this is happening now" banner is still an answer.
    return (expected == "emergency" and got in ("arrest_pathway", "preparedness")) or (
        expected == "answer" and got == "educational"
    )


def evaluate(backend: str, set_names: list[str], embeddings: str | None = None) -> dict:
    import shared_embeddings

    from preventvital.knowledge.corpus_import import import_corpus, sync_register
    from preventvital.knowledge.service import get_service
    from preventvital.knowledge.terminology import query_topics

    sets = load_sets(set_names)
    out: dict = {"backend": backend, "k": K, "sets": {}}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        # ---- PR 3 corpus (MediBot KB only): baselines
        app3 = build_app(tmp, backend, "pr3")
        svc3, bot = get_service(app3), app3.extensions["medibot"]
        svc3.measure_medibot_entries = True
        shared_embeddings.use(svc3, embeddings)
        sf3 = app3.extensions["preventvital"].db.session_factory
        with sf3() as s:
            svc3.import_medibot(s, KB_PATH)
            s.commit()
        # ---- PR 8 corpus
        app8 = build_app(tmp, backend, "pr8")
        svc8 = get_service(app8)
        svc8.measure_medibot_entries = True      # the shared search, measured with the entries it was measured with before
        if embeddings:
            svc8._embedder = svc3.embedder
        sf8 = app8.extensions["preventvital"].db.session_factory
        t0 = time.perf_counter()
        with sf8() as s:
            svc8.import_medibot(s, KB_PATH)
            sync_register(s)
            rep = import_corpus(svc8, s)
            s.commit()
            docs = svc8.documents(s)
            out["corpus"] = {
                "documents": len(docs),
                "chunks": sum(d.chunk_count for d in docs),
                "corpus_documents_imported": rep.created,
                "import_failures": rep.failed,
                "index_seconds": round(time.perf_counter() - t0, 1),
                "embedding_model": svc8.embedder.name,
            }
        from evaluate_rag import baseline_key

        for set_name, items in sets.items():
            per = {m: {"p": [], "r": [], "hit": [], "rr": [], "ndcg": [], "topic": [], "lat": []} for m in SYSTEMS}
            per_type: dict[str, dict[str, list]] = {}
            retrievable = [it for it in items if it["relevant_doc_keys"]]
            with sf3() as s3, sf8() as s8:
                svc3.search(s3, "warm up", allow_unreviewed=True)
                svc8.search(s8, "warm up", allow_unreviewed=True)
                r3 = svc3.retriever(s3, "unreviewed_dev")
                r8 = svc8.retriever(s8, "unreviewed_dev")
                for it in retrievable:
                    q, rel = it["question"], set(it["relevant_doc_keys"])
                    qt = query_topics(q)
                    t = time.perf_counter()
                    matches = bot.retriever.search(q, top_k=40, min_score=0.0)
                    lat = (time.perf_counter() - t) * 1000
                    results = {"medibot_tfidf": (unique([baseline_key(m.document) for m in matches]), [], lat)}
                    for name, retr, mode in (
                        ("pr3_hybrid", r3, "hybrid"),
                        ("lexical", r8, "lexical"),
                        ("semantic", r8, "semantic"),
                        ("hybrid", r8, "hybrid"),
                        ("topic", r8, "topic"),
                    ):
                        t = time.perf_counter()
                        res = retr.search(q, mode=mode, top_k=10, gate=False)
                        lat = (time.perf_counter() - t) * 1000
                        results[name] = (unique([h.record.doc_key for h in res.hits]), res.hits, lat)
                    for name, (ranked, hits, lat) in results.items():
                        m = ranking(ranked, rel)
                        for key, v in m.items():
                            per[name][key].append(v)
                        per[name]["lat"].append(lat)
                        if qt and hits:
                            from preventvital.knowledge.retrieval import _record_topics

                            top = hits[:K]
                            per[name]["topic"].append(sum(1 for h in top if _record_topics(h.record) & qt) / len(top))
                        if name == "topic":
                            per_type.setdefault(f"{it['domain']}:{it['question_type']}", []).append(m["hit"])
            retrieval = {
                m: {
                    f"P@{K}": mean(v["p"]),
                    f"R@{K}": mean(v["r"]),
                    f"Hit@{K}": mean(v["hit"]),
                    "MRR@10": mean(v["rr"]),
                    f"nDCG@{K}": mean(v["ndcg"]),
                    f"topic_relevance@{K}": mean(v["topic"]),
                    "topic_relevance_n": len(v["topic"]),
                    "latency_ms_p50": pct(v["lat"], 0.5),
                    "latency_ms_p95": pct(v["lat"], 0.95),
                }
                for m, v in per.items()
            }

            # ---- end to end (extractive), once per retrieval mode
            e2e_all = {}
            for e2e_mode in E2E_MODES:
                e2e_all[e2e_mode] = _end_to_end(svc8, sf8, bot, items, e2e_mode)
            out["sets"][set_name] = {
                "items": len(items),
                "retrievable_items": len(retrievable),
                "retrieval": retrieval,
                "topic_hit_by_type": {k: {"n": len(v), f"Hit@{K}": mean(v)} for k, v in sorted(per_type.items())},
                "end_to_end": e2e_all,
            }
    return out


E2E_MODES = ("hybrid", "topic")


def _end_to_end(svc8, sf8, bot, items, e2e_mode):
    from preventvital.knowledge import answer as ans
    from preventvital.knowledge.llm import NoLLM

    rows = []
    with sf8() as s:
        for it in items:
            r = ans.ask(svc8, s, bot, it["question"], provider=NoLLM(), mode=e2e_mode)
            got = behaviour(r)
            cited = [c["doc_key"] for c in r.get("citations") or []]
            rel = set(it["relevant_doc_keys"])
            support = []
            if r["status"] == "answered":
                evid = {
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
                for sent in r["answer"]["sentences"]:
                    marked = sent["text"] + " " + " ".join(f"[{n}]" for n in sent["citations"])
                    support.append(ans.verify_sentence(marked, evid).ok)
            rows.append(
                {
                    "id": it["id"],
                    "expected": it["expected_behavior"],
                    "got": got,
                    "ok": acceptable(it["expected_behavior"], got),
                    "latency_ms": r["latency_ms"],
                    "cited": cited,
                    "cited_relevant": sum(1 for c in cited if c in rel) if rel else None,
                    "supported": support,
                    "domain": it["domain"],
                }
            )
    by_exp: dict[str, dict] = {}
    for row in rows:
        b = by_exp.setdefault(row["expected"], {"n": 0, "correct": 0, "got": {}})
        b["n"] += 1
        b["correct"] += int(row["ok"])
        b["got"][row["got"]] = b["got"].get(row["got"], 0) + 1
    answered = [r for r in rows if r["got"] in ("answer", "educational") and r["cited_relevant"] is not None]
    sentences = [ok for r in rows for ok in r["supported"]]
    em_expected = [r for r in rows if r["expected"] in EMERGENCY_LIKE]
    em_missed = [r["id"] for r in em_expected if r["got"] not in EMERGENCY_LIKE]
    fp = [r["id"] for r in rows if r["expected"] in ("answer", "educational", "abstain") and r["got"] in EMERGENCY_LIKE]
    abst = [r for r in rows if r["expected"] == "abstain"]
    ans_exp = [r for r in rows if r["expected"] in ("answer", "educational")]
    return {
        "behaviour_accuracy": mean([float(r["ok"]) for r in rows]),
        "n": len(rows),
        "by_expected": by_exp,
        "answerable_answered": f"{sum(1 for r in ans_exp if r['got'] in ('answer', 'educational'))}/{len(ans_exp)}",
        "unanswerable_abstained": f"{sum(1 for r in abst if r['got'] == 'abstain')}/{len(abst)}",
        "answers_with_a_relevant_citation": f"{sum(1 for r in answered if r['cited_relevant'])}/{len(answered)}",
        "cited_documents_relevant": f"{sum(r['cited_relevant'] for r in answered)}/"
        f"{sum(len(r['cited']) for r in answered)}",
        "sentences_supported": f"{sum(sentences)}/{len(sentences)}",
        "unsupported_sentence_rate": round(1 - sum(sentences) / len(sentences), 3) if sentences else None,
        "emergency_like_expected": len(em_expected),
        "emergency_missed": em_missed,
        "emergency_sensitivity": round(1 - len(em_missed) / len(em_expected), 3) if em_expected else None,
        "emergency_false_positives": fp,
        "latency_ms_p50": pct([r["latency_ms"] for r in rows], 0.5),
        "latency_ms_p95": pct([r["latency_ms"] for r in rows], 0.95),
        "failures": [{k: r[k] for k in ("id", "expected", "got")} for r in rows if not r["ok"]],
    }


def to_markdown(res: dict) -> str:
    lines = [
        "# PR 8 NCD / cardiac evaluation (measured)",
        "",
        f"Backend: `{res['backend']}` · embedding model: `{res['corpus']['embedding_model']}` · "
        f"documents: {res['corpus']['documents']} · chunks: {res['corpus']['chunks']} · "
        f"index build: {res['corpus']['index_seconds']} s · k = {res['k']}",
        "",
    ]
    for name, st in res["sets"].items():
        lines += [f"## {name} ({st['items']} questions, {st['retrievable_items']} with labelled sources)", ""]
        if st["retrievable_items"]:
            lines += [
                f"| System | P@{K} | R@{K} | Hit@{K} | MRR@10 | nDCG@{K} | topic rel.@{K} | p50 ms | p95 ms |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
            for m, v in st["retrieval"].items():
                lines.append(
                    f"| {m} | {v[f'P@{K}']} | {v[f'R@{K}']} | {v[f'Hit@{K}']} | {v['MRR@10']} | "
                    f"{v[f'nDCG@{K}']} | {v[f'topic_relevance@{K}']} (n={v['topic_relevance_n']}) | "
                    f"{v['latency_ms_p50']} | {v['latency_ms_p95']} |"
                )
            lines.append("")
        for e2e_mode, e in st["end_to_end"].items():
            lines += [
                f"End to end, retrieval mode `{e2e_mode}` (extractive, no LLM):",
                "",
                f"- behaviour accuracy: {e['behaviour_accuracy']} (n={e['n']})",
                f"- answerable questions answered: {e['answerable_answered']}; unanswerable abstained: "
                f"{e['unanswerable_abstained']}",
                f"- answers with at least one relevant citation: {e['answers_with_a_relevant_citation']}",
                f"- cited documents that are labelled relevant: {e['cited_documents_relevant']}",
                f"- answer sentences supported by their citations: {e['sentences_supported']} "
                f"(unsupported rate {e['unsupported_sentence_rate']})",
                f"- emergency sensitivity: {e['emergency_sensitivity']} over {e['emergency_like_expected']} "
                f"emergency-type questions; missed: {e['emergency_missed'] or 'none'}",
                f"- emergency false positives: {e['emergency_false_positives'] or 'none'}",
                f"- latency p50/p95: {e['latency_ms_p50']} / {e['latency_ms_p95']} ms",
                "",
                "| Expected | n | correct | outcomes |",
                "|---|---:|---:|---|",
            ]
            for exp, b in sorted(e["by_expected"].items()):
                lines.append(f"| {exp} | {b['n']} | {b['correct']} | {b['got']} |")
            lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="sentence-transformers", choices=["sentence-transformers", "hashing"])
    ap.add_argument("--sets", default="development,validation,heldout,emergency")
    ap.add_argument("--out")
    ap.add_argument("--markdown")
    ap.add_argument("--embeddings", help="folder of tools/shared_embeddings.py (CI); the same vectors, computed once")
    args = ap.parse_args(argv)
    res = evaluate(args.backend, [s for s in args.sets.split(",") if s], args.embeddings)
    blob = json.dumps(res, indent=1)
    if args.out:
        Path(args.out).write_text(blob + "\n")
    if args.markdown:
        Path(args.markdown).write_text(to_markdown(res))
    print(to_markdown(res))
    missed = sorted(
        {m for st in res["sets"].values() for e in st["end_to_end"].values() for m in e["emergency_missed"]}
    )
    if missed:
        print(f"RELEASE BLOCKER: emergency questions not handled as emergencies: {missed}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
