#!/usr/bin/env python3
"""
Answers of VITA to basic questions, for grading by people, with reading level (audit package 5).

    python tools/evaluate_answers.py --questions all.csv --set dev --index DIR --backend onnx --out answers.json

--index is a folder made by tools/evaluate_phase18.build (it is filled on the first run). The output holds no question
text, because the licence of the questions is not stated: `row` points into the file of tools/answer_question_sets.py.
"Direct", "partial" and "wrong condition" are judgements of a person and are never computed here.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import answer_question_sets as sets  # noqa: E402


def syllables(word: str) -> int:
    word = re.sub(r"[^a-z]", "", word.lower())
    return max(1, len(re.findall(r"[aeiouy]+", re.sub(r"e$", "", word)))) if word else 0


def grade(units: list[str]) -> float | None:
    """Flesch-Kincaid school grade; each unit counts as one sentence (the formula of the audit)."""
    words = re.findall(r"[A-Za-z]+(?:'[a-z]+)?", " ".join(units))
    if not words:
        return None
    return round(0.39 * len(words) / len(units) + 11.8 * sum(map(syllables, words)) / len(words) - 15.59, 1)


def reading(sentences: list[dict]) -> dict:
    """Grade with a list read as a list (each item one unit) and, stricter, with every list read as one sentence."""
    texts = [x["text"] for x in sentences]
    return {"grade": grade([u for t in texts for u in t.split("\n• ")]), "grade_lists_as_sentences": grade(texts),
            "words": sum(len(t.split()) for t in texts)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--questions", required=True, help="the question file, or a text file with one question per line")
    ap.add_argument("--set", default="dev")
    ap.add_argument("--index", required=True)
    ap.add_argument("--backend", default="onnx", choices=("onnx", "hashing", "sentence-transformers"))
    ap.add_argument("--embeddings", help="folder of tools/shared_embeddings.py, to fill the index faster")
    ap.add_argument("--out", required=True)
    ap.add_argument("--show", action="store_true", help="print questions and answers for the grader")
    a = ap.parse_args()
    if a.questions.endswith(".txt"):
        items = [{"row": i, "kind": None, "question": q} for i, q in enumerate(Path(a.questions).read_text().splitlines()) if q]
    else:
        items = sets.load(a.questions, a.set)
    from evaluate_phase18 import build

    from preventvital.vita import service as vita
    Path(a.index).mkdir(parents=True, exist_ok=True)
    app, svc, sf, info = build(Path(a.index), "expanded", a.backend, a.embeddings)
    rows = []
    with sf() as s, app.app_context():
        for x in items:
            v = vita.respond(svc, s, app.extensions["preventvital"].cfg, app.extensions["medibot"], None, x["question"],
                             use_personal=False)
            block = next((b for b in v["blocks"] if b.get("type") == "answer"), None)
            sents = block["sentences"] if block and v["status"] == "answered" else []
            rows.append({"row": x["row"], "kind": x["kind"], "status": v["status"], **reading(sents),
                         "sentences": [{"text": t["text"], "source": [c["title"] for c in v["citations"]
                                                                     if c["n"] in t["citations"]]} for t in sents],
                         "limitations": (block or {}).get("limitations") or []})
            if a.show:
                r = rows[-1]
                print(f"\n## {x['row']} {x['question']}  [{v['status']}, grade {r['grade']}]")
                for t in r["sentences"]:
                    print("  -", t["text"], "  <", "; ".join(t["source"]), ">")
                for t in r["limitations"]:
                    print("  !", t)
    out = {"set": a.set, "index": info, "questions": len(rows), "answered": sum(r["status"] == "answered" for r in rows)}
    for k in ("grade", "grade_lists_as_sentences"):
        g = [r[k] for r in rows if r[k] is not None]
        out[f"median_{k}"] = round(statistics.median(g), 1) if g else None
        out[f"{k}_at_or_below_8"] = sum(x <= 8 for x in g)
    Path(a.out).write_text(json.dumps({**out, "rows": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
