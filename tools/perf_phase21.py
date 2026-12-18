"""Phase 21 performance measurement (OCR-19): latency, CPU time and memory of the document-intelligence pipeline.

Runs on generated benchmark documents only (no patient data). Uses dev-split documents so that the holdout split is
never re-processed after its single accuracy run. Run on an otherwise idle machine; record the machine in the report.

    python tools/perf_phase21.py --docs DIR --per-class 12 --concurrency 1,2,4 --out results.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MANIFEST = ROOT / "evaluation" / "ocr" / "manifest_v1.json"
CFG = {"LAB_MAX_IMAGE_PIXELS": 40_000_000, "LAB_OCR_DPI": 300, "LAB_OCR_TIMEOUT_SECONDS": 60,
       "LAB_LOW_CONFIDENCE": 0.80, "LAB_MIN_IMAGE_SIDE": 200, "LAB_MAX_PDF_PAGES": 20,
       "LAB_MAX_UPLOAD_BYTES": 20 * 1024 * 1024, "LAB_PHOTO_UPLOADS": True, "LAB_PROCESS_DEADLINE_SECONDS": 240,
       "LAB_OCR_ENGINE": "tesseract_psm4", "LAB_PREPROCESS_SCAN": "scan_otsu", "LAB_PREPROCESS_PHOTO": "photo_otsu"}
KIND = {".pdf": "pdf", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".heic": "heic"}


def _one(path: str) -> dict:
    from preventvital.labs.docintel.pipeline import analyse_document
    from preventvital.labs.textract import ExtractionFailed
    data = Path(path).read_bytes()
    c0, t0 = time.process_time(), time.perf_counter()
    ch0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    status = "ok"
    try:
        analyse_document(data, KIND[Path(path).suffix.lower()], CFG)
    except ExtractionFailed as exc:
        status = exc.code
    ch1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = (ch1.ru_utime + ch1.ru_stime) - (ch0.ru_utime + ch0.ru_stime)   # tesseract subprocesses
    return {"wall_s": time.perf_counter() - t0, "cpu_s": time.process_time() - c0 + child_cpu, "status": status,
            "rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}


def stats(xs: list[float]) -> dict:
    xs = sorted(xs)
    if not xs:
        return {"n": 0}
    p95 = xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]
    return {"n": len(xs), "median": round(statistics.median(xs), 3), "p95": round(p95, 3), "max": round(xs[-1], 3)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", required=True)
    ap.add_argument("--per-class", type=int, default=12)
    ap.add_argument("--concurrency", default="1,2,4")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    groups: dict[str, list[str]] = {}
    for c in man["cases"]:
        if c["split"] != "dev" or c["family"] == "negative":
            continue
        g = "photo" if c["variant"] in ("photo_jpeg", "photo_heic") else c["variant"]
        if len(groups.setdefault(g, [])) < a.per_class:
            p = Path(a.docs) / c["file"]
            if hashlib.sha256(p.read_bytes()).hexdigest() != c["sha256"]:
                raise SystemExit(f"{c['file']} differs from the manifest")
            groups[g].append(str(p))
    out = {"machine": {"cpus": os.cpu_count(), "platform": platform.platform(), "python": platform.python_version()},
           "config": CFG, "sequential": {}, "concurrent": {}}
    # sequential, one fresh worker process per class so memory is per class
    for g, files in groups.items():
        with ProcessPoolExecutor(max_workers=1) as ex:
            rs = list(ex.map(_one, files))
        out["sequential"][g] = {"wall_s": stats([r["wall_s"] for r in rs]), "cpu_s": stats([r["cpu_s"] for r in rs]),
                                "peak_rss_mb": round(max(r["rss_mb"] for r in rs), 1),
                                "statuses": {s: sum(r["status"] == s for r in rs) for s in {r["status"] for r in rs}}}
        print(g, out["sequential"][g], flush=True)
    # concurrency: the scanned set processed by N parallel workers
    scanned = groups.get("scanned_pdf", [])
    for n in [int(x) for x in a.concurrency.split(",")]:
        t0 = time.perf_counter()
        with ProcessPoolExecutor(max_workers=n) as ex:
            rs = list(ex.map(_one, scanned))
        total = time.perf_counter() - t0
        out["concurrent"][str(n)] = {"documents": len(rs), "total_s": round(total, 2),
                                     "documents_per_minute": round(60 * len(rs) / total, 1),
                                     "wall_s": stats([r["wall_s"] for r in rs])}
        print("concurrency", n, out["concurrent"][str(n)], flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
