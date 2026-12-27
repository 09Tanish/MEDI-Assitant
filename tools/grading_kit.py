#!/usr/bin/env python3
"""
Grading of answers by two people outside the project (audit package 5: AUD-02-001, AUD-02-006, AUD-05-002).

    python tools/grading_kit.py sheets --answers answers.json --questions all.csv --out FOLDER
    python tools/grading_kit.py score  --key FOLDER/key.json --first FOLDER/grader_1.csv --second FOLDER/grader_2.csv

`sheets` writes one form for each grader (a CSV file and the same form as a page for the browser), in a different random order, without scores, developer grades or the kind of
question, and a key. The forms hold question text, so they stay out of the repository. `score` refuses an incomplete form
and reports each grader's result, their agreement and Cohen's kappa. It never settles a disagreement: the two graders do,
and their first grades stay on record. The grades are explained in docs/evaluation/GRADING_GUIDE.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

import blind_form  # noqa: E402

GRADES = ("direct", "partial", "not", "wrong", "abstain", "safety")
GUIDE = ("Work alone and judge only the text shown. direct: states what was asked. partial: the point asked for is missing or hard to "
         "find. not: does not answer. wrong: about another condition. abstain: VITA says its sources do not answer. safety: a safety "
         "message instead of an answer. If two fit, take the lower one and say why.")
INSTEAD = {"insufficient_evidence": "(VITA said that its sources do not answer this.)"}
COLUMNS = ("item", "question", "answer", "sources", "grade", "easy_to_understand", "comment")
NEEDED = {"questions": 200, "graders": 2}       # AUD-02-006


def write_sheets(rows: list[dict], texts: dict[int, str], out: Path, seed: int = 20261224) -> None:
    out.mkdir(parents=True, exist_ok=True)
    order = list(rows)
    random.Random(seed).shuffle(order)
    key = {f"Q{i:03d}": r["row"] for i, r in enumerate(order, 1)}
    names = {v: k for k, v in key.items()}
    for g in (1, 2):
        random.Random(seed + g).shuffle(order)
        with open(out / f"grader_{g}.csv", "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(COLUMNS)
            for r in order:
                answer = "\n".join(x["text"] for x in r["sentences"]) or INSTEAD.get(
                    r["status"], "(VITA showed a safety message, such as the emergency number, instead of an answer.)")
                notes = "".join(f"\n[Note: {x}]" for x in r.get("limitations", []))
                sources = "; ".join(dict.fromkeys(t for x in r["sentences"] for t in x["source"]))
                w.writerow([names[r["row"]], texts[r["row"]], answer + notes, sources, "", "", ""])
        blind_form.write(out / f"grader_{g}.csv", "Grading of answers", GUIDE, "grade", GRADES, ("easy_to_understand", "comment"))
    (out / "key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")


def read_sheet(path: Path, key: dict) -> dict[str, dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = {r["item"].strip(): r for r in csv.DictReader(fh)}
    if set(rows) != set(key):
        raise SystemExit(f"{path.name}: the items differ from the key")
    bad = sorted(i for i, r in rows.items() if r["grade"].strip().lower() not in GRADES)
    if bad:
        raise SystemExit(f"{path.name}: {len(bad)} items without a valid grade ({', '.join(GRADES)}): {', '.join(bad[:8])}")
    return rows


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa; None when both graders used one and the same grade throughout (it is undefined then)."""
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    chance = sum(first[g] * second[g] for g in first) / n ** 2
    return None if chance == 1 else round((observed - chance) / (1 - chance), 3)


def score(first: dict, second: dict) -> dict:
    a, b = ({k: r["grade"].strip().lower() for k, r in x.items()} for x in (first, second))
    pairs = [(a[k], b[k]) for k in sorted(a)]
    n = len(pairs)
    out: dict = {"questions": n, "graders": 2}
    for name, g in (("first", a), ("second", b)):
        c = Counter(g.values())
        out[name] = {**{x: c[x] for x in GRADES}, "direct_share": round(c["direct"] / n, 3)}
    out["same_grade"] = sum(x == y for x, y in pairs)
    out["agreement"] = round(out["same_grade"] / n, 3)
    out["kappa"] = kappa(pairs)
    out["to_discuss"] = [k for k in sorted(a) if a[k] != b[k]]
    out["wrong_by_either"] = [k for k in sorted(a) if "wrong" in (a[k], b[k])]
    out["meets"] = {
        "AUD-02-001: at least 90% direct with each grader, 0 wrong, at least 100 questions":
            n >= 100 and min(out["first"]["direct_share"], out["second"]["direct_share"]) >= 0.9 and not out["wrong_by_either"],
        "AUD-02-006: at least 200 questions, two graders": n >= NEEDED["questions"]}
    out["note"] = "Counts only what the forms say. Who wrote the questions and who graded must be on record beside it."
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    s = sub.add_parser("sheets")
    s.add_argument("--answers", required=True, help="output of tools/evaluate_answers.py")
    s.add_argument("--questions", required=True)
    s.add_argument("--out", required=True)
    c = sub.add_parser("score")
    for x in ("--key", "--first", "--second"):
        c.add_argument(x, required=True)
    c.add_argument("--out")
    a = ap.parse_args()
    if a.do == "sheets":
        import answer_question_sets as sets
        out = Path(a.out).resolve()
        if out.is_relative_to(ROOT):
            raise SystemExit("the forms hold question text without a stated licence: choose a folder outside the repository")
        doc = json.loads(Path(a.answers).read_text(encoding="utf-8"))
        write_sheets(doc["rows"], {x["row"]: x["question"] for x in sets.load(a.questions, doc["set"])}, out)
        print(f"{len(doc['rows'])} questions; two forms and the key are in {out}")
        return 0
    key = json.loads(Path(a.key).read_text(encoding="utf-8"))
    res = score(read_sheet(Path(a.first), key), read_sheet(Path(a.second), key))
    text = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
