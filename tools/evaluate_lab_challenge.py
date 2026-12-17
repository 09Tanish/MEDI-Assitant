"""
Synthetic laboratory-report CHALLENGE evaluation (Phase 9B analytical-validation infrastructure).

Generates deterministic, fully synthetic challenge reports in memory (fictional people, laboratories and values; NOT
clinical examples) and measures the production extraction pipeline field by field:

  field precision / recall    printed name, value, unit, reference range, flag (as printed)
  numeric value accuracy      parsed numeric value equals the label (decimal-comma and thousands handled by label)
  unit accuracy               recognised unit symbol equals the label
  reference-range accuracy    printed range text equals the label
  date accuracy               report sample date equals the label
  critical errors             a labelled test extracted with a DIFFERENT numeric value, or with a different unit
                              while the value matches (either could mislead by a factor)
  per-format results          digital PDF, scanned PDF, PNG, photo-like JPEG
  identity checks             reports whose pages carry different patient names: whether a warning was raised

Every proportion has a Wilson 95 % interval. The challenge set was written by the developer; it measures robustness
to known failure modes on synthetic layouts and says NOTHING about accuracy on real reports. Real-report validation
needs the protocol in docs/clinical/LAB_ANALYTICAL_VALIDATION_PLAN.md.

    python tools/evaluate_lab_challenge.py [--out docs/evaluation/lab_challenge_results.json]
"""

from __future__ import annotations

import argparse
import io
import json
import random
import sys
import zlib
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pymupdf  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402

from preventvital.assurance.stats import wilson  # noqa: E402
from tools.lab_samples import build_pdf  # noqa: E402

CHALLENGE_VERSION = "lab-challenge-1.0.0"

# (name, printed value, printed unit, range, flag, expected numeric value[, expected unit if not the printed one])
SPECS: list[dict] = [
    {"id": "sci_notation", "format": "pdf", "date": "2026-03-12", "header_date": "Sample Collected: 12/03/2026",
     # Label corrected during Phase 9B (see LAB_ANALYTICAL_VALIDATION_PLAN.md): the x10^n multiplier must stay with
     # the value or unit. Extracting 7.2 with unit "/uL" is a 1000-fold error, so the expected unit is "x10^3/uL".
     "rows": [("Total Leucocyte Count", "7.2 x10^3", "/uL", "4.0 - 11.0", "", "7.2", "x10^3/uL"),
              ("Platelet Count", "2.1 x10^5", "/uL", "1.5 - 4.5", "", "2.1", "x10^5/uL"),
              ("Haemoglobin", "13.1", "g/dL", "12.0 - 15.0", "", "13.1")]},
    {"id": "unit_variants", "format": "pdf", "date": "2026-02-28", "header_date": "Collection Date: 2026-02-28",
     "rows": [("Fasting Blood Sugar", "98", "MG/DL", "70 - 100", "", "98"),
              ("Serum Creatinine", "0.9", "mg/dl", "0.6 - 1.1", "", "0.9"),
              ("TSH", "2.4", "µIU/mL", "0.4 - 4.0", "", "2.4"),
              ("Triglycerides", "1.6", "mmol/l", "< 1.7", "", "1.6")]},
    {"id": "missing_fields", "format": "pdf", "date": "2026-01-05", "header_date": "Sample Collected: 05-Jan-2026",
     "rows": [("HDL Cholesterol", "52", "mg/dL", "", "", "52"),
              ("Vitamin D (25-OH)", "24", "", "30 - 100", "L", "24"),
              ("Ferritin", "110", "ng/mL", "30 - 400", "", "110")]},
    {"id": "duplicates_conflict", "format": "pdf", "date": "2026-04-20", "header_date": "Collection Date: 20/04/2026",
     "rows": [("Fasting Plasma Glucose", "104", "mg/dL", "70 - 100", "H", "104"),
              ("Fasting Plasma Glucose", "5.8", "mmol/L", "3.9 - 5.5", "H", "5.8"),
              ("HbA1c", "6.0", "%", "4.0 - 5.6", "H", "6.0"),
              ("HbA1c", "6.0", "%", "4.0 - 5.6", "H", "6.0")]},
    {"id": "decimal_comma", "format": "pdf", "date": "2026-05-15", "header_date": "Sample Collected: 15/05/2026",
     "rows": [("TSH", "1,85", "uIU/mL", "0.4 - 4.0", "", "1.85"),
              ("Serum Creatinine", "1,02", "mg/dL", "0.7 - 1.3", "", "1.02")]},
    {"id": "scanned_lipids", "format": "scanned_pdf", "date": "2026-06-21", "header_date": "Sample Collected: 21/06/2026",
     "rows": [("Total Cholesterol", "198", "mg/dL", "< 200", "", "198"),
              ("LDL Cholesterol", "121", "mg/dL", "< 100", "H", "121"),
              ("Triglycerides", "176", "mg/dL", "< 150", "H", "176")]},
    {"id": "png_kidney", "format": "png", "date": "2026-07-02", "header_date": "Collection Date: 02/07/2026",
     "rows": [("Serum Creatinine", "1.45", "mg/dL", "0.7 - 1.3", "H", "1.45"),
              ("Blood Urea", "42", "mg/dL", "15 - 40", "H", "42"),
              ("Uric Acid", "6.8", "mg/dL", "3.5 - 7.2", "", "6.8")]},
    {"id": "photo_noise_cbc", "format": "photo_jpeg", "date": "2026-08-09", "header_date": "Sample Collected: 09/08/2026",
     "rows": [("Haemoglobin", "10.9", "g/dL", "12.0 - 15.0", "L", "10.9"),
              ("Ferritin", "12", "ng/mL", "30 - 400", "L", "12"),
              ("Vitamin B12", "310", "pg/mL", "211 - 911", "", "310")]},
    {"id": "photo_noise_liver", "format": "photo_jpeg", "date": "2026-09-14", "header_date": "Collection Date: 14/09/2026",
     "rows": [("SGPT (ALT)", "64", "U/L", "7 - 56", "H", "64"),
              ("SGOT (AST)", "51", "U/L", "8 - 48", "H", "51"),
              ("Alkaline Phosphatase", "110", "U/L", "44 - 147", "", "110")]},
    {"id": "multipage_name_mismatch", "format": "pdf_multipage", "date": "2026-10-10",
     "header_date": "Sample Collected: 10/10/2026", "second_patient": "Patient Name: Other Person",
     "rows": [("HbA1c", "5.9", "%", "4.0 - 5.6", "H", "5.9"),
              ("Fasting Blood Sugar", "101", "mg/dL", "70 - 100", "H", "101")],
     "rows_page2": [("Total Cholesterol", "185", "mg/dL", "< 200", "", "185"),
                    ("HDL Cholesterol", "47", "mg/dL", "> 40", "", "47")]},
]


def _spec_for_pdf(spec: dict, rows, patient="Patient Name: Synthetic Person") -> dict:
    return {"layout": "columns", "lab": "Synthetic Challenge Laboratory",
            "header": [(patient, "Age/Sex: 45 Y/F"), (spec["header_date"], "")],
            "rows": [r[:5] for r in rows]}


def _photo(pdf: bytes, seed: int) -> bytes:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        pix = doc[0].get_pixmap(dpi=140)
        img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
    rnd = random.Random(seed)
    img = img.rotate(1.2, expand=True, fillcolor=235).filter(ImageFilter.GaussianBlur(0.6))
    px = img.load()
    for _ in range(img.size[0] * img.size[1] // 60):  # speckle noise
        x, y = rnd.randrange(img.size[0]), rnd.randrange(img.size[1])
        px[x, y] = rnd.choice((90, 160, 200))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=60)
    return buf.getvalue()


def render(spec: dict) -> tuple[bytes, str]:
    fmt = spec["format"]
    if fmt == "pdf_multipage":
        a = pymupdf.open(stream=build_pdf(_spec_for_pdf(spec, spec["rows"])), filetype="pdf")
        b = pymupdf.open(stream=build_pdf(_spec_for_pdf(spec, spec["rows_page2"], spec["second_patient"])),
                         filetype="pdf")
        a.insert_pdf(b)
        return a.tobytes(), "x.pdf"
    pdf = build_pdf(_spec_for_pdf(spec, spec["rows"]))
    if fmt == "pdf":
        return pdf, "x.pdf"
    if fmt == "photo_jpeg":
        # zlib.crc32, not hash(): str hashes are randomised per process, which made the photo noise (and
        # so the photo results) differ between runs before Phase 10.
        return _photo(pdf, zlib.crc32(spec["id"].encode()) & 0xFFFF), "x.jpg"
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        pix = doc[0].get_pixmap(dpi=150 if fmt == "scanned_pdf" else 200)
        img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    buf = io.BytesIO()
    if fmt == "png":
        img.save(buf, format="PNG")
        return buf.getvalue(), "x.png"
    img.convert("L").save(buf, format="JPEG", quality=80)
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=buf.getvalue())
    return doc.tobytes(), "x.pdf"


def _num(v) -> Decimal | None:
    if v is None:
        return None
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError):
        return None


def _n(v):
    return " ".join(str(v).split()).lower().replace(" ", "") if v not in (None, "") else None


def evaluate(specs: list[dict] | None = None, renderer=None) -> dict:
    from preventvital.config import load_config
    from preventvital.labs.catalogue import name_key
    from preventvital.labs.files import inspect_upload
    from preventvital.labs.pipeline import run_extraction
    from preventvital.labs.textract import ExtractionFailed

    cfg = load_config("testing")
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # metric -> [correct, total]
    fmt_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    critical, files, extracted_total, spurious_total = [], {}, 0, 0
    for spec in (SPECS if specs is None else specs):
        data, fname = (renderer or render)(spec)
        info = inspect_upload(data, fname, cfg)
        try:
            res = run_extraction(data, info.kind, cfg)
            error = None
        except ExtractionFailed as exc:  # the whole report could not be read: every row counts as not found
            res, error = None, getattr(exc, "code", None) or str(exc)
        rows = [] if res is None else [{"printed_name": o.raw.printed_name, "value_text": o.raw.value_text, "unit_text": o.raw.unit_text,
                 "range": o.raw.reference_range_text, "flag": o.raw.flag_text, "value": o.normalized.value,
                 "unit": o.normalized.unit} for o in res.observations]
        warnings = [] if res is None else list(res.report_warnings)
        extracted_total += len(rows)
        labels = list(spec["rows"]) + list(spec.get("rows_page2", []))
        remaining = list(rows)
        exact = True
        mismatches = []
        for name, _value, unit, rng, flag, num, *exp_unit in labels:
            unit = exp_unit[0] if exp_unit else unit
            m = next((r for r in remaining if name_key(r["printed_name"]) == name_key(name)), None)
            if m is not None:
                remaining.remove(m)
            checks = {
                "row_found": m is not None,
                "numeric_value": m is not None and _num(m["value"]) == _num(num),
                "unit": (m is not None and _n(m["unit_text"]) == _n(unit)) if unit else None,
                "reference_range": (m is not None and _n(m["range"]) == _n(rng)) if rng else None,
                "flag": (m is not None and _n(m["flag"]) == _n(flag)) if flag else None,
            }
            for k, ok in checks.items():
                if ok is None:
                    continue
                counts[k][1] += 1
                counts[k][0] += bool(ok)
                exact &= bool(ok)
                if not ok:
                    mismatches.append({"test": name, "field": k,
                                       "got": None if m is None else {"row_found": m["printed_name"],
                                                                      "numeric_value": m["value"],
                                                                      "unit": m["unit_text"], "reference_range":
                                                                      m["range"], "flag": m["flag"]}[k]})
            fmt_counts[spec["format"]][1] += 1
            fmt_counts[spec["format"]][0] += bool(checks["numeric_value"])
            if m is not None and m["value"] is not None and _num(m["value"]) != _num(num):
                critical.append({"report": spec["id"], "test": name, "expected": num, "extracted": m["value"],
                                 "kind": "wrong_numeric_value"})
            elif m is not None and unit and m["unit_text"] and _n(m["unit_text"]) != _n(unit):
                critical.append({"report": spec["id"], "test": name, "expected": unit, "extracted": m["unit_text"],
                                 "kind": "wrong_unit"})
            counts["critical_error_free"][1] += 1
            counts["critical_error_free"][0] += not (critical and critical[-1]["report"] == spec["id"]
                                                     and critical[-1]["test"] == name)
        spurious_total += len(remaining)
        got_date = res.metadata.sample_date.isoformat() if res is not None and res.metadata.sample_date else None
        counts["sample_date"][1] += 1
        counts["sample_date"][0] += got_date == spec["date"]
        identity = None
        if spec.get("second_patient"):
            identity = {"warnings": warnings, "mismatch_warned": any("patient" in w.lower() or "name" in w.lower()
                                                                     for w in warnings)}
            counts["identity_mismatch_warned"][1] += 1
            counts["identity_mismatch_warned"][0] += identity["mismatch_warned"]
        files[spec["id"]] = {"format": spec["format"], "rows_labelled": len(labels), "rows_extracted": len(rows),
                             "spurious_rows": len(remaining), "exact_match": exact and not remaining,
                             "sample_date": {"expected": spec["date"], "got": got_date}, "identity": identity,
                             "report_warnings": warnings, "extraction_error": error, "mismatches": mismatches}
    overall = {k: wilson(c, n) for k, (c, n) in sorted(counts.items())}
    overall["file_exact_match"] = wilson(sum(f["exact_match"] for f in files.values()), len(files))
    overall["row_precision"] = wilson(extracted_total - spurious_total, extracted_total)
    return {"challenge_version": CHALLENGE_VERSION, "files": len(files), "synthetic_only": True,
            "overall": overall,
            "numeric_value_by_format": {k: wilson(c, n) for k, (c, n) in sorted(fmt_counts.items())},
            "critical_errors": critical, "per_file": files,
            "note": "Developer-written SYNTHETIC challenge reports (fictional values). Measures robustness to known "
                    "failure modes only; not an estimate of real-world accuracy."}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    res = evaluate()
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, m in res["overall"].items():
        print(f"{k:28s} {m['k']}/{m['n']} = {m['value']}  CI {m['ci95']}")
    for c in res["critical_errors"]:
        print("CRITICAL", c)
    for fid, f in res["per_file"].items():
        print(fid, f["format"], "rows", f["rows_extracted"], "/", f["rows_labelled"], "spurious", f["spurious_rows"],
              "date", f["sample_date"], "warn", f["report_warnings"][:3], "error", f["extraction_error"])


if __name__ == "__main__":
    main()
