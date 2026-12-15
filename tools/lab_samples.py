"""
Synthetic laboratory reports for tests, demos and the extraction evaluation.

Everything here is invented: the people, laboratories and values are fictional
and are NOT clinical examples. Reports are drawn with PyMuPDF's built-in
Helvetica, so no font files are needed and output is deterministic.

    python tools/lab_samples.py samples/lab_reports     # (re)write the sample set + labels.json
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pymupdf
from PIL import Image

# Each sample: metadata + rows (printed name, value, unit, range, flag) + expected labels.
SAMPLES: dict[str, dict] = {
    "report_text_basic": {
        "layout": "columns",
        "lab": "Sunrise Diagnostics Laboratory",
        "header": [("Patient Name: Asha Verma", "Age/Sex: 46 Y/F"), ("Sample Collected: 12/03/2026", "Ref. By: Self")],
        "rows": [("HbA1c", "6.1", "%", "4.0 - 5.6", "H"),
                 ("Fasting Blood Sugar", "104", "mg/dL", "70 - 100", "H"),
                 ("Total Cholesterol", "212", "mg/dL", "< 200", "H"),
                 ("HDL Cholesterol", "44", "mg/dL", "> 40", ""),
                 ("LDL Cholesterol", "138", "mg/dL", "< 100", "H"),
                 ("Triglycerides", "168", "mg/dL", "< 150", "H")],
    },
    "report_table_lft": {
        "layout": "table",
        "lab": "Riverside Pathology Labs",
        "header": [("Name: Ravi Kumar", "Age: 52 Years"), ("Gender: Male", "Collection Date: 2026-02-28")],
        "rows": [("SGPT (ALT)", "48", "U/L", "7 - 56", ""),
                 ("SGOT (AST)", "39", "U/L", "8 - 48", ""),
                 ("Serum Creatinine", "1.12", "mg/dL", "0.7 - 1.3", ""),
                 ("Haemoglobin", "13.4", "g/dL", "13.0 - 17.0", ""),
                 ("Ferritin", "85", "ng/mL", "30 - 400", "")],
    },
    "report_scanned_vitamins": {
        "layout": "columns", "render": "scanned_pdf",
        "lab": "Lotus Health Diagnostics",
        "header": [("Patient Name: Meera Iyer", "Age/Sex: 38 Y/F"), ("Sample Collected: 05-Jan-2026", "")],
        "rows": [("Vitamin D (25-OH)", "18.5", "ng/mL", "30 - 100", "L"),
                 ("Vitamin B12", "245", "pg/mL", "211 - 911", ""),
                 ("TSH", "3.2", "uIU/mL", "0.4 - 4.0", "")],
    },
    "report_image_png": {
        "layout": "columns", "render": "png",
        "lab": "Greenleaf Diagnostics",
        "header": [("Patient Name: John Mathew", "Age/Sex: 60 Y/M"), ("Collection Date: 20/04/2026", "")],
        "rows": [("Fasting Plasma Glucose", "6.1", "mmol/L", "3.9 - 5.5", "H"),
                 ("Haemoglobin", "142", "g/L", "130 - 170", ""),
                 ("Creatinine", "88", "umol/L", "62 - 115", "")],
    },
    "report_image_jpeg": {
        "layout": "columns", "render": "jpeg",
        "lab": "Hillview Clinical Laboratory",
        "header": [("Patient Name: Sara Thomas", "Age/Sex: 29 Y/F"), ("Sample Collected: 15/05/2026", "")],
        "rows": [("Haemoglobin", "11.8", "g/dL", "12.0 - 15.0", "L"),
                 ("TSH", "2.1", "uIU/mL", "0.4 - 4.0", "")],
    },
    "report_heic_lipids": {
        "layout": "columns", "render": "heic",
        "lab": "Bayside Diagnostics",
        "header": [("Patient Name: Imran Shaikh", "Age/Sex: 44 Y/M"), ("Sample Collected: 21/06/2026", "")],
        "rows": [("Total Cholesterol", "5.2", "mmol/L", "< 5.2", ""),
                 ("Triglycerides", "1.9", "mmol/L", "< 1.7", "H")],
    },
    "report_edge_cases": {
        "layout": "columns",
        "lab": "Northgate Diagnostics",
        "header": [("Patient Name: Test Person", "Age/Sex: 33 Y/M"), ("Reported: 02/02/2026", "")],
        "rows": [("HbA1c", "42", "mmol/mol", "20 - 42", ""),
                 ("Apolipoprotein B", "96", "mg/dL", "", ""),
                 ("Vitamin B12", "<150", "pg/mL", "211 - 911", "L"),
                 ("TSH", "1,85", "uIU/mL", "0.4 - 4.0", ""),
                 ("Glucose", "1,234", "", "", ""),
                 ("HbA1c", "6.9", "%", "4.0 - 5.6", "H")],
    },
}


def _expected(spec: dict) -> dict:
    meta = {}
    for left, right in spec["header"]:
        for cell in (left, right):
            if cell.startswith(("Patient Name:", "Name:")):
                meta["patient_name"] = cell.split(":", 1)[1].strip()
    obs = [{"printed_name": n, "value": v, "unit": u or None, "reference_range": r or None, "flag": f or None}
           for n, v, u, r, f in spec["rows"]]
    return {"metadata": meta, "observations": obs}


def build_pdf(spec: dict) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 60), spec["lab"], fontsize=16, fontname="helv")
    page.insert_text((50, 78), "Department of Laboratory Medicine", fontsize=9, fontname="helv")
    y = 110
    for left, right in spec["header"]:
        page.insert_text((50, y), left, fontsize=10, fontname="helv")
        if right:
            page.insert_text((330, y), right, fontsize=10, fontname="helv")
        y += 18
    y += 14
    cols = (50, 250, 330, 410, 530)
    headings = ("Test Name", "Result", "Unit", "Reference Range", "Flag")
    rows = [headings] + [tuple(r) for r in spec["rows"]]
    top = y - 14
    for row in rows:
        for x, cell in zip(cols, row, strict=False):
            if cell:
                page.insert_text((x, y), cell, fontsize=10, fontname="helv")
        y += 22
    if spec.get("layout") == "table":
        bottom = y - 14
        for i in range(len(rows) + 1):
            yy = top + 22 * i
            page.draw_line((45, yy), (575, yy), width=0.6)
        for x in (45, 245, 325, 405, 525, 575):
            page.draw_line((x, top), (x, bottom), width=0.6)
    page.insert_text((50, y + 20), "*** End of Report ***", fontsize=9, fontname="helv")
    return doc.tobytes()


def _png(pdf: bytes, dpi: int = 200) -> Image.Image:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        pix = doc[0].get_pixmap(dpi=dpi)
        return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")


def render(spec: dict) -> tuple[bytes, str]:
    """Return (file bytes, extension) for a sample spec."""
    pdf = build_pdf(spec)
    mode = spec.get("render", "pdf")
    if mode == "pdf":
        return pdf, ".pdf"
    img = _png(pdf, dpi=200 if mode != "scanned_pdf" else 150)
    buf = io.BytesIO()
    if mode == "scanned_pdf":     # image-only PDF, like a scan (JPEG-compressed page image)
        img.convert("L").save(buf, format="JPEG", quality=80)
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        page.insert_image(page.rect, stream=buf.getvalue())
        return doc.tobytes(), ".pdf"
    if mode == "png":
        img.save(buf, format="PNG")
        return buf.getvalue(), ".png"
    if mode == "jpeg":
        img.save(buf, format="JPEG", quality=92)
        return buf.getvalue(), ".jpg"
    if mode == "heic":
        import pillow_heif
        pillow_heif.register_heif_opener()
        img.save(buf, format="HEIF", quality=90)
        return buf.getvalue(), ".heic"
    raise ValueError(mode)


def sample(name: str) -> tuple[bytes, str]:
    return render(SAMPLES[name])


def write_samples(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    labels = {}
    for name, spec in SAMPLES.items():
        data, ext = render(spec)
        (out_dir / f"{name}{ext}").write_bytes(data)
        labels[f"{name}{ext}"] = _expected(spec)
    (out_dir / "labels.json").write_text(json.dumps({
        "note": "Synthetic, fictional reports for testing only. Not clinical data.",
        "files": labels}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write_samples(Path(sys.argv[1] if len(sys.argv) > 1 else "samples/lab_reports"))
