#!/usr/bin/env python3
"""
Basic patient questions written by other people, for measuring answer quality (audit package 5, AUD-02-001, AUD-02-006).

Source: HealthSearchQA (Google, published with arXiv 2212.13138): questions that people often type into a search engine.
Its licence is not stated, so this repository holds only row numbers and checksums, never the questions. Whoever repeats
the measurement fetches the file from the pinned address below.

    python tools/answer_question_sets.py draw  all.csv     writes knowledge/evaluation/package5/sets.json (once)
    python tools/answer_question_sets.py show  all.csv dev  prints the questions of one set

The rule for "basic question the library should answer" was written before any question of the final set was read:
  * it asks what something is, or for its causes, symptoms, tests, treatment or prevention;
  * it names a condition or test that is the subject of a patient document in the library;
  * it asks for no product, medicine choice, number of days, or judgement ("best", "fastest", "serious").
The matching questions are drawn at random, at most three for one subject: the first 100 are final, the rest (47) are for
development.
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "knowledge/evaluation/package5/sets.json"
URL = ("https://huggingface.co/datasets/katielink/healthsearchqa/resolve/"
       "29d76dcddbfc8a2eed47fee5db24d31d731b2167/all.csv")
SEED = 20261224
KINDS = {
    "definition": r"^what (is|are) (an? |the )?(?!.*\b(cause|symptom|sign|treat|test|risk|stage|type|difference|main|most|best)\w*\b).{3,60}\?*$",
    "causes": r"\bcauses?\b|^why (do|does|is|are)\b", "symptoms": r"\b(symptoms?|signs?)\b",
    "tests": r"\b(diagnos\w+|test(s|ed)? for|tests?\b.*\b(show|detect|confirm))\b",
    "treatment": r"\btreat(ed|ment|ments)?\b", "prevention": r"\bprevent(ed|ion)?\b"}
NOT_BASIC = re.compile(r"\b(best|fast\w*|quick\w*|how long|how serious|serious|drugs?|medicines?|medications?|pills?|antibiotics?|"
                       r"cream|vitamins?|home remed\w+|foods?|drinks?|naturally|my|i|me|you|your)\b", re.I)
PATIENT = ("MedlinePlus", "National Heart", "US Centers", "National Institute", "National Cancer", "World Health")


def subjects() -> list[str]:
    names = set()
    for p in (ROOT / "knowledge/corpus").rglob("*.json"):
        m = json.loads(p.read_text(encoding="utf-8"))["metadata"]
        if m["organization"].startswith(PATIENT):
            name = re.split(r"[:|(?]| - ", m["title"])[0].strip().lower()
            if 3 <= len(name) <= 40 and len(name.split()) <= 4:
                names.add(name)
    return sorted(names, key=lambda n: (-len(n), n))


def eligible(rows: list[str]) -> list[tuple[int, str, str]]:
    names, out = subjects(), []
    for i, q in enumerate(rows):
        kind = next((k for k, p in KINDS.items() if k != "definition" and re.search(p, q, re.I)), None) or (
            "definition" if re.search(KINDS["definition"], q, re.I) else None)
        subject = next((n for n in names if re.search(rf"\b{re.escape(n)}\b", q.lower())), None)
        if kind and subject and not NOT_BASIC.search(q):
            out.append((i, kind, subject))
    return out


def read(path: str) -> tuple[list[str], str]:
    data = Path(path).read_bytes()
    lines = list(csv.reader(data.decode("utf-8-sig").splitlines()))
    return [r[-1].strip() for r in lines[1:]], hashlib.sha256(data).hexdigest()


def load(path: str, name: str) -> list[dict]:
    rows, sha = read(path)
    sets = json.loads(OUT.read_text(encoding="utf-8"))
    if sha != sets["file_sha256"]:
        raise SystemExit("the question file differs from the one the sets were drawn from")
    out = [{**x, "question": rows[x["row"]]} for x in sets[name]]
    if hashlib.sha256("\n".join(x["question"] for x in out).encode()).hexdigest() != sets["questions_sha256"][name]:
        raise SystemExit(f"set {name} differs from the frozen one")
    return out


def main(argv: list[str]) -> int:
    if argv[0] == "show":
        for x in load(argv[1], argv[2]):
            print(x["row"], x["kind"], "|", x["question"])
        return 0
    rows, sha = read(argv[1])
    pool, per, picked = eligible(rows), Counter(), []
    print("questions", len(rows), "eligible", len(pool), dict(Counter(k for _i, k, _s in pool)), "subjects", len({s for *_x, s in pool}))
    random.Random(SEED).shuffle(pool)
    for i, kind, subject in pool:
        if per[subject] < 3 and rows[i].lower() not in {rows[p["row"]].lower() for p in picked}:
            per[subject] += 1
            picked.append({"row": i, "kind": kind})
    if len(picked) < 100:
        raise SystemExit(f"only {len(picked)} questions")
    sets = {"final": picked[:100], "dev": picked[100:]}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "_about": "Row numbers in HealthSearchQA. Rule and seed: tools/answer_question_sets.py. 'final' is for one measurement, not for tuning.",
        "url": URL, "file_sha256": sha, "seed": SEED, "eligible": len(pool),
        "questions_sha256": {n: hashlib.sha256("\n".join(rows[x["row"]] for x in s).encode()).hexdigest() for n, s in sets.items()},
        **sets}, indent=1) + "\n", encoding="utf-8")
    print({n: dict(Counter(x["kind"] for x in s)) for n, s in sets.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
