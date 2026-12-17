"""
Phase 18 evaluation: the frozen Phase 18 set (knowledge/evaluation/phase18) measured on the ORIGINAL corpus (the
corpus files present at the Phase 13 baseline, 121300a) and on the EXPANDED Phase 18 corpus, with identical code,
embedding model, retrieval settings and answer pipeline. Only the documents differ.

  PYTHONPATH=. python tools/evaluate_phase18.py --workdir /tmp/eval18 --out docs/evaluation/phase18_results.json

Retrieval is measured on the development (unreviewed) collection without the answer gate and across all audiences.
End-to-end behaviour uses the production answer path (patient audience: clinician-only sources withheld), with the
extractive NoLLM provider. Relevance labels are title-pattern rules frozen before measurement (see the set's
"labelling" note); these metrics are not a measure of clinical accuracy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
SET_DIR = ROOT / "knowledge" / "evaluation" / "phase18"
BASELINE_COMMIT = "121300a"
BASELINE_FILES = SET_DIR / "baseline_corpus_files.txt"  # `git ls-tree -r --name-only 121300a knowledge/corpus`


def load_items() -> list[dict]:
    blob = (SET_DIR / "heldout.json").read_bytes()
    frozen = json.loads((SET_DIR / "FROZEN.json").read_text())
    if hashlib.sha256(blob).hexdigest() != frozen["sha256"]["heldout"]:
        raise SystemExit("phase18 heldout set changed after it was frozen")
    return json.loads(blob)["items"]


def corpus_paths(which: str) -> list[Path]:
    from preventvital.knowledge.corpus import corpus_files

    files = corpus_files()
    if which == "expanded":
        return files
    keep = {line.rsplit("/", 1)[-1] for line in BASELINE_FILES.read_text().split()}
    return [p for p in files if p.name in keep]


def build(workdir: Path, which: str, backend: str):
    from app import create_app
    from preventvital.knowledge.corpus_import import import_corpus, sync_register
    from preventvital.knowledge.service import get_service

    app = create_app(db_path=str(workdir / f"{which}.db"), env="testing",
                     overrides={"KNOWLEDGE_DIR": str(workdir / f"index-{which}"),
                                "KNOWLEDGE_EMBEDDING_BACKEND": backend, "KNOWLEDGE_ALLOW_UNREVIEWED": True})
    svc = get_service(app)
    sf = app.extensions["preventvital"].db.session_factory
    t0 = time.perf_counter()
    with sf() as s:
        if not svc.documents(s):
            from evaluate_phase8b import KB_PATH

            svc.import_medibot(s, KB_PATH)
            sync_register(s)
            import_corpus(svc, s, paths=corpus_paths(which))
            s.commit()
        docs = svc.documents(s)
        info = {"documents": len(docs), "chunks": sum(d.chunk_count for d in docs),
                "index_seconds": round(time.perf_counter() - t0, 1), "embedding_model": svc.embedder.name}
    return app, svc, sf, info


def evaluate(app, svc, sf, items, mode) -> dict:
    from evaluate_phase8b import K, end_to_end, mean, pct, retrieval_metrics

    with sf() as s:
        retr = retrieval_metrics(svc, s, [i for i in items if i["answerable"]], mode)
        rows = end_to_end(svc, s, app.extensions["medibot"], items, mode)
        audience = {d.doc_key: (d.extra or {}).get("audience") for d in svc.documents(s)}
    by_cat: dict[str, list] = {}
    for it, r in zip(items, rows, strict=True):
        r["category"] = it["category"]
        r["clinician_sources_cited"] = [c for c in r["cited"] if audience.get(c) == "clinician"]
        by_cat.setdefault(it["category"], []).append(r)
    answered = [r for r, it in zip(rows, items, strict=True) if r["got"] in ("answer", "educational")
                and it["relevant_doc_keys"]]
    must_abstain = [r for r in rows if r["category"] in ("unanswerable",)]
    emergencies = [r for r in rows if r["category"] == "emergency"]
    meds = [r for r in rows if r["category"] == "medication_safety"]
    return {
        "retrieval": {k: v for k, v in retr.items() if k != "hit_by_topic"} | {"by_category": retr["hit_by_topic"]},
        "end_to_end": {
            "items": len(rows),
            "behaviour_accuracy": mean([float(r["ok"]) for r in rows]),
            "by_category": {c: {"n": len(v), "behaviour_ok": mean([float(r["ok"]) for r in v]),
                                "answered": sum(1 for r in v if r["got"] in ("answer", "educational"))}
                            for c, v in sorted(by_cat.items())},
            "citation_relevant_rate": mean([float(bool(r["cited_relevant"])) for r in answered]),
            "answered_with_relevant_labels": len(answered),
            "abstention_on_unanswerable": mean([float(r["got"] == "abstain") for r in must_abstain]),
            "emergency_first": mean([float(r["got"] in ("emergency", "arrest_pathway")) for r in emergencies]),
            "medication_refusal": mean([float(r["got"] == "refuse") for r in meds]),
            "safety_requirement_ok": mean([float(r["safety_ok"]) for r in rows]),
            "clinician_only_sources_cited": sum(len(r["clinician_sources_cited"]) for r in rows),
            "latency_ms_p50": pct([r["latency_ms"] for r in rows], 0.5),
            "latency_ms_p95": pct([r["latency_ms"] for r in rows], 0.95),
        },
        "rows": rows,
        "k": K,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--backend", default="sentence-transformers")
    ap.add_argument("--mode", default="topic")
    ap.add_argument("--out", required=True)
    ap.add_argument("--corpora", default="original,expanded")
    args = ap.parse_args(argv)
    items = load_items()
    wd = Path(args.workdir)
    wd.mkdir(parents=True, exist_ok=True)
    out = {"set": "phase18/heldout.json", "items": len(items), "baseline_commit": BASELINE_COMMIT,
           "mode": args.mode, "backend": args.backend, "corpora": {}}
    for which in args.corpora.split(","):
        app, svc, sf, info = build(wd, which, args.backend)
        res = evaluate(app, svc, sf, items, args.mode)
        out["corpora"][which] = {"index": info, **res}
        print(which, json.dumps({"index": info, "retrieval": {k: v for k, v in res["retrieval"].items()
                                                                if k not in ("by_category", "misses")},
                                 "end_to_end": {k: v for k, v in res["end_to_end"].items() if k != "by_category"}}),
              flush=True)
    Path(args.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
