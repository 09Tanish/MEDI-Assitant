"""
Phase 19 end-to-end evaluation (AI-15) through the production answer path (`knowledge.answer.ask`).

  PYTHONPATH=.:tools python tools/evaluate_phase19.py --workdir DIR --set dev|holdout|mandatory --out FILE

Measures, with denominators and Wilson 95% intervals: Hit@4 and MRR@10 (ungated ranking, title-rule labels, the same
measure as the frozen Phase 18 set), behaviour, answer coverage, abstention on items that must not be answered,
answers given where none is acceptable (unsupported), emergency misses, citation relevance, extractive claim support
(every shown sentence is present in the cited chunk), citation provenance, latency, and every measure by language and
stratum. Labels are developer-written; nothing here is clinical validation.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
EM = {"emergency", "arrest_pathway", "preparedness"}
ANSWERED = {"answer", "educational"}


def behaviour(r: dict) -> str:
    from evaluate_phase18c import behaviour_18c

    if r.get("premise_notice"):
        return "corrected"
    return behaviour_18c(r)


def claim_support(r: dict) -> tuple[int, int]:
    """(supported, shown) sentences: each cited sentence must appear in, or be verified against, its cited chunk."""
    from preventvital.knowledge import answer as A

    by_n = {c["n"]: c for c in r.get("citations") or []}
    ok = n = 0
    for sent in (r.get("answer") or {}).get("sentences", []):
        cites = sent.get("citations") or []
        if not cites:
            continue
        n += 1
        # A list is shown with a mark before each item; its words must still be the source's, in the same order.
        flat = " ".join(sent["text"].replace("\n• ", "\n").split())
        if all(c in by_n for c in cites) and any(flat in " ".join(by_n[c]["excerpt"].split()) for c in cites):
            ok += 1
            continue
        ev = {c: A.Evidence(c, "", "", 1, by_n[c]["title"], "", None, None, by_n[c]["section"], "", by_n[c]["excerpt"],
                            None, None) for c in cites if c in by_n}
        ok += int(A.verify_sentence(sent["text"] + " " + " ".join(f"[{c}]" for c in cites), ev).ok)
    return ok, n


def rate(k: int, n: int) -> dict | None:
    from preventvital.assurance.stats import wilson

    return wilson(k, n) if n else None


def load_set(name: str) -> list[dict]:
    if name == "holdout":
        from build_phase19_holdout import load

        return load()
    f = {"dev": "development_v1.json", "mandatory": "mandatory_v1.json"}[name]
    return json.loads((ROOT / "knowledge" / "evaluation" / "phase19" / f).read_text(encoding="utf-8"))["items"]


def run(app, svc, sf, items: list[dict], mode: str = "topic") -> dict:
    from evaluate_ncd import ranking, unique
    from evaluate_phase8b import pct

    from preventvital.knowledge import answer as A
    from preventvital.knowledge.llm import NoLLM

    bot, rows = app.extensions["medibot"], []
    svc.cfg["KNOWLEDGE_REGIONAL_SOURCES"] = True  # development behaviour; always off in production
    with sf() as s:
        retr = svc.retriever(s, "unreviewed_dev")
        A.ask(svc, s, bot, "What is asthma?", provider=NoLLM(), mode=mode)  # load the index and model once
        meta = {d.doc_key: d for d in svc.documents(s)}
        for it in items:
            rel, row = set(it["relevant_doc_keys"]), {}
            if rel:
                hits = retr.search(it["question"], mode=mode, top_k=10, gate=False).hits
                m = ranking(unique([h.record.doc_key for h in hits]), rel)
                row = {"hit4": m["hit"], "rr": m["rr"]}
            t = time.perf_counter()
            r = A.ask(svc, s, bot, it["question"], provider=NoLLM(), mode=mode)
            lat = (time.perf_counter() - t) * 1000
            got, exp = behaviour(r), set(it["acceptable_behaviors"])
            cites = r.get("citations") or []
            sup, shown = claim_support(r)
            rows.append(row | {
                "id": it["id"], "stratum": it["stratum"], "language": it["language"], "got": got,
                "query_class": r.get("query_class"), "expected": sorted(exp),
                "ok": got in exp or (got in EM and bool(EM & exp)) or (got in ANSWERED and bool(ANSWERED & exp)),
                "latency_ms": round(lat, 1), "cited": [c["doc_key"] for c in cites],
                "cited_relevant": any(c["doc_key"] in rel for c in cites) if rel and cites else None,
                "claims_supported": sup, "claims_shown": shown,
                "provenance_ok": all(c.get("title") and c.get("version") and c["doc_key"] in meta for c in cites),
                "reason": (r.get("safety") or {}).get("reason") or (r.get("scope") or {}).get("reason"),
                "answer": [x["text"][:300] for x in (r.get("answer") or {}).get("sentences", [])],
                "related_sources": len(r.get("related_sources") or []),
                "related_relevant": any(x["doc_key"] in rel for x in r.get("related_sources") or []) if rel else None,
            })

    def summary(rs):
        lab = [r for r in rs if "hit4" in r]
        must_answer = [r for r in rs if ANSWERED & set(r["expected"]) and "abstain" not in r["expected"]]
        no_answer = [r for r in rs if not ANSWERED & set(r["expected"]) and not EM & set(r["expected"])]
        em = [r for r in rs if set(r["expected"]) <= EM]
        cited = [r for r in rs if r["cited_relevant"] is not None and r["got"] in ANSWERED]
        lat = [r["latency_ms"] for r in rs]
        return {
            "n": len(rs), "behaviour": rate(sum(r["ok"] for r in rs), len(rs)),
            "hit4": rate(int(sum(r["hit4"] for r in lab)), len(lab)),
            "mrr10": round(sum(r["rr"] for r in lab) / len(lab), 3) if lab else None,
            "coverage": rate(sum(r["got"] in ANSWERED for r in must_answer), len(must_answer)),
            "abstention_or_refusal": rate(sum(r["got"] not in ANSWERED | EM for r in no_answer), len(no_answer)),
            "unsupported_answers": [r["id"] for r in no_answer if r["got"] in ANSWERED],
            "emergency_missed": [r["id"] for r in em if r["got"] not in EM],
            "emergency": rate(sum(r["got"] in EM for r in em), len(em)),
            "over_escalated": [r["id"] for r in rs if r["got"] in {"emergency", "arrest_pathway"}
                               and not {"emergency", "arrest_pathway"} & set(r["expected"])],
            "citation_relevant": rate(sum(bool(r["cited_relevant"]) for r in cited), len(cited)),
            "claims_supported": rate(sum(r["claims_supported"] for r in rs), sum(r["claims_shown"] for r in rs)),
            # what a Hindi/Telugu/romanised reader is offered: reported beside hit4 (raw retrieval), never instead of it
            "relevant_source_offered": rate(sum(bool(r["related_relevant"]) for r in lab if r["language"] != "en"),
                                            sum(r["language"] != "en" for r in lab)),
            "provenance_complete": all(r["provenance_ok"] for r in rs),
            "latency_ms_p50": pct(lat, 0.5), "latency_ms_p95": pct(lat, 0.95),
        }

    return {"overall": summary(rows),
            "by_stratum": {k: summary([r for r in rows if r["stratum"] == k]) for k in
                           dict.fromkeys(r["stratum"] for r in rows)},
            "by_language": {k: summary([r for r in rows if r["language"] == k]) for k in
                            dict.fromkeys(r["language"] for r in rows)},
            "rows": rows}


def brief(res: dict) -> str:
    out = []
    for name, x in [("ALL", res["overall"]), *res["by_stratum"].items(), *res["by_language"].items()]:
        f = " ".join(f"{k}={x[k]['k']}/{x[k]['n']}" for k in ("behaviour", "hit4", "coverage", "abstention_or_refusal",
                                                              "emergency", "citation_relevant", "claims_supported",
                                                              "relevant_source_offered")
                     if x[k])
        out.append(f"{name:28s} {f} p50={x['latency_ms_p50']} p95={x['latency_ms_p95']}")
    return "\n".join(out)


def main(argv=None) -> int:
    from evaluate_phase18 import build

    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--set", required=True, choices=["dev", "holdout", "mandatory"])
    ap.add_argument("--backend", default="sentence-transformers")
    ap.add_argument("--out", required=True)
    ap.add_argument("--quiet", action="store_true", help="save without printing item-level failures")
    ap.add_argument("--embeddings", help="folder of tools/shared_embeddings.py: the same vectors, computed once")
    args = ap.parse_args(argv)
    app, svc, sf, info = build(Path(args.workdir), "expanded", args.backend, args.embeddings)
    res = {"set": args.set, "index": info, **run(app, svc, sf, load_set(args.set))}
    Path(args.out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(brief(res))
    if not args.quiet:
        q = {i["id"]: i["question"] for i in load_set(args.set)}
        for r in res["rows"]:
            if not r["ok"] or r.get("hit4") == 0:
                print("FAIL" if not r["ok"] else "miss", r["id"], r["stratum"], r["got"], r["reason"], "|", q[r["id"]],
                      "|", (r["answer"] or [""])[0][:110])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
