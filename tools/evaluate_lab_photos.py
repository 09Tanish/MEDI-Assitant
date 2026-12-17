"""
Held-out PHOTO probe for laboratory-report OCR (Phase 10, photo backlog).

Why it exists: the Phase 9B challenge set recovered 0 of 6 values from its two synthetic "photo" reports. A candidate
fix (retry OCR on a 3x3 median-denoised copy when mean confidence is below 0.60) was developed on those two reports,
where it recovered 5 of 6 values. This probe tests it on DIFFERENT synthetic report content and eight degradation
types, all fixed before the probe was first run:

    retry_off   the production pipeline (preventvital/labs/textract.py, unchanged)
    retry_on    the EXPERIMENTAL denoise retry, applied here only by patching the OCR step in this process

Result (docs/clinical/LAB_PHOTO_INVESTIGATION.md): the retry raised value recall but TRIPLED critical errors, mostly
lost decimal points (3.1 -> 31), so it was REJECTED and is not in production code. Photo uploads are disabled instead.

Everything is synthetic (fictional laboratories, people and values) and generated in memory. The degradations are
simple simulations (rotation, blur, speckle, JPEG loss, low resolution, uneven light, keystone perspective, low
contrast, 90-degree orientation). They are NOT real phone photographs and say nothing about real-world accuracy.

    python tools/evaluate_lab_photos.py [--out docs/evaluation/lab_photo_probe.json]
"""
from __future__ import annotations

import argparse
import io
import json
import random
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pymupdf  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402

from preventvital.assurance.stats import wilson  # noqa: E402
from tools import evaluate_lab_challenge as lc  # noqa: E402
from tools.lab_samples import build_pdf  # noqa: E402

PROBE_VERSION = "lab-photo-probe-1.0.0"

# New synthetic report content (not used by the challenge set's photo reports).
REPORTS = [
    {"id": "thyroid", "date": "2026-03-03", "header_date": "Sample Collected: 03/03/2026",
     "rows": [("TSH", "3.1", "uIU/mL", "0.4 - 4.0", "", "3.1"),
              ("Free T4", "1.2", "ng/dL", "0.8 - 1.8", "", "1.2"),
              ("Free T3", "3.4", "pg/mL", "2.3 - 4.2", "", "3.4")]},
    {"id": "glucose", "date": "2026-04-11", "header_date": "Collection Date: 11/04/2026",
     "rows": [("Fasting Blood Sugar", "112", "mg/dL", "70 - 100", "H", "112"),
              ("HbA1c", "6.1", "%", "4.0 - 5.6", "H", "6.1"),
              ("Serum Creatinine", "0.8", "mg/dL", "0.6 - 1.1", "", "0.8")]},
    {"id": "lipid", "date": "2026-05-27", "header_date": "Sample Collected: 27/05/2026",
     "rows": [("Total Cholesterol", "214", "mg/dL", "< 200", "H", "214"),
              ("HDL Cholesterol", "47", "mg/dL", "> 40", "", "47"),
              ("Triglycerides", "133", "mg/dL", "< 150", "", "133")]},
    {"id": "blood", "date": "2026-06-30", "header_date": "Collection Date: 30/06/2026",
     "rows": [("Haemoglobin", "14.2", "g/dL", "13.0 - 17.0", "", "14.2"),
              ("Platelet Count", "2.6 x10^5", "/uL", "1.5 - 4.5", "", "2.6", "x10^5/uL"),
              ("Ferritin", "64", "ng/mL", "30 - 400", "", "64")]},
]

DEGRADATIONS = ["clean_photo", "rotate_3deg", "heavy_speckle", "low_resolution", "uneven_light", "perspective",
                "low_contrast", "rotated_90"]


def _speckle(img: Image.Image, rnd: random.Random, every: int) -> None:
    px = img.load()
    for _ in range(img.size[0] * img.size[1] // every):
        px[rnd.randrange(img.size[0]), rnd.randrange(img.size[1])] = rnd.choice((90, 160, 200))


def degrade(pdf: bytes, kind: str, seed: int) -> bytes:
    rnd = random.Random(seed)
    dpi = 90 if kind == "low_resolution" else 140
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        img = Image.open(io.BytesIO(doc[0].get_pixmap(dpi=dpi).tobytes("png"))).convert("L")
    quality = 60
    if kind == "rotate_3deg":
        img = img.rotate(3.0, expand=True, fillcolor=235).filter(ImageFilter.GaussianBlur(0.8))
        _speckle(img, rnd, 60)
    elif kind == "heavy_speckle":
        img = img.rotate(0.8, expand=True, fillcolor=235).filter(ImageFilter.GaussianBlur(0.6))
        _speckle(img, rnd, 30)
    elif kind == "low_resolution":
        img = img.filter(ImageFilter.GaussianBlur(0.5))
        quality = 50
    elif kind == "uneven_light":
        w, h = img.size
        shade = Image.linear_gradient("L").rotate(90).resize((w, h)).point(lambda p: p * 90 // 255)
        img = Image.composite(Image.new("L", (w, h), 0), img, shade)  # darkens one side up to ~35 %
        _speckle(img, rnd, 120)
    elif kind == "perspective":
        w, h = img.size
        d = int(w * 0.04)  # keystone: top edge narrower than the bottom
        img = img.transform((w, h), Image.QUAD, (-d, 0, -0, h, w, h, w + d, 0), Image.BICUBIC, fillcolor=235)
        _speckle(img, rnd, 90)
    elif kind == "low_contrast":
        img = img.point(lambda p: 120 + p * 80 // 255)
        _speckle(img, rnd, 120)
    elif kind == "rotated_90":
        img = img.rotate(90, expand=True)  # no EXIF orientation tag, as when a photo is re-saved by another app
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def specs() -> list[dict]:
    out = []
    for r in REPORTS:
        for kind in DEGRADATIONS:
            out.append({**r, "id": f"{r['id']}:{kind}", "format": kind, "base": r["id"]})
    return out


def render(spec: dict) -> tuple[bytes, str]:
    pdf = build_pdf(lc._spec_for_pdf(spec, spec["rows"]))
    return degrade(pdf, spec["format"], zlib.crc32(spec["id"].encode()) & 0xFFFF), "x.jpg"


def _experimental_denoise_ocr(original):
    """The rejected candidate: OCR as usual; if mean confidence < 0.60, OCR a 3x3 median-filtered copy and keep the
    pass with the higher mean confidence. Kept here (not in production code) so the negative result is reproducible."""
    from PIL import ImageOps

    def ocr(img, page_no, cfg, result):
        img = ImageOps.exif_transpose(img).convert("L")
        first_conf: list[float] = []

        class _R:  # collects confidences without touching the real result
            ocr_confidences = first_conf
        lines = original(img, page_no, cfg, _R)
        mean = sum(first_conf) / len(first_conf) if first_conf else 0.0
        if mean < 0.60:
            retry_conf: list[float] = []

            class _R2:
                ocr_confidences = retry_conf
            retry = original(img.filter(ImageFilter.MedianFilter(3)), page_no, cfg, _R2)
            rmean = sum(retry_conf) / len(retry_conf) if retry_conf else 0.0
            if rmean > mean:
                lines, first_conf = retry, retry_conf
        result.ocr_confidences.extend(first_conf)
        return lines
    return ocr


def run(retry: bool) -> dict:
    from preventvital.labs import textract
    original = textract._ocr_image
    if retry:
        textract._ocr_image = _experimental_denoise_ocr(original)
    try:
        res = lc.evaluate(specs(), render)
    finally:
        textract._ocr_image = original
    per_kind: dict[str, dict] = {}
    for fid, f in res["per_file"].items():
        kind = fid.split(":", 1)[1]
        k = per_kind.setdefault(kind, {"files": 0, "values_correct": 0, "values_labelled": 0, "unreadable": 0,
                                       "errors": {}})
        k["files"] += 1
        k["values_labelled"] += f["rows_labelled"]
        wrong = sum(1 for m in f["mismatches"] if m["field"] == "numeric_value")
        k["values_correct"] += f["rows_labelled"] - wrong
        if f["extraction_error"]:
            k["unreadable"] += 1
            k["errors"][f["extraction_error"]] = k["errors"].get(f["extraction_error"], 0) + 1
    for k in per_kind.values():
        k["value_recall"] = wilson(k["values_correct"], k["values_labelled"])
    return {"overall": res["overall"], "critical_errors": res["critical_errors"], "by_degradation": per_kind}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    out = {"probe_version": PROBE_VERSION, "synthetic_only": True, "reports": len(REPORTS),
           "degradations": DEGRADATIONS, "files": len(REPORTS) * len(DEGRADATIONS),
           "retry_off": run(False), "retry_on": run(True),
           "decision": "experimental denoise retry REJECTED (more critical errors); photo uploads disabled",
           "note": "Synthetic, simulated degradations; held out from the development of the denoise retry. "
                   "Not real photographs; not an estimate of real-world accuracy."}
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for mode in ("retry_off", "retry_on"):
        r = out[mode]
        print(mode, "numeric_value", r["overall"]["numeric_value"], "critical", len(r["critical_errors"]))
        for kind, k in r["by_degradation"].items():
            print(f"   {kind:16s} values {k['values_correct']:2d}/{k['values_labelled']}  unreadable "
                  f"{k['unreadable']}/{k['files']} {k['errors']}")
        for c in r["critical_errors"]:
            print("   CRITICAL", c)


if __name__ == "__main__":
    main()
