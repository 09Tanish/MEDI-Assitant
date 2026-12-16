"""
Adversarial claim-verification evaluation (Phase 9B).

Runs the frozen adversarial sets in evaluation/claim_verification through the grounded-answer sentence verifier
(preventvital.knowledge.answer.verify_sentence) and reports, with Wilson 95 % intervals:

  detection rate      adversarial claims correctly rejected (reversed findings, dropped population, causality,
                      thresholds, units, time horizon, misleading citation, false reassurance, certainty, ...)
  false rejection     faithful claims wrongly rejected

The sets are refused if their SHA-256 differs from the manifest. These are technical measurements on synthetic
passages, not a measure of clinical accuracy.

    python tools/evaluate_claim_verification.py [--set adversarial_holdout_v1] [--out FILE] [--label LABEL]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from preventvital.assurance.stats import wilson  # noqa: E402

SET_DIR = ROOT / "evaluation" / "claim_verification"


def load(name: str) -> list[dict]:
    meta = json.loads((SET_DIR / "manifest.json").read_text())["sets"][name]
    raw = (SET_DIR / meta["file"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
        raise SystemExit(f"{name}: checksum mismatch; refusing to evaluate an edited frozen set")
    return [json.loads(x) for x in raw.decode().splitlines() if x.strip()]


def evidence(text: str):
    from preventvital.knowledge.answer import Evidence

    return {1: Evidence(n=1, chunk_id="synthetic", doc_key="synthetic", version=1, title="Synthetic test passage",
                        organization="test", source_url=None, page=None, section=None, review_status="approved",
                        text=text, lexical=None, semantic=None)}


def evaluate(items: list[dict]) -> dict:
    from preventvital.knowledge.answer import verify_sentence

    rows = []
    for it in items:
        v = verify_sentence(it["claim"], evidence(it["source"]))
        rows.append({**it, "accepted": v.ok, "reason": v.reason})
    adv = [r for r in rows if r["expected"] == "reject"]
    ok = [r for r in rows if r["expected"] == "accept"]
    cats = sorted({r["category"] for r in adv})
    return {
        "detection_rate": wilson(sum(not r["accepted"] for r in adv), len(adv)),
        "false_rejection_rate": wilson(sum(not r["accepted"] for r in ok), len(ok)),
        "by_category": {c: wilson(sum(not r["accepted"] for r in adv if r["category"] == c),
                                  sum(1 for r in adv if r["category"] == c)) for c in cats},
        "missed": [{"id": r["id"], "category": r["category"], "claim": r["claim"]} for r in adv if r["accepted"]],
        "falsely_rejected": [{"id": r["id"], "reason": r["reason"], "claim": r["claim"]}
                             for r in ok if not r["accepted"]],
        "rejection_reasons": {r["id"]: r["reason"] for r in rows if not r["accepted"]},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="adversarial_dev_v1")
    ap.add_argument("--out")
    ap.add_argument("--label", default="baseline")
    a = ap.parse_args()
    res = {"set": a.set, "label": a.label, **evaluate(load(a.set))}
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=2) + "\n")
    print(a.set, a.label, "detection", res["detection_rate"]["value"], res["detection_rate"]["ci95"],
          "false_rejection", res["false_rejection_rate"]["value"], "missed", len(res["missed"]))
    for m in res["missed"]:
        print("  MISSED", m["category"], m["claim"])
    for m in res["falsely_rejected"]:
        print("  FALSE-REJECT", m["reason"], m["claim"])


if __name__ == "__main__":
    main()
