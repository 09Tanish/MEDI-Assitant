#!/usr/bin/env python3
"""
Which sources stand behind the answers to basic questions, so that clinicians review those first (audit package 7,
AUD-02-002).

    python tools/priority_sources.py run   --index DIR --part 1/3 --out part1.json     (parts can run side by side)
    python tools/priority_sources.py merge part1.json part2.json part3.json

Four questions for each condition of the coverage list: what it is, symptoms, causes, prevention. They are the
developer's questions: nobody has used the service, so there are no figures on what people really ask. The order is an
order of work, not a judgement of quality, and it approves nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from preventvital.knowledge.profiles import CONDITIONS  # noqa: E402

OUT = ROOT / "knowledge" / "review" / "priority_sources.json"
FORMS = ("What is {}?", "What are the symptoms of {}?", "What causes {}?", "How can {} be prevented?")


def questions() -> list[str]:
    names = [name.split(" (")[0] for name, _c, _t in CONDITIONS.values()]
    names = [n if n.split()[0].isupper() else n[0].lower() + n[1:] for n in names]
    return [form.format(n) for n in names for form in FORMS]


def run(index: str, part: str, backend: str) -> list[dict]:
    from evaluate_phase18 import build

    from preventvital.vita import service as vita
    i, n = map(int, part.split("/"))
    app, svc, sf, _info = build(Path(index), "expanded", backend)
    rows = []
    with sf() as s, app.app_context():
        for q in questions()[i - 1::n]:
            v = vita.respond(svc, s, app.extensions["preventvital"].cfg, app.extensions["medibot"], None, q, use_personal=False)
            block = next((b for b in v["blocks"] if b.get("type") == "answer"), None)
            used = {c for x in block["sentences"] for c in x["citations"]} if block and v["status"] == "answered" else set()
            rows.append({"question": q, "status": v["status"],
                         "sources": sorted({c["doc_key"] for c in v["citations"] if c["n"] in used})})
    return rows


def merge(rows: list[dict]) -> dict:
    """Sources in the order that makes the most answers fully reviewed soonest: each step takes the source that completes
    most answers, then the one used most."""
    if sorted(r["question"] for r in rows) != sorted(questions()):
        raise SystemExit("the parts do not hold every question exactly once")
    answered = [set(r["sources"]) for r in rows if r["sources"]]
    used = Counter(k for a in answered for k in a)
    order: list[dict] = []
    done: set[str] = set()
    while len(done) < len(used):
        completes = Counter(next(iter(left)) for a in answered if len(left := a - done) == 1)
        key = min(used.keys() - done, key=lambda k: (-completes[k], -used[k], k))
        done.add(key)
        order.append({"doc_key": key, "answers_that_use_it": used[key], "answers_fully_covered_so_far": sum(a <= done for a in answered)})
    return {"_about": "Sources behind the answers to basic questions, in the order proposed for clinical review. Made by "
                      "tools/priority_sources.py from the developer's own questions (four for each condition), not from use by "
                      "people. An order of work: it judges no source and approves nothing.",
            "questions": len(rows), "by_status": dict(sorted(Counter(r["status"] for r in rows).items())),
            "answered_with_sources": len(answered), "sources": order}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--index", required=True, help="a folder made by tools/evaluate_phase18.build")
    r.add_argument("--part", default="1/1")
    r.add_argument("--backend", default="onnx")
    r.add_argument("--out", required=True)
    m = sub.add_parser("merge")
    m.add_argument("parts", nargs="+")
    a = ap.parse_args()
    if a.cmd == "run":
        Path(a.out).write_text(json.dumps(run(a.index, a.part, a.backend), indent=1) + "\n", encoding="utf-8")
        return 0
    result = merge([x for p in a.parts for x in json.loads(Path(p).read_text(encoding="utf-8"))])
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(result["by_status"], result["answered_with_sources"], "answers from", len(result["sources"]), "sources")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
