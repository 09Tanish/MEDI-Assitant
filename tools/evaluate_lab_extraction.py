"""
Field-level evaluation of lab report extraction against labelled examples.

    python tools/evaluate_lab_extraction.py [samples/lab_reports] [--json out.json]

The directory needs `labels.json` (see tools/lab_samples.py for the format). For
each file, extracted observations are matched to labelled rows by normalised
printed name (in order). Reported per field:

  precision   correct extracted values / extracted values that were matched to a labelled row
              (+ spurious extracted rows, which count against row precision)
  recall      correct extracted values / labelled values
  exact match share of files where every labelled row and field was extracted exactly
              and nothing spurious was extracted

IMPORTANT: the bundled samples are SYNTHETIC and rendered from clean digital
layouts. These numbers say nothing about accuracy on real-world reports
(phone photos, skewed scans, unusual layouts, other languages). Do not quote
them as real-world accuracy. A representative, consented evaluation set is
required for that.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from preventvital.config import load_config  # noqa: E402
from preventvital.labs.catalogue import name_key  # noqa: E402
from preventvital.labs.files import UploadRejected, inspect_upload  # noqa: E402
from preventvital.labs.pipeline import run_extraction  # noqa: E402
from preventvital.labs.textract import ExtractionFailed  # noqa: E402

FIELDS = ("printed_name", "value", "unit", "reference_range", "flag")


def _norm(field: str, v):
    if v is None:
        return None
    v = " ".join(str(v).split())
    if field == "reference_range":
        v = v.replace(" ", "")
    if field in ("unit", "printed_name"):
        v = v.lower()
    return v or None


def _extracted_rows(result) -> list[dict]:
    return [{"printed_name": o.raw.printed_name, "value": o.raw.value_text, "unit": o.raw.unit_text,
             "reference_range": o.raw.reference_range_text, "flag": o.raw.flag_text} for o in result.observations]


def evaluate(directory: Path) -> dict:
    labels = json.loads((directory / "labels.json").read_text(encoding="utf-8"))["files"]
    cfg = load_config("testing")
    tp = defaultdict(int)          # correct values
    extracted = defaultdict(int)   # non-empty extracted values (matched rows + spurious rows)
    expected = defaultdict(int)    # non-empty labelled values
    per_file, exact = {}, 0
    for fname, label in sorted(labels.items()):
        data = (directory / fname).read_bytes()
        try:
            info = inspect_upload(data, fname, cfg)
            rows = _extracted_rows(run_extraction(data, info.kind, cfg))
            meta_error = None
        except (UploadRejected, ExtractionFailed) as exc:
            rows, meta_error = [], getattr(exc, "code", str(exc))
        remaining = list(rows)
        file_ok = meta_error is None
        mismatches = []
        for want in label["observations"]:
            match = next((r for r in remaining if name_key(r["printed_name"]) == name_key(want["printed_name"])), None)
            if match is not None:
                remaining.remove(match)
            for f in FIELDS:
                w = _norm(f, want.get(f))
                g = _norm(f, match.get(f)) if match else None
                if w is not None:
                    expected[f] += 1
                if g is not None:
                    extracted[f] += 1
                if w is not None and w == g:
                    tp[f] += 1
                elif w != g:
                    file_ok = False
                    mismatches.append({"row": want["printed_name"], "field": f, "expected": w, "got": g})
        for spurious in remaining:
            file_ok = False
            for f in FIELDS:
                if _norm(f, spurious.get(f)) is not None:
                    extracted[f] += 1
            mismatches.append({"row": spurious["printed_name"], "field": "*", "expected": None, "got": "spurious row"})
        exact += file_ok
        per_file[fname] = {"exact_match": file_ok, "error": meta_error, "mismatches": mismatches}
    fields = {}
    for f in FIELDS:
        p = tp[f] / extracted[f] if extracted[f] else None
        r = tp[f] / expected[f] if expected[f] else None
        fields[f] = {"precision": round(p, 4) if p is not None else None,
                     "recall": round(r, 4) if r is not None else None,
                     "correct": tp[f], "extracted": extracted[f], "expected": expected[f]}
    all_tp, all_ex, all_exp = sum(tp.values()), sum(extracted.values()), sum(expected.values())
    return {
        "dataset": str(directory), "files": len(labels), "synthetic_only": True,
        "fields": fields,
        "overall": {"precision": round(all_tp / all_ex, 4) if all_ex else None,
                    "recall": round(all_tp / all_exp, 4) if all_exp else None},
        "file_exact_match": round(exact / len(labels), 4) if labels else None,
        "per_file": per_file,
        "caveat": "Synthetic, clean digital layouts only. Not an estimate of real-world accuracy.",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("directory", nargs="?", default=str(ROOT / "samples" / "lab_reports"))
    ap.add_argument("--json", help="write the full report to this file")
    args = ap.parse_args()
    report = evaluate(Path(args.directory))
    print(f"Files: {report['files']} (synthetic only)")
    print(f"{'field':<16}{'precision':>10}{'recall':>9}   correct/extracted/expected")
    for f, m in report["fields"].items():
        fmt = lambda v: f"{v:.3f}" if v is not None else "  n/a"  # noqa: E731
        print(f"{f:<16}{fmt(m['precision']):>10}{fmt(m['recall']):>9}   {m['correct']}/{m['extracted']}/{m['expected']}")
    print(f"overall precision {report['overall']['precision']}  recall {report['overall']['recall']}")
    print(f"file-level exact match {report['file_exact_match']}")
    for fname, res in report["per_file"].items():
        for m in res["mismatches"]:
            print(f"  {fname}: {m['row']} [{m['field']}] expected={m['expected']!r} got={m['got']!r}")
        if res["error"]:
            print(f"  {fname}: extraction failed ({res['error']})")
    print(report["caveat"])
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
