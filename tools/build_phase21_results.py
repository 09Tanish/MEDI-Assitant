"""Build docs/evaluation/phase21_ocr_results.json from the outputs of tools/evaluate_phase21.py (OCR-17).

Every figure is copied from an evaluation output file; nothing is typed by hand. Per-observation and per-case
records stay out of the committed file (they hold no patient data, but they are large and not needed for review).

    python tools/build_phase21_results.py \
        --run "v2 (tesseract_psm4, otsu)=out/v2_holdout.json" \
        --run "baseline (legacy extractor)=out/base_holdout.json" \
        --engine "tess4_otsu=out/cmp/tess4_otsu.json" ... --note "..."
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "evaluation" / "phase21_ocr_results.json"
MANIFEST = ROOT / "evaluation" / "ocr" / "manifest_v1.json"
FROZEN = ROOT / "evaluation" / "ocr" / "FROZEN.json"


def metric(m):
    if isinstance(m, dict) and "rate" in m:
        lo, hi = (m.get("ci95") or [None, None])
        return {"value": m["rate"], "ci_low": lo, "ci_high": hi, "n": m["n"], "k": m["correct"]}
    return m


def summarise(label: str, path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    return {"pipeline": label, "split": d["split"], "config": d.get("config"), "cases": d["cases"],
            "frozen_sha256": d.get("frozen_sha256"),
            "metrics": {k: metric(v) for k, v in d["overall"].items()},
            "by_group": {g: {k: metric(v) for k, v in m.items()} for g, m in d["by_group"].items()},
            "latency": d.get("latency"), "peak_rss_mb": d.get("peak_rss_mb")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", default=[], help="LABEL=PATH (an evaluate_phase21.py output)")
    ap.add_argument("--engine", action="append", default=[], help="LABEL=PATH (engine comparison, dev subset)")
    ap.add_argument("--note", default="")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    cases = man["cases"]
    bases = {c["base_id"]: c["split"] for c in cases if c["family"] != "negative"}
    negatives = [c for c in cases if c["family"] == "negative"]
    splits = {}
    for sp in ("dev", "validation", "holdout"):
        splits[sp] = {"base_reports": sum(1 for v in bases.values() if v == sp),
                      "documents": sum(1 for c in cases if c["split"] == sp),
                      "non_laboratory_negatives": sum(1 for c in negatives if c["split"] == sp)}
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    out = {
        "phase": "21", "benchmark": "evaluation/ocr/manifest_v1.json",
        "dataset": {"base_reports": len(bases), "documents": len(cases), "non_laboratory_negatives": len(negatives),
                    "generator": "tools/ocr_benchmark.py (synthetic, generator ground truth)",
                    "frozen_sha256": frozen["sha256"], "generator_sha256": frozen["generator_sha256"],
                    "variants": dict(Counter(c["variant"] for c in cases)),
                    "families": dict(Counter(c["family"] for c in cases))},
        "splits": splits,
        "note": a.note,
        "summary": [summarise(*r.split("=", 1)[0:1], Path(r.split("=", 1)[1])) for r in a.run],
        "engine_comparison": [summarise(*e.split("=", 1)[0:1], Path(e.split("=", 1)[1])) for e in a.engine],
    }
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
