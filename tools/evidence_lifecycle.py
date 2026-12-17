"""
Phase 18: evidence lifecycle command line (read-mostly; nothing here approves or resolves anything).

  report     integrity, duplicates, superseded candidates, conflicts (+ --retraction: live PubMed check)
             -> knowledge/lifecycle/lifecycle_report.json and knowledge/review/lifecycle_queue.json
  snapshot   write an immutable content-addressed snapshot of the corpus, manifests and retirements
  compare    compare the current corpus with a snapshot (exit 1 if it differs)
  retire     add a retirement entry (reason from lifecycle.RETIREMENT_REASONS; a note is required)
  --check    (with report) exit 1 if integrity problems other than recorded acquisition failures exist

Usage: PYTHONPATH=. python tools/evidence_lifecycle.py report [--retraction] [--check]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from preventvital.knowledge import lifecycle as L  # noqa: E402

REPORT = ROOT / "knowledge" / "lifecycle" / "lifecycle_report.json"
QUEUE = ROOT / "knowledge" / "review" / "lifecycle_queue.json"


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True, default=str) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--retraction", action="store_true")
    r.add_argument("--check", action="store_true")
    r.add_argument("--no-write", action="store_true")
    sn = sub.add_parser("snapshot")
    sn.add_argument("label")
    c = sub.add_parser("compare")
    c.add_argument("label")
    rt = sub.add_parser("retire")
    rt.add_argument("source_id")
    rt.add_argument("reason", choices=L.RETIREMENT_REASONS)
    rt.add_argument("note")
    rt.add_argument("--superseded-by")
    a = ap.parse_args(argv)

    if a.cmd == "report":
        rep = L.lifecycle_report(with_retraction=a.retraction)
        if not a.retraction and REPORT.exists():  # keep the last dated retraction check
            prev = json.loads(REPORT.read_text())
            if "retraction" in prev:
                rep["retraction"] = prev["retraction"]
        items = L.review_queue_items(rep)
        if not a.no_write:
            _write(REPORT, rep)
            _write(QUEUE, {"_about": "Open lifecycle review items for the clinical review queue (assurance "
                                     "review_items). Generated; nothing here is a decision.", "items": items})
        hard = [p for p in rep["integrity"]["problems"] if not p["problem"].startswith("not acquired")]
        print(json.dumps({"integrity_problems": len(hard), "unparsable": len(rep["integrity"]["unparsable"]),
                          "exact_duplicates": len(rep["duplicates"]["exact"]),
                          "near_duplicates": len(rep["duplicates"]["near"]),
                          "identifier_duplicates": len(rep["duplicates"]["identifiers"]),
                          "superseded_candidates": len(rep["superseded"]), "conflicts": len(rep["conflicts"]),
                          "retraction": {k: rep.get("retraction", {}).get(k) for k in ("checked_on", "checked")}
                          | {"flagged": len(rep.get("retraction", {}).get("flagged", []))},
                          "review_items": len(items)}, indent=1))
        return 1 if a.check and (hard or rep["integrity"]["unparsable"]) else 0
    if a.cmd == "snapshot":
        print(L.write_snapshot(a.label))
        return 0
    if a.cmd == "compare":
        out = L.compare_snapshot(L.SNAPSHOT_DIR / f"{a.label}.json")
        print(json.dumps(out, indent=1))
        return 0 if out["matches"] and out["snapshot_intact"] else 1
    if a.cmd == "retire":
        print(json.dumps(L.retire(a.source_id, a.reason, a.note, superseded_by=a.superseded_by), indent=1))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
