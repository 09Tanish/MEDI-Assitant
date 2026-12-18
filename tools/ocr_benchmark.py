"""
Phase 21 synthetic laboratory-report benchmark (OCR-17): generator and manifest.

EVERYTHING HERE IS SYNTHETIC. People, laboratories, report numbers and values are invented. Values are drawn at
random around printed ranges so that layouts and numbers vary; they are not clinical examples and carry no clinical
meaning. The layout families are modelled on structural features described in public sources (column headings such
as "Test Name | Result | Units | Bio. Ref. Interval", method lines, "Page x of y" numbering, sectioned packages):
see docs/research/INDIAN_LAB_REPORT_FORMATS.md. They are NOT claimed to represent real Indian laboratory practice.

    python tools/ocr_benchmark.py manifest [OUTDIR]   # (re)write evaluation/ocr/manifest_v1.json (+ files to OUTDIR)
    python tools/ocr_benchmark.py generate OUTDIR     # write every document; verifies hashes against the manifest
    python tools/ocr_benchmark.py check OUTDIR        # verify an existing OUTDIR against the manifest

Documents are generated deterministically (fixed seeds, PyMuPDF base-14 fonts, OpenCV/Pillow with fixed
parameters). The manifest records each file's SHA-256 so a regenerated set can be proven identical; it records the
library versions used. Generated files are not committed (they are large); the manifest is.

Splits are by BASE report: every variant of a base report (native PDF, scanned PDF, photographs) is in the same split.
"""
from __future__ import annotations

import hashlib
import io
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "evaluation" / "ocr" / "manifest_v1.json"
GENERATOR_VERSION = "ocr-bench-gen-1.0.0"
N_BASES = 120
SEED = 21_2026

# --------------------------------------------------------------------------------------------- analyte pool
# (printed names, expected test_id or None, identity class, unit, range variants, decimals, value band, method,
#  specimen). identity: exact | method_dependent | unsupported (must NOT map to a catalogue test).
# Value bands are only for drawing synthetic numbers; they are not reference intervals.


@dataclass(frozen=True)
class Analyte:
    names: tuple[str, ...]
    test_id: str | None
    identity: str
    unit: str
    ranges: tuple[str, ...]
    dp: int
    band: tuple[float, float]
    method: str = ""
    specimen: str = "Serum"
    qualitative: tuple[str, ...] = ()


A = Analyte
POOL: dict[str, list[Analyte]] = {
    "cbc": [
        A(("Haemoglobin", "Hemoglobin", "Hb"), "hemoglobin", "exact", "g/dL",
          ("13.0 - 17.0", "12.0 - 15.0", "Male: 13.0 - 17.0 Female: 12.0 - 15.0"), 1, (9, 18), "Photometry", "Whole Blood EDTA"),
        A(("Total Leucocyte Count", "TLC", "WBC Count"), None, "unsupported", "10^3/uL", ("4.0 - 10.0",), 2, (3, 14),
          "Impedance", "Whole Blood EDTA"),
        A(("RBC Count", "Red Blood Cell Count"), None, "unsupported", "mill/cumm", ("4.5 - 5.5",), 2, (3.5, 6.2),
          "Impedance", "Whole Blood EDTA"),
        A(("PCV", "Haematocrit"), None, "unsupported", "%", ("40 - 50",), 1, (30, 55), "Calculated", "Whole Blood EDTA"),
        A(("MCV",), None, "unsupported", "fL", ("83 - 101",), 1, (70, 110), "Calculated", "Whole Blood EDTA"),
        A(("MCH", "Mean Corpuscular Hemoglobin"), None, "unsupported", "pg", ("27 - 32",), 1, (22, 36), "Calculated",
          "Whole Blood EDTA"),
        A(("MCHC",), None, "unsupported", "g/dL", ("31.5 - 34.5",), 1, (29, 37), "Calculated", "Whole Blood EDTA"),
        A(("Platelet Count",), None, "unsupported", "10^3/uL", ("150 - 410",), 0, (90, 480), "Impedance",
          "Whole Blood EDTA"),
        A(("Neutrophils",), None, "unsupported", "%", ("40 - 80",), 0, (30, 85), "Flow cytometry", "Whole Blood EDTA"),
        A(("ESR",), None, "unsupported", "mm/hr", ("0 - 20", "Male: 0 - 15 Female: 0 - 20"), 0, (2, 40), "Westergren",
          "Whole Blood EDTA"),
    ],
    "lipid": [
        A(("Total Cholesterol", "Cholesterol, Total", "Serum Cholesterol"), "cholesterol_total", "exact", "mg/dL",
          ("< 200", "Desirable: < 200"), 0, (120, 290), "CHOD-POD"),
        A(("Triglycerides", "Serum Triglycerides"), "triglycerides", "exact", "mg/dL", ("< 150",), 0, (60, 320), "GPO-PAP"),
        A(("HDL Cholesterol", "HDL-Cholesterol"), "hdl_cholesterol", "exact", "mg/dL", ("> 40", "40 - 60"), 0, (28, 75),
          "Direct"),
        A(("LDL Cholesterol (Calculated)", "LDL Cholesterol, Calculated"), "ldl_cholesterol", "method_dependent", "mg/dL",
          ("< 100",), 0, (60, 210), "Calculated"),
        A(("LDL Cholesterol Direct", "Direct LDL"), "ldl_cholesterol", "method_dependent", "mg/dL", ("< 100",), 0,
          (60, 210), "Direct"),
        A(("VLDL Cholesterol",), None, "unsupported", "mg/dL", ("< 30",), 0, (10, 60), "Calculated"),
        A(("Non-HDL Cholesterol",), None, "unsupported", "mg/dL", ("< 130",), 0, (80, 240), "Calculated"),
        A(("Total Cholesterol/HDL Ratio",), None, "unsupported", "", ("3.5 - 5.0",), 1, (2.5, 7.5), "Calculated"),
    ],
    "lft": [
        A(("Bilirubin Total", "Total Bilirubin"), None, "unsupported", "mg/dL", ("0.3 - 1.2",), 2, (0.2, 2.5), "Diazo"),
        A(("Bilirubin Direct", "Direct Bilirubin"), None, "unsupported", "mg/dL", ("< 0.2", "0.0 - 0.3"), 2, (0.05, 0.9),
          "Diazo"),
        A(("Bilirubin Indirect",), None, "unsupported", "mg/dL", ("0.1 - 1.0",), 2, (0.1, 1.8), "Calculated"),
        A(("SGOT (AST)", "AST (SGOT)", "SGOT"), "ast", "exact", "U/L", ("< 40", "8 - 48"), 0, (12, 95), "IFCC without P5P"),
        A(("SGPT (ALT)", "ALT (SGPT)", "SGPT"), "alt", "exact", "U/L", ("< 41", "7 - 56"), 0, (10, 120), "IFCC without P5P"),
        A(("Alkaline Phosphatase",), None, "unsupported", "U/L", ("40 - 129",), 0, (35, 220), "PNPP"),
        A(("GGT", "Gamma GT"), None, "unsupported", "U/L", ("< 60",), 0, (8, 120), "Szasz"),
        A(("Total Protein",), None, "unsupported", "g/dL", ("6.4 - 8.3",), 1, (5.5, 9), "Biuret"),
        A(("Albumin",), None, "unsupported", "g/dL", ("3.5 - 5.2",), 1, (2.8, 5.5), "BCG"),
        A(("A/G Ratio",), None, "unsupported", "", ("1.1 - 2.2",), 2, (0.8, 2.5), "Calculated"),
    ],
    "kft": [
        A(("Creatinine", "Serum Creatinine", "S. Creatinine"), "creatinine", "exact", "mg/dL",
          ("0.7 - 1.3", "M: 0.7 - 1.3 F: 0.6 - 1.1"), 2, (0.5, 2.1), "Jaffe"),
        A(("Urea", "Blood Urea"), None, "unsupported", "mg/dL", ("17 - 43",), 0, (12, 70), "Urease"),
        A(("Uric Acid",), None, "unsupported", "mg/dL", ("3.5 - 7.2",), 1, (2.5, 9.5), "Uricase"),
        A(("eGFR",), None, "unsupported", "mL/min/1.73m2", ("> 90",), 0, (40, 120), "CKD-EPI"),
        A(("Creatinine (Urine)", "Urine Creatinine"), None, "unsupported", "mg/dL", ("20 - 320",), 0, (30, 250),
          "Jaffe", "Urine"),
    ],
    "thyroid": [
        A(("TSH", "TSH (Ultrasensitive)", "Thyroid Stimulating Hormone"), "tsh", "exact", "uIU/mL",
          ("0.4 - 4.0", "0.27 - 4.20", "1st Trimester: 0.1 - 2.5 2nd Trimester: 0.2 - 3.0"), 2, (0.2, 9), "CLIA"),
        A(("T3 Total", "Total T3"), None, "unsupported", "ng/dL", ("80 - 200",), 0, (60, 230), "CLIA"),
        A(("T4 Total", "Total T4"), None, "unsupported", "ug/dL", ("5.1 - 14.1",), 1, (4, 16), "CLIA"),
        A(("Free T4", "FT4"), None, "unsupported", "ng/dL", ("0.93 - 1.7",), 2, (0.7, 2.1), "CLIA"),
        A(("Free T3",), None, "unsupported", "pg/mL", ("2.0 - 4.4",), 2, (1.6, 5.2), "CLIA"),
    ],
    "diabetes": [
        A(("Fasting Blood Sugar", "Glucose Fasting", "Fasting Plasma Glucose"), "glucose_fasting", "exact", "mg/dL",
          ("70 - 100",), 0, (72, 190), "Hexokinase", "Fluoride Plasma"),
        A(("Glucose Random", "Random Blood Sugar"), None, "unsupported", "mg/dL", ("70 - 140",), 0, (80, 260),
          "Hexokinase", "Fluoride Plasma"),
        A(("Glucose PP", "Post Prandial Blood Sugar"), None, "unsupported", "mg/dL", ("< 140",), 0, (90, 280),
          "Hexokinase", "Fluoride Plasma"),
        A(("HbA1c", "Glycated Haemoglobin"), "hba1c", "exact", "%", ("4.0 - 5.6", "< 5.7"), 1, (4.6, 10.5), "HPLC",
          "Whole Blood EDTA"),
        A(("Estimated Average Glucose",), None, "unsupported", "mg/dL", ("",), 0, (90, 250), "Calculated",
          "Whole Blood EDTA"),
    ],
    "urine": [
        A(("Colour",), None, "unsupported", "", ("Pale Yellow",), 0, (0, 0), "Visual", "Urine",
          ("Pale Yellow", "Yellow", "Straw")),
        A(("pH",), None, "unsupported", "", ("5.0 - 8.0",), 1, (5, 7.5), "Dipstick", "Urine"),
        A(("Specific Gravity",), None, "unsupported", "", ("1.005 - 1.030",), 3, (1.005, 1.03), "Dipstick", "Urine"),
        A(("Urine Protein", "Protein (Urine)"), None, "unsupported", "", ("Nil",), 0, (0, 0), "Dipstick", "Urine",
          ("Nil", "Trace", "Positive (+)")),
        A(("Urine Glucose", "Glucose (Urine)"), None, "unsupported", "", ("Nil",), 0, (0, 0), "Dipstick", "Urine",
          ("Nil", "Negative", "Positive (++)")),
        A(("Pus Cells",), None, "unsupported", "/hpf", ("0 - 5",), 0, (0, 0), "Microscopy", "Urine",
          ("2-3", "0-1", "4-6")),
        A(("Ketone Bodies",), None, "unsupported", "", ("Negative",), 0, (0, 0), "Dipstick", "Urine",
          ("Negative", "Positive")),
    ],
    "iron": [
        A(("Serum Iron", "Iron"), None, "unsupported", "ug/dL", ("65 - 175",), 0, (30, 190), "Ferrozine"),
        A(("TIBC",), None, "unsupported", "ug/dL", ("250 - 450",), 0, (220, 480), "Calculated"),
        A(("Transferrin Saturation",), None, "unsupported", "%", ("20 - 50",), 1, (8, 55), "Calculated"),
        A(("Ferritin", "Serum Ferritin"), None, "unsupported", "ng/mL", ("30 - 400",), 1, (8, 420), "CLIA"),
    ],
    "vitamins": [
        A(("Vitamin D (25-OH)", "25-OH Vitamin D", "25-Hydroxy Vitamin D"), "vitamin_d_25oh", "exact", "ng/mL",
          ("30 - 100", "Deficiency: < 20 Insufficiency: 20 - 29 Sufficiency: 30 - 100"), 1, (8, 70), "CLIA"),
        A(("Vitamin B12", "Vitamin B-12"), "vitamin_b12", "exact", "pg/mL", ("211 - 911", "197 - 771"), 0, (120, 900),
          "CLIA"),
        A(("Vitamin D3",), None, "unsupported", "ng/mL", ("",), 1, (8, 60), "LC-MS/MS"),
        A(("Folic Acid", "Folate"), None, "unsupported", "ng/mL", ("> 5.38",), 2, (3, 20), "CLIA"),
    ],
    "electrolytes": [
        A(("Sodium",), None, "unsupported", "mmol/L", ("136 - 145",), 0, (128, 150), "ISE Indirect"),
        A(("Potassium",), None, "unsupported", "mmol/L", ("3.5 - 5.1",), 1, (3.0, 5.9), "ISE Indirect"),
        A(("Chloride",), None, "unsupported", "mmol/L", ("98 - 107",), 0, (92, 112), "ISE Indirect"),
        A(("Calcium",), None, "unsupported", "mg/dL", ("8.6 - 10.2",), 1, (7.8, 11), "Arsenazo III"),
    ],
}
PACKAGE_SECTIONS = {"cbc": "HAEMATOLOGY", "lipid": "LIPID PROFILE", "lft": "LIVER FUNCTION TEST",
                    "kft": "KIDNEY FUNCTION TEST", "thyroid": "THYROID PROFILE", "diabetes": "DIABETES PANEL",
                    "urine": "URINE ROUTINE EXAMINATION", "iron": "IRON STUDIES", "vitamins": "VITAMINS",
                    "electrolytes": "ELECTROLYTES"}
FAMILIES = ("ruled_4col", "unruled_5col_method", "flag_column", "method_line", "wrapped_narrow", "colon_list",
            "package_multipage", "urine_qualitative")
LABS = ["Sunrise Diagnostics Laboratory", "Riverside Pathology Labs", "Lotus Health Diagnostics", "Greenleaf Path Lab",
        "Kaveri Clinical Laboratory", "Indus Diagnostic Centre", "Nilgiri Labs", "Ganga Pathology Services"]
FIRST = ["Asha", "Ravi", "Meera", "John", "Farah", "Arjun", "Lakshmi", "Imran", "Priya", "Suresh", "Kavya", "Deepak"]
LAST = ["Verma", "Kumar", "Iyer", "Mathew", "Khan", "Reddy", "Nair", "Sheikh", "Das", "Patel", "Rao", "Singh"]
DATE_FORMATS = ("%d/%m/%Y", "%d-%b-%Y", "%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y %I:%M %p", "%d %b %Y")
FONTS = ("helv", "tiro", "cour")
PHOTO_CONDITIONS = ("clean", "perspective", "blur", "low_light", "shadow", "glare", "rotated_90", "cropped",
                    "low_resolution", "perspective_shadow")


# --------------------------------------------------------------------------------------------- base reports
def _fmt(v: float, dp: int) -> str:
    return f"{v:.{dp}f}"


def _simple_bounds(rng_text: str):
    import re
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*", rng_text)
    if m:
        return float(m[1]), float(m[2])
    m = re.fullmatch(r"\s*<\s*(\d+(?:\.\d+)?)\s*", rng_text)
    if m:
        return None, float(m[1])
    m = re.fullmatch(r"\s*>\s*(\d+(?:\.\d+)?)\s*", rng_text)
    if m:
        return float(m[1]), None
    return None


def _row(an: Analyte, r: random.Random, family: str) -> dict:
    name = r.choice(an.names)
    rng_text = r.choice(an.ranges)
    if an.qualitative:
        value = r.choice(an.qualitative)
    else:
        lo, hi = an.band
        value = _fmt(r.uniform(lo, hi), an.dp)
        if an.test_id == "vitamin_b12" and r.random() < 0.15:          # censored results, as printed
            value = "> 2000"
        elif an.test_id is None and an.dp >= 2 and r.random() < 0.10:
            value = "< 0.05"
    flag = ""
    b = _simple_bounds(rng_text) if not an.qualitative else None
    try:
        v = float(value)
    except ValueError:
        v = None
    if b and v is not None:
        if b[0] is not None and v < b[0]:
            flag = "L"
        elif b[1] is not None and v > b[1]:
            flag = "H"
    stratified = bool(rng_text) and _simple_bounds(rng_text) is None and not an.qualitative
    return {"name": name, "test_id": an.test_id, "identity": an.identity, "value": value, "unit": an.unit,
            "range": rng_text, "range_stratified": stratified, "flag": flag,
            "method": an.method if family in ("unruled_5col_method", "method_line", "package_multipage") else "",
            "specimen": an.specimen, "qualitative": bool(an.qualitative)}


def base_reports() -> list[dict]:
    r = random.Random(SEED)
    bases = []
    cats = list(POOL)
    for i in range(N_BASES):
        family = FAMILIES[i % len(FAMILIES)]
        if family == "urine_qualitative":
            chosen = ["urine"]
        elif family == "package_multipage":
            chosen = r.sample([c for c in cats if c != "urine"], k=r.choice([3, 4]))
        else:
            chosen = [cats[(i // len(FAMILIES) + i) % (len(cats) - 1)] if cats[(i // len(FAMILIES) + i) %
                                                                                (len(cats) - 1)] != "urine" else "lipid"]
        sections = []
        for c in chosen:
            pool = POOL[c]
            k = len(pool) if len(pool) <= 6 else r.randint(5, len(pool))
            sections.append({"category": c, "title": PACKAGE_SECTIONS[c],
                             "rows": [_row(a, r, family) for a in r.sample(pool, k)]})
        from datetime import date, datetime, timedelta
        d = date(2025, 1, 1) + timedelta(days=r.randint(0, 600))
        fmt = r.choice(DATE_FORMATS)
        dt = datetime(d.year, d.month, d.day, r.randint(7, 11), r.choice([0, 15, 32, 45]))
        patient = f"{r.choice(FIRST)} {r.choice(LAST)}"
        special = None
        if family == "package_multipage":
            special = r.choice([None, None, "duplicate_page", "missing_page", "mixed_patient", "two_sample_dates"])
        bases.append({
            "base_id": f"B{i + 1:03d}", "family": family, "font": FONTS[i % 3] if family != "colon_list" else "helv",
            "lab": r.choice(LABS), "patient": patient, "age": r.randint(19, 82), "sex": r.choice(["M", "F"]),
            "report_no": f"LN{r.randint(100000, 999999)}", "sample_date": d.isoformat(),
            "sample_date_text": dt.strftime(fmt), "fasting": r.choice(["", "Yes (12 hrs)", "No"]),
            "sections": sections, "special": special,
            "other_patient": f"{r.choice(FIRST)} {r.choice(LAST)}" if special == "mixed_patient" else None,
        })
    return bases


def split_of(base_id: str) -> str:
    h = int(hashlib.sha256(f"{SEED}:{base_id}".encode()).hexdigest(), 16) % 100
    return "dev" if h < 40 else ("validation" if h < 60 else "holdout")


# --------------------------------------------------------------------------------------------- PDF rendering
PAGE_W, PAGE_H = 595, 842
MARGIN = 40


class Writer:
    """Draws one base report into a PyMuPDF document and records ground truth with boxes (PDF points)."""

    def __init__(self, base: dict):
        self.b, self.doc, self.font = base, pymupdf.open(), base["font"]
        self.pages: list[dict] = []
        self.obs: list[dict] = []
        self.page = None
        self.y = 0.0

    def text(self, x, y, s, size=9, bold=False, color=(0, 0, 0)):
        if not s:
            return (x, y, x, y)
        fn = {"helv": "hebo" if bold else "helv", "tiro": "tibo" if bold else "tiro",
              "cour": "cobo" if bold else "cour"}[self.font]
        self.page.insert_text((x, y), s, fontname=fn, fontsize=size, color=color)
        return (x, y - size * 0.8, x + pymupdf.get_text_length(s, fontname=fn, fontsize=size), y + size * 0.25)

    def width(self, s, size=9):
        return pymupdf.get_text_length(s, fontname=self.font, fontsize=size)

    def new_page(self, patient: str, sample_text: str, page_no: int, total: int | None):
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        b = self.b
        self.text(MARGIN, 50, b["lab"], 14, bold=True)
        self.text(MARGIN, 64, "NABL-style accredited laboratory (synthetic)  |  Tel: 000-0000000", 7)
        self.page.draw_line((MARGIN, 70), (PAGE_W - MARGIN, 70), width=0.8)
        self.text(MARGIN, 86, f"Patient Name : {patient}", 9)
        self.text(330, 86, f"Age/Sex : {b['age']} Y/{b['sex']}", 9)
        self.text(MARGIN, 99, f"Lab No : {b['report_no']}", 9)
        self.text(330, 99, f"Sample Collected : {sample_text}", 9)
        self.text(MARGIN, 112, "Ref. By : Self", 9)
        if b["fasting"]:
            self.text(330, 112, f"Fasting : {b['fasting']}", 9)
        self.page.draw_line((MARGIN, 118), (PAGE_W - MARGIN, 118), width=0.5)
        if total:
            self.text(PAGE_W - 110, PAGE_H - 25, f"Page {page_no} of {total}", 8)
        self.text(MARGIN, PAGE_H - 25, "*** Synthetic benchmark document - not a medical record ***", 7)
        self.pages.append({"page": len(self.pages) + 1, "patient": patient, "sample_text": sample_text,
                           "printed_page_no": page_no if total else None})
        self.y = 136

    # ------------------------------------------------------------------ table layouts
    COLS = {
        "ruled_4col": [("Test Name", 0), ("Result", 205), ("Units", 285), ("Bio. Ref. Interval", 365)],
        "unruled_5col_method": [("Test", 0), ("Result", 170), ("Unit", 235), ("Reference Range", 310),
                                ("Method", 420)],
        "flag_column": [("Investigation", 0), ("Observed Value", 175), ("Flag", 260), ("Units", 295),
                        ("Biological Reference Interval", 365)],
        "method_line": [("Test Description", 0), ("Value", 200), ("Unit", 270), ("Reference Interval", 350)],
        "wrapped_narrow": [("Test", 0), ("Result", 110), ("Unit", 170), ("Ref. Range", 250)],
        "package_multipage": [("Test Name", 0), ("Result", 190), ("Units", 260), ("Bio. Ref. Interval", 335),
                              ("Method", 440)],
        "urine_qualitative": [("Parameter", 0), ("Result", 190), ("Unit", 290), ("Reference", 360)],
    }

    def header_row(self, fam):
        y = self.y
        for label, x in self.COLS[fam]:
            self.text(MARGIN + x, y, label, 9, bold=True)
        if fam in ("ruled_4col", "package_multipage"):
            self.page.draw_rect(pymupdf.Rect(MARGIN - 3, y - 11, PAGE_W - MARGIN + 3, y + 4), width=0.6)
        else:
            self.page.draw_line((MARGIN, y + 4), (PAGE_W - MARGIN, y + 4), width=0.5)
        self.y += 18

    def add_obs(self, row, page_idx, boxes):
        xs = [b for b in boxes if b[2] > b[0]]
        bbox = [min(b[0] for b in xs), min(b[1] for b in xs), max(b[2] for b in xs), max(b[3] for b in xs)]
        self.obs.append({**row, "page": page_idx, "bbox_pt": [round(v, 2) for v in bbox]})

    def wrap(self, s, max_w, size=9):
        words, lines, cur = s.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if self.width(t, size) > max_w and cur:
                lines.append(cur)
                cur = w
            else:
                cur = t
        return lines + ([cur] if cur else [])

    def table_row(self, fam, row):
        cols = dict((label, x) for label, x in self.COLS[fam])
        xs = [x for _, x in self.COLS[fam]]
        page_idx = len(self.pages)
        y = self.y
        boxes = []
        size = 9
        if fam == "wrapped_narrow":
            name_lines = self.wrap(row["name"], 100)
            range_lines = self.wrap(row["range"], 140) if row["range"] else []
            for k, ln in enumerate(name_lines):
                boxes.append(self.text(MARGIN, y + k * 11, ln, size))
            boxes.append(self.text(MARGIN + xs[1], y, row["value"] + (f" {row['flag']}" if row["flag"] else ""), size,
                                   bold=bool(row["flag"])))
            boxes.append(self.text(MARGIN + xs[2], y, row["unit"], size))
            for k, ln in enumerate(range_lines):
                boxes.append(self.text(MARGIN + xs[3], y + k * 11, ln, size))
            self.add_obs(row, page_idx, boxes)
            self.y += 11 * max(len(name_lines), len(range_lines), 1) + 6
            return
        boxes.append(self.text(MARGIN + xs[0], y, row["name"], size))
        vx = xs[1]
        boxes.append(self.text(MARGIN + vx, y, row["value"] + (f" {row['flag']}" if row["flag"] and fam not in
                                                                ("flag_column",) else ""), size,
                               bold=bool(row["flag"])))
        if fam == "flag_column":
            boxes.append(self.text(MARGIN + xs[2], y, row["flag"], size, bold=True))
            boxes.append(self.text(MARGIN + xs[3], y, row["unit"], size))
            boxes.append(self.text(MARGIN + xs[4], y, row["range"], size))
        else:
            boxes.append(self.text(MARGIN + xs[2], y, row["unit"], size))
            rng_lines = self.wrap(row["range"], (xs[4] - xs[3] - 8) if len(xs) > 4 else 185) if row["range"] else []
            for k, ln in enumerate(rng_lines):
                boxes.append(self.text(MARGIN + xs[3], y + k * 11, ln, size))
            if len(xs) > 4 and row["method"]:
                boxes.append(self.text(MARGIN + xs[4], y, row["method"], 8))
            self.y += 11 * max(len(rng_lines) - 1, 0)
        self.add_obs(row, page_idx, boxes)
        if fam == "ruled_4col":
            self.page.draw_line((MARGIN - 3, y + 5), (PAGE_W - MARGIN + 3, y + 5), width=0.3)
        self.y += 16
        if fam == "method_line" and row["method"]:
            self.text(MARGIN + 10, self.y - 4, f"Method : {row['method']}", 7, color=(0.3, 0.3, 0.3))
            self.y += 9
        _ = cols

    def colon_row(self, row):
        page_idx = len(self.pages)
        parts = f"{row['name']} : {row['value']}" + (f" {row['unit']}" if row["unit"] else "")
        if row["range"]:
            parts += f"   (Ref: {row['range']})"
        if row["flag"]:
            parts += f"  [{row['flag']}]"
        box = self.text(MARGIN + 10, self.y, parts, 9)
        self.add_obs(row, page_idx, [box])
        self.y += 15

    def render(self) -> tuple[bytes, dict]:
        b, fam = self.b, self.b["family"]
        sections = b["sections"]
        rows_per_page = 13 if fam == "package_multipage" else 40
        multipage = fam == "package_multipage"
        # lay out rows into pages first (package reports: one or more sections per page)
        pages_rows: list[list] = [[]]
        for sec in sections:
            for row in sec["rows"]:
                if multipage and len(pages_rows[-1]) >= rows_per_page:
                    pages_rows.append([])
                pages_rows[-1].append((sec["title"], row))
        total = len(pages_rows)
        dates = [b["sample_date_text"]] * total
        patients = [b["patient"]] * total
        if b["special"] == "two_sample_dates" and total > 1:
            dates[-1] = "02/02/2026"
        if b["special"] == "mixed_patient" and total > 1:
            patients[-1] = b["other_patient"]
        for p_i, rows in enumerate(pages_rows):
            self.new_page(patients[p_i], dates[p_i], p_i + 1, total if multipage else None)
            last_title = None
            if fam != "colon_list":
                self.header_row(fam)
            for title, row in rows:
                if title != last_title and (multipage or fam == "colon_list"):
                    self.text(MARGIN, self.y, title, 10, bold=True)
                    self.y += 15
                    last_title = title
                if fam == "colon_list":
                    self.colon_row(row)
                else:
                    self.table_row(fam, row)
            self.text(MARGIN, min(self.y + 20, PAGE_H - 60), "--- End of section ---", 8)
        gt_pages = list(self.pages)
        removed = None
        if b["special"] == "duplicate_page" and total > 1:
            copy = pymupdf.open(stream=self.doc.tobytes(no_new_id=True), filetype="pdf")
            self.doc.insert_pdf(copy, from_page=total - 1, to_page=total - 1)   # exact copy appended
            gt_pages.append({**gt_pages[-1], "page": len(gt_pages) + 1, "duplicate_of": total})
        if b["special"] == "missing_page" and total > 2:
            removed = 2
            self.doc.delete_page(1)
            gt_pages = [p for p in gt_pages if p["page"] != 2]
            self.obs = [o for o in self.obs if o["page"] != 2]
            renum = {p["page"]: i for i, p in enumerate(gt_pages, start=1)}
            for p in gt_pages:
                p["page"] = renum[p["page"]]
            for o in self.obs:
                o["page"] = renum[o["page"]]
        data = self.doc.tobytes(garbage=3, deflate=True, no_new_id=True)
        gt = {"pages": gt_pages, "observations": self.obs, "removed_printed_page": removed}
        return data, gt


# --------------------------------------------------------------------------------------------- image variants
def _render_page(pdf: bytes, index: int, dpi: int) -> np.ndarray:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        pix = doc[index].get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB)
        return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3).copy()


def _jpeg(img: np.ndarray, quality=85, exif_camera=True) -> bytes:
    im = Image.fromarray(img)
    buf = io.BytesIO()
    exif = Image.Exif()
    if exif_camera:
        exif[0x010F] = "SynthCam"          # Make
        exif[0x0110] = "BenchPhone 1"       # Model
    im.save(buf, "JPEG", quality=quality, exif=exif.tobytes(), optimize=False)
    return buf.getvalue()


def scanned_pdf(pdf: bytes, seed: int) -> bytes:
    """Rasterise each page at 200 dpi, add mild noise and skew, and wrap the images in a new image-only PDF."""
    import cv2
    rs = np.random.default_rng(seed)
    out = pymupdf.open()
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        n = doc.page_count
    for i in range(n):
        img = cv2.cvtColor(_render_page(pdf, i, 200), cv2.COLOR_RGB2GRAY)
        h, w = img.shape
        angle = float(rs.uniform(-1.2, 1.2))
        M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        img = cv2.warpAffine(img, M, (w, h), borderValue=255, flags=cv2.INTER_LINEAR)
        noise = rs.normal(0, 9, img.shape)
        img = np.clip(img.astype(np.float32) * 0.96 + 6 + noise, 0, 255).astype(np.uint8)
        ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
        page = out.new_page(width=PAGE_W, height=PAGE_H)
        page.insert_image(page.rect, stream=enc.tobytes())
    data = out.tobytes(garbage=3, deflate=True, no_new_id=True)
    return data


def photo(pdf: bytes, condition: str, seed: int) -> tuple[bytes, dict]:
    """Simulated phone photograph of page 1. Returns JPEG bytes and the 3x3 mapping from page points to pixels."""
    import cv2
    rs = np.random.default_rng(seed)
    dpi = 110 if condition == "low_resolution" else 170
    page = _render_page(pdf, 0, dpi)
    ph, pw = page.shape[:2]
    W, H = int(pw * 1.25), int(ph * 1.18)
    bg = np.clip(rs.normal(120, 18, (H, W, 3)), 0, 255).astype(np.uint8)
    bg = cv2.GaussianBlur(bg, (0, 0), 6)
    src = np.float32([[0, 0], [pw, 0], [pw, ph], [0, ph]])
    ox, oy = (W - pw) / 2, (H - ph) / 2
    dst = np.float32([[ox, oy], [ox + pw, oy], [ox + pw, oy + ph], [ox, oy + ph]])
    if condition in ("perspective", "perspective_shadow"):
        j = rs.uniform(0.03, 0.07, size=(4, 2)) * [pw, ph]
        dst = dst + np.float32([[j[0, 0], j[0, 1]], [-j[1, 0], j[1, 1] * 0.5], [-j[2, 0] * 0.5, -j[2, 1] * 0.3],
                                [j[3, 0] * 0.4, -j[3, 1] * 0.2]])
    else:
        ang = np.deg2rad(rs.uniform(-2.5, 2.5))
        c = np.float32([W / 2, H / 2])
        R = np.float32([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]])
        dst = ((dst - c) @ R.T + c).astype(np.float32)
    Hm = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(page, Hm, (W, H), borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    mask = cv2.warpPerspective(np.full((ph, pw), 255, np.uint8), Hm, (W, H))
    img = np.where(mask[..., None] > 0, warped, bg).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    light = 1.0 - 0.10 * (xx / W) - 0.06 * (yy / H)                 # mild uneven lighting in every photo
    if condition in ("shadow", "perspective_shadow"):
        edge = (xx * 0.6 + yy * 0.8) / (W * 0.6 + H * 0.8)
        light *= np.where(edge > rs.uniform(0.45, 0.6), 0.55, 1.0)
        light = cv2.GaussianBlur(light, (0, 0), 25)
    if condition == "low_light":
        light *= 0.45
    img = img * light[..., None]
    if condition == "glare":
        cx, cy = rs.uniform(0.3, 0.7) * W, rs.uniform(0.3, 0.6) * H
        img += 230 * np.exp(-(((xx - cx) ** 2) / (2 * (W * 0.09) ** 2) + ((yy - cy) ** 2) / (2 * (H * 0.05) ** 2)))[
            ..., None]
    img += rs.normal(0, 5 if condition != "low_light" else 9, img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    if condition == "blur":
        img = cv2.GaussianBlur(img, (0, 0), 1.9)
    else:
        img = cv2.GaussianBlur(img, (0, 0), 0.6)
    T = np.diag([dpi / 72, dpi / 72, 1.0])
    full = Hm @ T                                                    # page points -> photo pixels
    if condition == "rotated_90":
        img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        R90 = np.array([[0, -1, H - 1], [1, 0, 0], [0, 0, 1]], dtype=np.float64)
        full = R90 @ full
    crop_y = None
    if condition == "cropped":
        crop_y = int(H * 0.62)
        img = img[:crop_y]
    return _jpeg(img, quality=82), {"points_to_pixels": full.tolist(), "crop_height_px": crop_y, "dpi": dpi}


def _visible(bbox_pt, m) -> bool:
    if not m.get("crop_height_px"):
        return True
    P = np.array(m["points_to_pixels"])
    x0, y0, x1, y1 = bbox_pt
    pts = np.array([[x0, y0, 1], [x1, y0, 1], [x1, y1, 1], [x0, y1, 1]], dtype=np.float64) @ P.T
    ys = pts[:, 1] / pts[:, 2]
    return bool(ys.max() < m["crop_height_px"] - 4)


def screenshot_png(pdf: bytes) -> bytes:
    img = _render_page(pdf, 0, 130)
    buf = io.BytesIO()
    Image.fromarray(img).save(buf, "PNG", optimize=False)
    return buf.getvalue()


def heic(jpeg_bytes: bytes) -> bytes:
    import pillow_heif
    pillow_heif.register_heif_opener()
    im = Image.open(io.BytesIO(jpeg_bytes))
    buf = io.BytesIO()
    im.save(buf, "HEIF", quality=85)
    return buf.getvalue()


def negatives() -> list[tuple[str, str, bytes, dict]]:
    """Documents that are not laboratory reports (must be refused or classified as non-laboratory)."""
    out = []
    d = pymupdf.open()
    p = d.new_page(width=PAGE_W, height=PAGE_H)
    for k, s in enumerate(["TAX INVOICE (synthetic)", "Item  Qty  Rate  Amount", "Consultation  1  500.00  500.00",
                           "Medicines  3  120.00  360.00", "Total  860.00", "GSTIN: 00AAAAA0000A0Z0"]):
        p.insert_text((MARGIN, 60 + 18 * k), s, fontname="helv", fontsize=11)
    out.append(("N001", "invoice_pdf", d.tobytes(no_new_id=True), {"expected_class": "non_laboratory"}))
    d = pymupdf.open()
    p = d.new_page(width=PAGE_W, height=PAGE_H)
    for k, s in enumerate(["Dr. A. Synthetic, MBBS (fictional)", "Rx", "1. Tab Example 500 mg  1-0-1  x 5 days",
                           "2. Syrup Sample 10 mL  0-0-1", "Review after one week"]):
        p.insert_text((MARGIN, 60 + 18 * k), s, fontname="helv", fontsize=11)
    out.append(("N002", "prescription_pdf", d.tobytes(no_new_id=True), {"expected_class": "non_laboratory"}))
    d = pymupdf.open()
    d.new_page(width=PAGE_W, height=PAGE_H)
    out.append(("N003", "blank_pdf", d.tobytes(no_new_id=True), {"expected_class": "unsupported"}))
    rs = np.random.default_rng(3)
    yy, xx = np.mgrid[0:900, 0:700]
    img = (60 + 120 * np.exp(-((xx - 350) ** 2 / 2e4 + (yy - 450) ** 2 / 6e4)) + rs.normal(0, 8, (900, 700)))
    img = np.clip(img, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(img).save(buf, "PNG")
    out.append(("N004", "radiograph_like_png", buf.getvalue(), {"expected_class": "unsupported"}))
    return out


# --------------------------------------------------------------------------------------------- build
def build(write_dir: Path | None = None) -> dict:
    import cv2
    import pillow_heif
    cases = []
    files: dict[str, bytes] = {}
    r = random.Random(SEED + 1)
    photo_i = 0
    for base in base_reports():
        split = split_of(base["base_id"])
        pdf, gt = Writer(base).render()
        bid = base["base_id"]
        meta = {"base_id": bid, "split": split, "family": base["family"], "special": base["special"],
                "sample_date": base["sample_date"], "sample_date_text": base["sample_date_text"],
                "patient": base["patient"], "report_no": base["report_no"], "fasting": base["fasting"],
                "categories": [s["category"] for s in base["sections"]]}
        n_pages = len(gt["pages"])
        files[f"{bid}_native.pdf"] = pdf
        cases.append({**meta, "case_id": f"{bid}-native", "file": f"{bid}_native.pdf", "variant": "native_pdf",
                      "expected_class": "native_text_pdf" if n_pages == 1 else "multi_page_report",
                      "gt": gt})
        files[f"{bid}_scan.pdf"] = scanned_pdf(pdf, int(bid[1:]))
        cases.append({**meta, "case_id": f"{bid}-scan", "file": f"{bid}_scan.pdf", "variant": "scanned_pdf",
                      "expected_class": "image_only_pdf" if n_pages == 1 else "multi_page_report", "gt": gt})
        if n_pages == 1:
            for k in range(2):
                cond = PHOTO_CONDITIONS[photo_i % len(PHOTO_CONDITIONS)]
                photo_i += 1
                jpg, m = photo(pdf, cond, int(bid[1:]) * 10 + k)
                name = f"{bid}_photo_{cond}.jpg"
                gtp = {"pages": gt["pages"][:1], "observations": [
                    {**o, "visible": _visible(o["bbox_pt"], m)} for o in gt["observations"] if o["page"] == 1],
                    "image_mapping": m}
                files[name] = jpg
                cases.append({**meta, "case_id": f"{bid}-photo-{cond}", "file": name, "variant": "photo_jpeg",
                              "condition": cond, "expected_class": "mobile_photograph", "gt": gtp})
                if cond == "clean" and r.random() < 0.6:
                    files[f"{bid}_photo.heic"] = heic(jpg)
                    cases.append({**meta, "case_id": f"{bid}-photo-heic", "file": f"{bid}_photo.heic",
                                  "variant": "photo_heic", "condition": "clean", "expected_class": "mobile_photograph",
                                  "gt": gtp})
            if int(bid[1:]) % 5 == 0:
                files[f"{bid}_screen.png"] = screenshot_png(pdf)
                cases.append({**meta, "case_id": f"{bid}-screenshot", "file": f"{bid}_screen.png",
                              "variant": "screenshot_png", "expected_class": "screenshot",
                              "gt": {"pages": gt["pages"][:1],
                                     "observations": [o for o in gt["observations"] if o["page"] == 1],
                                     "image_mapping": {"points_to_pixels": np.diag([130 / 72, 130 / 72, 1]).tolist(),
                                                       "crop_height_px": None, "dpi": 130}}})
    for nid, kind, data, m in negatives():
        ext = "png" if kind.endswith("png") else "pdf"
        name = f"{nid}_{kind}.{ext}"
        files[name] = data
        cases.append({"case_id": nid, "base_id": nid, "split": split_of(nid), "family": "negative", "file": name,
                      "variant": kind, "expected_class": m["expected_class"], "gt": {"pages": [], "observations": []}})
    for c in cases:
        c["sha256"] = hashlib.sha256(files[c["file"]]).hexdigest()
    if write_dir is not None:
        write_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (write_dir / name).write_bytes(data)
    manifest = {
        "version": "v1", "generator": GENERATOR_VERSION, "seed": SEED, "synthetic": True,
        "statement": "All documents are synthetic. No real patient report, laboratory or person is represented. "
                     "Ground truth is derived from the generator specification (not independent human annotation).",
        "libraries": {"pymupdf": pymupdf.VersionBind, "opencv": cv2.__version__, "numpy": np.__version__,
                      "pillow": Image.__version__, "pillow_heif": pillow_heif.__version__},
        "splits": {s: sorted({c["base_id"] for c in cases if c["split"] == s}) for s in ("dev", "validation",
                                                                                          "holdout")},
        "counts": {"base_reports": N_BASES, "negatives": len(negatives()), "documents": len(cases)},
        "cases": cases,
    }
    return manifest


def _canonical(m: dict) -> str:
    return json.dumps(m, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "manifest"
    if cmd == "manifest":
        m = build(Path(argv[2]) if len(argv) > 2 else None)
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text(_canonical(m), encoding="utf-8")
        print(f"wrote {MANIFEST.relative_to(ROOT)}: {m['counts']}")
        return 0
    if cmd in ("generate", "check"):
        out = Path(argv[2])
        saved = json.loads(MANIFEST.read_text(encoding="utf-8"))
        if cmd == "generate":
            build(out)
        bad = [c["file"] for c in saved["cases"]
               if not (out / c["file"]).exists() or hashlib.sha256((out / c["file"]).read_bytes()).hexdigest()
               != c["sha256"]]
        if bad:
            print(f"{len(bad)} file(s) differ from the manifest, e.g. {bad[:5]}")
            return 1
        print(f"{len(saved['cases'])} documents match manifest {saved['version']}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
