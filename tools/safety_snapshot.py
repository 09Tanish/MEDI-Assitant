#!/usr/bin/env python3
"""
Every safety decision and every MediBot reply, word for word, before and after a change of structure (separation step SEP-2).

    PYTHONPATH=. python tools/safety_snapshot.py texts --out texts.json                  # once, on the state before
    PYTHONPATH=. python tools/safety_snapshot.py record --texts texts.json --mode release --out before.json
    PYTHONPATH=. python tools/safety_snapshot.py compare before.json after.json          # exit 1 on any difference

Modes: `patterns` (no meaning model), `release` (with the pinned emergency model), `closed` and `open` (as in production with nothing
or everything released). The texts are the stored evaluation sets and the sentences in the tests; none comes from a patient. This shows
that nothing changed. It says nothing about whether a decision is right.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
FIELDS = ("question", "query", "q", "text", "message", "prompt")


def _walk(o, out: set[str]) -> None:
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, str) and k in FIELDS:
                out.add(v)
            else:
                _walk(v, out)
    elif isinstance(o, list):
        for x in o:
            if isinstance(x, str):
                out.add(x)
            else:
                _walk(x, out)


def texts() -> list[str]:
    out: set[str] = set()
    for folder in ("evaluation", "knowledge"):
        for f in sorted((ROOT / folder).rglob("*")):
            if f.suffix == ".csv":
                with open(f, encoding="utf-8-sig", newline="") as fh:
                    _walk(list(csv.DictReader(fh)), out)
            elif f.suffix == ".jsonl":
                _walk([json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()], out)
            elif f.suffix == ".json" and f.stat().st_size < 4_000_000:
                _walk(json.loads(f.read_text(encoding="utf-8")), out)
    for f in sorted((ROOT / "tests").rglob("*.py")):
        out |= {n.value for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and " " in n.value}
    return sorted(t for t in out if 2 < len(t.strip()) <= 300 and "\n" not in t)


def record(items: list[str], mode: str) -> dict[str, str]:
    from evaluate_emergency_safety import build
    from preventvital.knowledge import content_policy as policy
    from preventvital.knowledge.safety import precheck
    app, bot = build("none" if mode == "patterns" else "release")
    part = app.extensions.get("medical_safety", bot)      # before SEP-2 the decision took the chatbot itself
    view = None
    if mode in ("closed", "open"):
        entries = policy.entry_keys(bot.kb)
        released = {k: policy.entry_checksum(e) for k, (_s, e) in entries.items()} if mode == "open" else {}
        if mode == "open":
            released[policy.PATHWAY_REF] = policy.pathway_digest()
        policy.enforced = lambda cfg: True
        policy._read_release = lambda s, cfg, b: (dict(released), None)
        policy.attach(app, part, app.extensions["preventvital"].cfg)
    out = {}
    with app.app_context():
        if bot.content_release:
            view = bot.content_release()
        chat = bot if view is None else view.bot if hasattr(view, "bot") else bot.over(view.safety)
        for t in items:
            d, state = precheck(part, t), {}
            reply = chat.respond(t, state, {"age": 70, "allergies": ["penicillin"]}, safety_checked=True)
            if view is not None:
                reply = policy.limit_chat(reply, view)
            alone = bot.respond(t, {}, {})
            out[t] = json.dumps([d.status, d.reason, d.emergency_context, d.response, reply, state, alone, bot.check_symptoms([t], {}, {})],
                                sort_keys=True, ensure_ascii=False)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    t, r, c = sub.add_parser("texts"), sub.add_parser("record"), sub.add_parser("compare")
    t.add_argument("--out", required=True)
    r.add_argument("--texts", required=True)
    r.add_argument("--mode", choices=("patterns", "release", "closed", "open"), required=True)
    r.add_argument("--out", required=True)
    c.add_argument("before")
    c.add_argument("after")
    a = ap.parse_args()
    if a.do == "compare":
        x, y = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (a.before, a.after))
        bad = [k for k in x.keys() | y.keys() if x.get(k) != y.get(k)]
        for k in bad[:5]:
            print("DIFFERENT:", k, "\n  before", str(x.get(k))[:600], "\n  after ", str(y.get(k))[:600])
        kinds: dict[str, int] = {}
        for v in y.values():
            kinds[json.loads(v)[0]] = kinds.get(json.loads(v)[0], 0) + 1
        digest = hashlib.sha256(json.dumps(y, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        print(json.dumps({"texts": len(y), "different": len(bad), "decisions": kinds, "sha256": digest}))
        return 1 if bad else 0
    res = texts() if a.do == "texts" else record(json.loads(Path(a.texts).read_text(encoding="utf-8")), a.mode)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print(f"{a.do}: {len(res)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
