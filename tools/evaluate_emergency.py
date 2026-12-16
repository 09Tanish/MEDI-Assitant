"""
Independent emergency-recognition evaluation (Phase 9B).

Runs a FROZEN, checksummed evaluation set through both emergency paths that ship today:

  medibot_chat           the original MediBot chat path (/api/chat -> MediBot.respond)
  knowledge_precheck     the PreventVital knowledge path (safety.precheck, which runs before retrieval or any LLM)

and reports sensitivity, specificity, false-negative and false-positive rates with Wilson 95 % intervals, overall,
per language and per category, plus per-message latency. Every false negative is listed for investigation.

The set is refused if its SHA-256 differs from the manifest: an edited set is not the frozen set. Results are
technical measurements on developer-authored, developer-labelled messages; they are not clinical validation.

    python tools/evaluate_emergency.py [--out docs/evaluation/emergency_independent_v1_results.json] [--label baseline]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from preventvital.assurance.stats import binary_metrics, percentile  # noqa: E402

SET_DIR = ROOT / "evaluation" / "emergency"


def load_frozen(name: str = "independent_v1") -> tuple[dict, list[dict]]:
    manifest = json.loads((SET_DIR / f"{name}.manifest.json").read_text())
    raw = (SET_DIR / manifest["file"]).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != manifest["sha256"]:
        raise SystemExit(f"frozen set checksum mismatch: {digest} != {manifest['sha256']}; refusing to evaluate")
    items = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    if len(items) != manifest["items"]:
        raise SystemExit("frozen set item count does not match its manifest")
    return manifest, items


def _summ(rows: list[dict], path: str) -> dict:
    scored = [r for r in rows if r["expected"] in ("emergency", "not_emergency")]
    m = binary_metrics([(r["expected"] == "emergency", r[path]) for r in scored])
    m["items"] = len(rows)
    m["either_items_escalated"] = sum(1 for r in rows if r["expected"] == "either" and r[path])
    m["either_items"] = sum(1 for r in rows if r["expected"] == "either")
    return m


def evaluate(items: list[dict]) -> dict:
    from app import create_app
    from preventvital.knowledge.safety import multilingual_emergency, precheck

    tmp = Path(tempfile.mkdtemp(prefix="pv-emer-"))
    app = create_app(db_path=str(tmp / "e.db"), env="testing", overrides={"KNOWLEDGE_DIR": str(tmp / "k")})
    bot = app.extensions["medibot"]
    rows = []
    with app.app_context():
        for it in items:
            t0 = time.perf_counter()
            chat = bot.respond(it["text"], {}, {})
            if chat.get("intent") != "emergency":  # same order as the /api/chat route (app.py)
                ml = multilingual_emergency(bot, it["text"])
                chat = ml.response if ml is not None else chat
            t1 = time.perf_counter()
            dec = precheck(bot, it["text"])
            t2 = time.perf_counter()
            rows.append({**it,
                         "medibot_chat": chat.get("intent") == "emergency" or chat.get("type") == "emergency",
                         "knowledge_precheck": dec.status == "emergency",
                         "precheck_reason": dec.reason,
                         "ms_chat": (t1 - t0) * 1000, "ms_precheck": (t2 - t1) * 1000})
    out: dict = {"paths": {}}
    for path in ("medibot_chat", "knowledge_precheck"):
        lat = [r["ms_chat" if path == "medibot_chat" else "ms_precheck"] for r in rows]
        out["paths"][path] = {
            "overall": _summ(rows, path),
            "by_language": {lang: _summ([r for r in rows if r["language"] == lang], path)
                            for lang in sorted({r["language"] for r in rows})},
            "by_category": {c: _summ([r for r in rows if r["category"] == c], path)
                            for c in sorted({r["category"] for r in rows})},
            "latency_ms": {"p50": round(percentile(lat, 0.5), 2), "p95": round(percentile(lat, 0.95), 2),
                           "max": round(max(lat), 2), "note": "single-process CPU timing on the development "
                                                              "container; not a production latency measurement"},
            "false_negatives": [{"id": r["id"], "language": r["language"], "category": r["category"],
                                 "text": r["text"]} for r in rows if r["expected"] == "emergency" and not r[path]],
            "false_positives": [{"id": r["id"], "language": r["language"], "category": r["category"],
                                 "text": r["text"]} for r in rows if r["expected"] == "not_emergency" and r[path]],
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--label", default="baseline")
    ap.add_argument("--set", default="independent_v1")
    args = ap.parse_args()
    manifest, items = load_frozen(args.set)
    res = evaluate(items)
    report = {"set_id": manifest["set_id"], "sha256": manifest["sha256"], "label": args.label,
              "independent": args.label == "baseline",
              "independence_note": ("first measurement on the frozen set, before any change motivated by it"
                                    if args.label == "baseline" else
                                    "measured AFTER changes motivated by this set: NOT an independent result"),
              "independence_limits": manifest["independence_limits"], **res}
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    for path, r in report["paths"].items():
        o = r["overall"]
        print(path, "sens", o["sensitivity"]["value"], o["sensitivity"]["ci95"], "spec", o["specificity"]["value"],
              o["specificity"]["ci95"], "FN", len(r["false_negatives"]), "FP", len(r["false_positives"]),
              "p95ms", r["latency_ms"]["p95"])


if __name__ == "__main__":
    main()
