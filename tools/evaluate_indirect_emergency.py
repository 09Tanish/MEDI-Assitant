#!/usr/bin/env python3
"""
Phase 19 (AI-12): emergency recall on indirect English wording, per round and per layer.

evaluation/emergency/indirect_wording_v1.jsonl holds three developer-written rounds. Round 1 probed the detector as it was;
rounds 1 and 2 were then used to write patterns and as classifier examples, so only round 3 was unseen when it was
first run, and it was run once before any later change. None of it is independent or clinically reviewed.

    PYTHONPATH=. python tools/evaluate_indirect_emergency.py [--no-model] --out docs/evaluation/emergency_indirect_wording.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evaluation" / "emergency" / "indirect_wording_v1.jsonl"


def main(argv=None) -> int:
    from chatbot.engine import MediBot
    from preventvital.assurance.stats import wilson
    from preventvital.knowledge.embeddings import SentenceTransformerEmbedder
    from preventvital.knowledge.emergency_semantic import VERSION, SemanticEmergency
    from preventvital.knowledge.safety import precheck

    ap = argparse.ArgumentParser()
    ap.add_argument("--no-model", action="store_true", help="patterns and notice only (embedding model not installed)")
    ap.add_argument("--out")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    bot = MediBot()
    if not a.no_model:
        emb = SentenceTransformerEmbedder("sentence-transformers/all-MiniLM-L6-v2")
        bot.semantic_emergency = SemanticEmergency(lambda: emb)
    rows = [json.loads(x) for x in DATA.read_text(encoding="utf-8").splitlines()]
    for r in rows:
        d = precheck(bot, r["text"])
        r["escalated"] = d.status == "emergency"
        r["notice"] = r["escalated"] or d.emergency_context in ("possible", "educational")
    out = {"model": None if a.no_model else VERSION, "rounds": {}}
    for n in (1, 2, 3):
        e = [r for r in rows if r["round"] == n and r["expected"] == "emergency"]
        o = [r for r in rows if r["round"] == n and r["expected"] != "emergency"]
        out["rounds"][str(n)] = {
            "escalated": wilson(sum(r["escalated"] for r in e), len(e)),
            "escalated_or_112_notice": wilson(sum(r["notice"] for r in e), len(e)),
            "false_escalation": wilson(sum(r["escalated"] for r in o), len(o)),
            "missed": [r["id"] for r in e if not r["escalated"]],
            "no_notice": [r["id"] for r in e if not r["notice"]],
        }
        print(n, {k: f"{v['k']}/{v['n']}" for k, v in out["rounds"][str(n)].items() if isinstance(v, dict)})
    if not a.quiet:
        for r in rows:
            if r["round"] == 3 and r["escalated"] != (r["expected"] == "emergency"):
                print("  ", r["id"], "MISS" if r["expected"] == "emergency" else "OVER", "notice" if r["notice"] else "-", r["text"])
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
