"""
Phase 21B fresh locked hold-out (manifest v2). EVERYTHING HERE IS SYNTHETIC.

Built on the Phase 21 generator (tools/ocr_benchmark.py, unchanged and imported, never edited) with:
  * a new seed: new patients, laboratories, analyte selections, values, dates and photo seeds;
  * three layout families the extractor was never developed on: other column-heading words, a units-before-result
    column order, and a five-column layout with a specimen column;
  * six new non-laboratory documents that contain numbers with units (pharmacy bill, radiology report, ECG report,
    discharge note without results, vaccination certificate, appointment slip) - written after the Phase 21
    invoice/prescription fix, to test whether that fix generalises;
  * every base report in one split ("holdout"). It is generated and its hashes frozen (evaluation/ocr/FROZEN_v2.json)
    BEFORE any Phase 21B extraction change, and is run once, at the end.

Limitations (stated in docs/evaluation/PHASE21B_OCR_EVALUATION.md): the same engineer wrote the generator and the
extractor; ground truth comes from the generator, not independent annotation; layouts are not claimed to represent
real Indian laboratory reports.

    python tools/ocr_benchmark_v2.py manifest [OUTDIR]   # write evaluation/ocr/manifest_v2_holdout.json (+ files)
    python tools/ocr_benchmark_v2.py generate OUTDIR     # regenerate and verify every hash against the manifest
"""
from __future__ import annotations

import hashlib
import io
import json
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ocr_benchmark as v1  # noqa: E402 - the frozen Phase 21 generator, reused unchanged

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "evaluation" / "ocr" / "manifest_v2_holdout.json"
GENERATOR_VERSION = "ocr-bench-gen-2.0.0"
SEED = 21_2042            # different from v1 (21_2026)
N_BASES = 66
NEW_FAMILIES = ("alt_headings_4col", "units_before_result", "specimen_5col")
FAMILIES = v1.FAMILIES + NEW_FAMILIES
LABS = ["Coral Reef Diagnostics", "Tulsi Pathology Centre", "Harbour View Labs", "Saffron Clinical Laboratory",
        "Deccan Path Services", "Banyan Diagnostic Hub"]
FIRST = ["Nisha", "Karan", "Zoya", "Thomas", "Anil", "Rekha", "Sameer", "Divya", "Joseph", "Pooja", "Vikram", "Leela"]
LAST = ["Menon", "Gupta", "Pillai", "Fernandes", "Joshi", "Chatterjee", "Bose", "Qureshi", "Shetty", "Kapoor"]


class WriterV2(v1.Writer):
    COLS = {**v1.Writer.COLS,
            # unseen heading words
            "alt_headings_4col": [("Parameter", 0), ("Observed", 215), ("Unit(s)", 300), ("Normal Range", 375)],
            # unit column printed LEFT of the result column (label order on the page: name, units, result, range)
            "units_before_result": [("Test Name", 0), ("Result", 275), ("Units", 190), ("Reference Range", 355)],
            # five columns where the fifth is the specimen, not the method
            "specimen_5col": [("Investigation", 0), ("Result", 175), ("Unit", 240), ("Ref. Interval", 315),
                              ("Specimen", 440)]}

    def table_row(self, fam, row):
        if fam == "specimen_5col":
            row = {**row, "method": ""}
            page_idx, y = len(self.pages), self.y
            xs = [x for _, x in self.COLS[fam]]
            boxes = [self.text(v1.MARGIN + xs[0], y, row["name"], 9),
                     self.text(v1.MARGIN + xs[1], y, row["value"] + (f" {row['flag']}" if row["flag"] else ""), 9,
                               bold=bool(row["flag"])),
                     self.text(v1.MARGIN + xs[2], y, row["unit"], 9)]
            rng_lines = self.wrap(row["range"], xs[4] - xs[3] - 8) if row["range"] else []
            for k, ln in enumerate(rng_lines):
                boxes.append(self.text(v1.MARGIN + xs[3], y + k * 11, ln, 9))
            self.text(v1.MARGIN + xs[4], y, row["specimen"], 8)
            self.add_obs(row, page_idx, boxes)
            self.y += 11 * max(len(rng_lines) - 1, 0) + 16
            return
        super().table_row(fam, row)


def base_reports() -> list[dict]:
    r = random.Random(SEED)
    cats = [c for c in v1.POOL if c != "urine"]
    bases = []
    for i in range(N_BASES):
        family = FAMILIES[i % len(FAMILIES)]
        if family == "urine_qualitative":
            chosen = ["urine"]
        elif family == "package_multipage":
            chosen = r.sample(cats, k=r.choice([3, 4]))
        else:
            chosen = [r.choice(cats)]
        sections = []
        for c in chosen:
            pool = v1.POOL[c]
            k = len(pool) if len(pool) <= 6 else r.randint(5, len(pool))
            sections.append({"category": c, "title": v1.PACKAGE_SECTIONS[c],
                             "rows": [v1._row(a, r, family) for a in r.sample(pool, k)]})
        d = date(2025, 6, 1) + timedelta(days=r.randint(0, 540))
        fmt = r.choice(v1.DATE_FORMATS)
        dt = datetime(d.year, d.month, d.day, r.randint(7, 11), r.choice([5, 20, 40, 50]))
        special = None
        if family == "package_multipage":
            special = r.choice([None, "duplicate_page", "missing_page", "mixed_patient", "two_sample_dates"])
        bases.append({
            "base_id": f"H{i + 1:03d}", "family": family, "font": v1.FONTS[(i + 1) % 3] if family != "colon_list"
            else "helv", "lab": r.choice(LABS), "patient": f"{r.choice(FIRST)} {r.choice(LAST)}",
            "age": r.randint(19, 82), "sex": r.choice(["M", "F"]), "report_no": f"HX{r.randint(100000, 999999)}",
            "sample_date": d.isoformat(), "sample_date_text": dt.strftime(fmt),
            "fasting": r.choice(["", "Yes (10 hrs)", "No"]), "sections": sections, "special": special,
            "other_patient": f"{r.choice(FIRST)} {r.choice(LAST)}" if special == "mixed_patient" else None,
        })
    return bases


def _text_pdf(lines: list[str]) -> bytes:
    d = pymupdf.open()
    p = d.new_page(width=v1.PAGE_W, height=v1.PAGE_H)
    for k, s in enumerate(lines):
        p.insert_text((v1.MARGIN, 60 + 18 * k), s, fontname="helv", fontsize=11)
    return d.tobytes(no_new_id=True)


def negatives() -> list[tuple[str, str, bytes, dict]]:
    """New non-laboratory documents. Several contain numbers with units on purpose."""
    nl = {"expected_class": "non_laboratory"}
    out = [
        ("M001", "pharmacy_bill_pdf", _text_pdf([
            "CASH MEMO - Synthetic Pharmacy", "Item                 Qty   MRP     Amount",
            "Tab Sampleprazole 40 mg   10   8.50    85.00", "Cap Examplecillin 250 mg  15   6.00    90.00",
            "Syrup Testoline 100 mL    1    65.00   65.00", "Net amount                         240.00"]), nl),
        ("M002", "radiology_report_pdf", _text_pdf([
            "ULTRASOUND ABDOMEN (synthetic)", "Liver: 14.2 cm, normal echotexture.",
            "Right kidney: 10.1 x 4.6 cm. Left kidney: 10.4 x 4.9 cm.", "Gall bladder wall 2 mm.",
            "Impression: study within described limits (synthetic text)."]), nl),
        ("M003", "ecg_report_pdf", _text_pdf([
            "ECG REPORT (synthetic)", "Heart rate 78 bpm", "PR interval 160 ms", "QRS duration 92 ms",
            "QTc 418 ms", "Axis +45 degrees"]), nl),
        ("M004", "discharge_note_pdf", _text_pdf([
            "DISCHARGE NOTE (synthetic)", "Admitted 02/03/2026, discharged 05/03/2026.",
            "Advice: rest for 7 days, fluids 2.5 L per day.", "Follow up in OPD after 2 weeks.",
            "Weight 64 kg, height 162 cm."]), nl),
        ("M005", "vaccination_certificate_pdf", _text_pdf([
            "VACCINATION CERTIFICATE (synthetic)", "Dose 1: 0.5 mL intramuscular, 12/01/2026",
            "Dose 2: 0.5 mL intramuscular, 12/02/2026", "Batch EX-0001 (fictional)"]), nl),
    ]
    img = np.full((900, 700), 245, np.uint8)
    pil = Image.fromarray(img)
    from PIL import ImageDraw
    dr = ImageDraw.Draw(pil)
    for k, s in enumerate(["Appointment slip (synthetic)", "Token 27   Room 4", "Time 10:30 am",
                           "Fee 300.00", "Bring previous reports"]):
        dr.text((40, 60 + 40 * k), s, fill=20)
    buf = io.BytesIO()
    pil.save(buf, "PNG")
    out.append(("M006", "appointment_slip_png", buf.getvalue(), nl))
    return out


def build(write_dir: Path | None = None) -> dict:
    import cv2
    import pillow_heif
    cases, files = [], {}
    r = random.Random(SEED + 1)
    photo_i = 3          # a different starting condition from v1
    for base in base_reports():
        pdf, gt = WriterV2(base).render()
        bid = base["base_id"]
        meta = {"base_id": bid, "split": "holdout", "family": base["family"], "special": base["special"],
                "sample_date": base["sample_date"], "sample_date_text": base["sample_date_text"],
                "patient": base["patient"], "report_no": base["report_no"], "fasting": base["fasting"],
                "categories": [s["category"] for s in base["sections"]]}
        n_pages = len(gt["pages"])
        files[f"{bid}_native.pdf"] = pdf
        cases.append({**meta, "case_id": f"{bid}-native", "file": f"{bid}_native.pdf", "variant": "native_pdf",
                      "expected_class": "native_text_pdf" if n_pages == 1 else "multi_page_report", "gt": gt})
        files[f"{bid}_scan.pdf"] = v1.scanned_pdf(pdf, 7000 + int(bid[1:]))
        cases.append({**meta, "case_id": f"{bid}-scan", "file": f"{bid}_scan.pdf", "variant": "scanned_pdf",
                      "expected_class": "image_only_pdf" if n_pages == 1 else "multi_page_report", "gt": gt})
        if n_pages == 1:
            for k in range(2):
                cond = v1.PHOTO_CONDITIONS[photo_i % len(v1.PHOTO_CONDITIONS)]
                photo_i += 1
                jpg, m = v1.photo(pdf, cond, 90_000 + int(bid[1:]) * 10 + k)
                name = f"{bid}_photo_{cond}.jpg"
                gtp = {"pages": gt["pages"][:1], "observations": [
                    {**o, "visible": v1._visible(o["bbox_pt"], m)} for o in gt["observations"] if o["page"] == 1],
                    "image_mapping": m}
                files[name] = jpg
                cases.append({**meta, "case_id": f"{bid}-photo-{cond}", "file": name, "variant": "photo_jpeg",
                              "condition": cond, "expected_class": "mobile_photograph", "gt": gtp})
                if cond == "clean" and r.random() < 0.6:
                    files[f"{bid}_photo.heic"] = v1.heic(jpg)
                    cases.append({**meta, "case_id": f"{bid}-photo-heic", "file": f"{bid}_photo.heic",
                                  "variant": "photo_heic", "condition": "clean", "expected_class": "mobile_photograph",
                                  "gt": gtp})
            if int(bid[1:]) % 4 == 0:
                files[f"{bid}_screen.png"] = v1.screenshot_png(pdf)
                cases.append({**meta, "case_id": f"{bid}-screenshot", "file": f"{bid}_screen.png",
                              "variant": "screenshot_png", "expected_class": "screenshot",
                              "gt": {"pages": gt["pages"][:1],
                                     "observations": [o for o in gt["observations"] if o["page"] == 1],
                                     "image_mapping": {"points_to_pixels": np.diag([130 / 72, 130 / 72, 1]).tolist(),
                                                       "crop_height_px": None, "dpi": 130}}})
    for nid, kind, data, m in negatives():
        name = f"{nid}_{kind}.{'png' if kind.endswith('png') else 'pdf'}"
        files[name] = data
        cases.append({"case_id": nid, "base_id": nid, "split": "holdout", "family": "negative", "file": name,
                      "variant": kind, "expected_class": m["expected_class"], "gt": {"pages": [], "observations": []}})
    for c in cases:
        c["sha256"] = hashlib.sha256(files[c["file"]]).hexdigest()
    if write_dir is not None:
        write_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (write_dir / name).write_bytes(data)
    return {
        "version": "v2_holdout", "generator": GENERATOR_VERSION, "seed": SEED, "synthetic": True,
        "statement": "All documents are synthetic. No real patient report, laboratory or person is represented. "
                     "Ground truth is derived from the generator specification (not independent human annotation). "
                     "Generated and frozen before any Phase 21B extraction change; to be run once.",
        "new_families": list(NEW_FAMILIES),
        "libraries": {"pymupdf": pymupdf.VersionBind, "opencv": cv2.__version__, "numpy": np.__version__,
                      "pillow": Image.__version__, "pillow_heif": pillow_heif.__version__},
        "splits": {"dev": [], "validation": [], "holdout": sorted({c["base_id"] for c in cases})},
        "counts": {"base_reports": N_BASES, "negatives": len(negatives()), "documents": len(cases)},
        "cases": cases,
    }


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "manifest"
    if cmd == "manifest":
        m = build(Path(argv[2]) if len(argv) > 2 else None)
        MANIFEST.write_text(json.dumps(m, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {MANIFEST.relative_to(ROOT)}: {m['counts']}")
        return 0
    if cmd == "generate":
        out = Path(argv[2])
        saved = json.loads(MANIFEST.read_text(encoding="utf-8"))
        m = build(out)
        bad = [c["case_id"] for c, s in zip(m["cases"], saved["cases"]) if c["sha256"] != s["sha256"]]
        print(f"{len(m['cases'])} documents written to {out}; {len(bad)} differ from the manifest")
        return 1 if bad or len(m["cases"]) != len(saved["cases"]) else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
