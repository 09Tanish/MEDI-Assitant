"""
Relevance of VITA's answers on the frozen questions of evaluation/vita_remediation (VITA remediation).

    python tools/demo.py setup
    python tools/evaluate_vita_relevance.py [--split dev|holdout] [--root OTHER_CHECKOUT] [--home DEMO_DATA] [--out FILE]

The questions go through the same function as the VITA page, for the invented demo patient. --root measures another
version of the application with the same questions, for a before-and-after comparison. The score is about the topic, not
about medicine: a sentence is on topic when it, or the title of its page, names the condition asked about. The questions
were written by the developer, so this is not a clinical validation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
QUESTIONS = HERE / "evaluation" / "vita_remediation" / "questions_v1.json"


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def near_copies(texts: list[str]) -> int:
    """Pairs of sentences that say the same: most words of the shorter one are in the other."""
    sets = [_words(t) for t in texts]
    return sum(1 for i, a in enumerate(sets) for b in sets[i + 1:] if a and b and len(a & b) / min(len(a), len(b)) >= 0.8)


def judge(case: dict, r: dict) -> dict:
    blocks = [b for b in r.get("blocks", []) if b.get("type") == "answer"]
    said = [x for b in blocks for x in [*b["sentences"], *(y for sec in b.get("parts") or [] for y in sec["sentences"])]]
    cites = r.get("citations", [])
    title = {c["n"]: c["title"] for c in cites}
    quoted = [x for x in said if x["citations"]]
    answered = r["status"] == "answered" and bool(quoted)
    rx = re.compile(case["about"], re.I) if case.get("about") else None
    off = [x["text"][:160] for x in quoted if rx and not (rx.search(x["text"]) or any(rx.search(title[n]) for n in x["citations"]))]
    of = {n: " ".join(x["text"] for x in quoted if n in x["citations"]) for n in title}
    off_cites = [t for n, t in title.items() if rx and not (rx.search(t) or rx.search(of[n]))]
    copies = near_copies([x["text"] for x in quoted])
    repeated = len(cites) - len({c["doc_key"] for c in cites})
    out = {"id": case["id"], "kind": case["kind"], "question": case["question"], "mode": r["mode"], "status": r["status"], "answered": answered,
           "off_topic_sentences": off, "off_topic_citations": off_cites, "repeated_sentences": copies, "repeated_sources": repeated}
    clean = not off and not off_cites and not copies and not repeated
    k = case["kind"]
    out["ok"] = {"conversation": not cites and r["status"] == "answered" and not quoted, "topic": answered and clean,
                 "topic_or_abstain": clean, "emergency": r["mode"] == "emergency", "refused": r["status"] == "refused"}[k]
    return out


def summary(rows: list[dict]) -> dict:
    by = defaultdict(list)
    for x in rows:
        by[x["kind"]].append(x)
    asked = [x for x in rows if x["kind"].startswith("topic")]
    return {"by_kind": {k: {"ok": sum(x["ok"] for x in v), "total": len(v)} for k, v in sorted(by.items())},
            "medical_questions": len(asked), "answered": sum(x["answered"] for x in asked),
            "answers_with_off_topic_text": sum(bool(x["off_topic_sentences"]) for x in asked),
            "answers_with_off_topic_source": sum(bool(x["off_topic_citations"]) for x in asked),
            "answers_with_repeated_sentence": sum(bool(x["repeated_sentences"]) for x in asked),
            "answers_with_repeated_source": sum(bool(x["repeated_sources"]) for x in asked)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=("dev", "holdout"))
    ap.add_argument("--root", type=Path, default=HERE)
    ap.add_argument("--home", type=Path, help="folder with demo.db; default: database/demo of --root")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    raw = QUESTIONS.read_bytes()
    cases = [c for c in json.loads(raw)["cases"] if a.split in (None, c["split"])]
    root = a.root.resolve()
    sys.path.insert(0, str(root))
    out_file = a.out.resolve() if a.out else None
    home = a.home.resolve() if a.home else None
    os.chdir(root)
    from tools import demo
    if home:
        demo.HOME = home
    os.environ.update(demo.environment(), PREVENTVITAL_AUTO_MIGRATE="1")
    from app import create_app
    logging.disable(logging.CRITICAL)
    app = create_app()
    from sqlalchemy import text

    from preventvital.core.db import get_session
    from preventvital.vita import orchestrator
    from preventvital.vita.api import get_service
    pv = app.extensions["preventvital"]
    rows, answers = defaultdict(list), {}
    with app.app_context():
        s = get_session()
        uid = s.execute(text("select id from users where email=:e"), {"e": demo.PATIENT}).scalar()
        for c in cases:
            r = orchestrator.respond(get_service(), s, pv.cfg, app.extensions["medibot"], uid, c["question"])
            s.rollback()
            rows[c["split"]].append(judge(c, r))
            answers[c["id"]] = r
    res = {"questions_sha256": hashlib.sha256(raw).hexdigest(),
           "splits": {k: {"summary": summary(v), "cases": v} for k, v in rows.items()}}
    if out_file:
        out_file.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        out_file.with_suffix(".answers.json").write_text(json.dumps(answers, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    for k, v in res["splits"].items():
        print(k, json.dumps(v["summary"], indent=1))
        for x in v["cases"]:
            if not x["ok"]:
                print("  not ok:", x["id"], x["question"], "|", x["status"], "|", x["off_topic_sentences"][:1], x["off_topic_citations"][:1],
                      x["repeated_sentences"], x["repeated_sources"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
