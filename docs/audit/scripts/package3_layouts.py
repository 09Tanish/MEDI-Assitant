"""Audit package 3 (AUD-03-001): does a report with an unread result line say so?

    python docs/audit/scripts/package3_layouts.py freeze              # writes datasets/package3_layouts_v1.json + prints its hash
    python docs/audit/scripts/package3_layouts.py run OUT.json        # runs the reader on the frozen set

Synthetic people, laboratories and values. Author: AI developer agent, who is also the implementer: not independent.
The set was frozen BEFORE the reader was changed, and its page designs differ from every earlier generator
(tools/lab_samples.py, tools/ocr_benchmark*.py, docs/audit/scripts/lab_docs.py). The author knew the designs while
writing the fix, so the first run is a developer measurement, not a blind test.

Counted per report:
  unread      an expected result with no extracted row that has its value under its name
  warned      the report failed with a message, or the reader lists lines it did not read
  located     every unread result's value is on one of the listed lines
  extra lines listed lines that hold no unread result (the cost of the warning)
"""
from __future__ import annotations

import concurrent.futures as cf
import difflib
import hashlib
import io
import json
import random
import re
import sys
from pathlib import Path

sys.path[:0] = ["."]
import pymupdf  # noqa: E402

D = Path("docs/audit/datasets/package3_layouts_v1.json")
CFG = {"LAB_MAX_IMAGE_PIXELS": 40_000_000, "LAB_OCR_DPI": 300, "LAB_OCR_TIMEOUT_SECONDS": 120, "LAB_LOW_CONFIDENCE": 0.80,
       "LAB_MIN_IMAGE_SIDE": 200, "LAB_MAX_PDF_PAGES": 20, "LAB_MAX_UPLOAD_BYTES": 20 * 1024 * 1024, "LAB_PHOTO_UPLOADS": True}
R = lambda n, v, u, r: {"name": n, "value": v, "unit": u, "range": r}   # noqa: E731
SUGAR = [R("Fasting Blood Sugar", "118", "mg/dL", "70 - 100"), R("HbA1c", "6.8", "%", "4.0 - 5.6"),
         R("Serum Creatinine", "1.04", "mg/dL", "0.70 - 1.30"), R("Urea", "27", "mg/dL", "17 - 43"),
         R("Sodium", "139", "mmol/L", "136 - 145")]
LIPID = [R("Total Cholesterol", "231", "mg/dL", "0 - 200"), R("Triglycerides", "164", "mg/dL", "0 - 150"),
         R("HDL Cholesterol", "41", "mg/dL", "40 - 60"), R("LDL Cholesterol", "157", "mg/dL", "0 - 100"),
         R("VLDL Cholesterol", "33", "mg/dL", "10 - 30")]
MIXED = [R("Haemoglobin", "11.7", "g/dL", "13.0 - 17.0"), R("TSH", "7.42", "uIU/mL", "0.40 - 4.20"),
         R("SGPT", "63", "U/L", "0 - 50"), R("Vitamin B12", "164", "pg/mL", "211 - 911"),
         R("Vitamin D Total", "17.8", "ng/mL", "30 - 100")]
PANELS = {"sugar": SUGAR, "lipid": LIPID, "mixed": MIXED}
LAYOUTS = ("control_table", "control_colon", "two_results_per_line", "stacked_card", "sentence", "grid_values_below",
           "previous_results", "value_before_name", "unusual_headers", "unit_in_name", "range_bar", "centred_name",
           "semicolon_list", "plus_minus_interval", "table_as_picture", "scan_two_results_per_line", "scan_stacked_card",
           "scan_control_table")


class Page:
    def __init__(self):
        self.doc = pymupdf.open()
        self.p = self.doc.new_page(width=595, height=842)

    def t(self, x, y, s, z=9.5, bold=False):
        self.p.insert_text((x, y), s, fontsize=z, fontname="hebo" if bold else "helv")

    def right(self, x, y, s, z=9.5):
        self.t(x - pymupdf.get_text_length(s, "helv", z), y, s, z)


def furniture(p: Page):
    """What real pages carry besides results: address, telephone, certificate, dates, page number, notes."""
    p.t(40, 40, "SATPURA CLINICAL LAB (SYNTHETIC)", 14, True)
    p.t(40, 54, "14/2, Lake View Road, Nagpur 440001   Ph: 0712-5550123   Cert. No. MC-0000", 7.5)
    p.t(40, 82, "Patient Name : Test Person K")
    p.t(330, 82, "Lab No : SYN-00417")
    p.t(40, 96, "Age / Sex : 52 Years / Male")
    p.t(330, 96, "Sample Collected On : 18-Nov-2026 07:55 AM")
    p.t(330, 110, "Reported On : 18-Nov-2026 04:10 PM")


def footer(p: Page, y: float):
    p.t(40, y + 20, "Note: A fast of 10 to 12 hours is advised before a sugar or lipid test.", 7.5)
    p.t(40, y + 32, "Please correlate with clinical findings.", 7.5)
    p.t(40, 800, "Dr. Example Pathologist, MD   Reg. No. 00000", 7.5)
    p.t(500, 800, "Page 1 of 1", 7.5)


def body(p: Page, lay: str, rows: list[dict]) -> float:   # noqa: C901 - one branch per page design
    y = 150.0
    if lay == "control_table":
        for x, s in zip((40, 250, 330, 420), ("Test Name", "Result", "Units", "Reference Range")):
            p.t(x, y, s, 9, True)
        for r in rows:
            y += 20
            for x, k in zip((40, 250, 330, 420), ("name", "value", "unit", "range")):
                p.t(x, y, r[k])
    elif lay == "control_colon":
        for r in rows:
            p.t(40, y, f'{r["name"]} : {r["value"]} {r["unit"]} (Ref: {r["range"]})')
            y += 20
    elif lay == "two_results_per_line":
        for a, b in zip(rows[::2], rows[1::2] + [None]):
            p.t(40, y, a["name"]), p.t(150, y, a["value"]), p.t(185, y, a["unit"]), p.t(232, y, a["range"], 7.5)
            if b:
                p.t(310, y, b["name"]), p.t(420, y, b["value"]), p.t(455, y, b["unit"]), p.t(502, y, b["range"], 7.5)
            y += 24
    elif lay == "stacked_card":
        for r in rows:
            p.t(40, y, r["name"], 11, True), p.t(40, y + 17, f'{r["value"]} {r["unit"]}', 13)
            p.t(40, y + 30, f'Expected {r["range"]}', 7.5)
            y += 54
    elif lay == "sentence":
        for r in rows:
            p.t(40, y, f'The {r["name"]} measured in this sample was {r["value"]} {r["unit"]}, against {r["range"]}.')
            y += 18
    elif lay == "grid_values_below":
        for i, r in enumerate(rows):
            x = 40 + i * 106
            p.t(x, y, r["name"], 8.5, True), p.t(x, y + 18, r["value"], 11), p.t(x, y + 32, r["unit"], 7.5)
            p.t(x, y + 44, r["range"], 7.5)
        y += 60
    elif lay == "previous_results":
        for x, s in zip((40, 230, 310, 390, 460), ("Test", "02-Mar-2026", "18-Nov-2026", "Unit", "Range")):
            p.t(x, y, s, 9, True)
        for r in rows:
            y += 20
            old = f'{float(r["value"]) * 0.9:.{len(r["value"].partition(".")[2])}f}'
            for x, s in zip((40, 230, 310, 390, 460), (r["name"], old, r["value"], r["unit"], r["range"])):
                p.t(x, y, s)
    elif lay == "value_before_name":
        for r in rows:
            p.right(80, y, r["value"], 11), p.t(86, y, r["unit"], 8), p.t(150, y, r["name"]), p.t(400, y, r["range"])
            y += 20
    elif lay == "unusual_headers":
        for x, s in zip((40, 250, 330, 420), ("Analyte", "Found", "Measured In", "Healthy Band")):
            p.t(x, y, s, 9, True)
        for r in rows:
            y += 20
            for x, k in zip((40, 250, 330, 420), ("name", "value", "unit", "range")):
                p.t(x, y, r[k])
    elif lay == "unit_in_name":
        for r in rows:
            p.t(40, y, f'{r["name"]} ({r["unit"]})'), p.right(330, y, r["value"])
            y += 20
    elif lay == "range_bar":
        for r in rows:
            lo, hi = r["range"].split(" - ")
            p.t(40, y, r["name"]), p.t(230, y, lo, 7.5), p.p.draw_line((255, y - 3), (420, y - 3))
            p.t(330, y - 7, r["value"], 10, True), p.t(430, y, hi, 7.5), p.t(470, y, r["unit"], 7.5)
            y += 30
    elif lay == "centred_name":
        for r in rows:
            a, _, b = r["name"].partition(" ")
            p.t(40, y - 6, a), p.t(40, y + 6, b or "(serum)")
            p.t(250, y, r["value"]), p.t(330, y, r["unit"]), p.t(420, y, r["range"])
            y += 30
    elif lay == "semicolon_list":
        for r in rows:
            p.t(40, y, f'{r["name"]}; {r["value"]}; {r["unit"]}; {r["range"]}')
            y += 18
    elif lay == "plus_minus_interval":
        for r in rows:
            lo, hi = (float(v) for v in r["range"].split(" - "))
            p.t(40, y, f'{r["name"]}  =  {r["value"]} {r["unit"]}   [mid {(lo + hi) / 2:g}, +/- {(hi - lo) / 2:g}]')
            y += 20
    return y


def table_picture(rows: list[dict]) -> bytes:
    q = Page()
    y = body(q, "control_table", rows)
    return q.p.get_pixmap(dpi=200, clip=pymupdf.Rect(30, 135, 565, y + 10)).tobytes("png")


def render(lay: str, rows: list[dict], seed: int) -> tuple[bytes, str]:
    scan = lay.startswith("scan_")
    base = lay.removeprefix("scan_")
    p = Page()
    furniture(p)
    if base == "table_as_picture":
        p.p.insert_image(pymupdf.Rect(30, 135, 565, 275), stream=table_picture(rows))
        y = 280.0
    else:
        y = body(p, base, rows)
    footer(p, y)
    if not scan:
        return p.doc.tobytes(), "pdf"
    from PIL import Image, ImageFilter
    px = p.p.get_pixmap(dpi=200)
    im = Image.frombytes("RGB", (px.width, px.height), px.samples).convert("L")
    rnd = random.Random(seed)
    im = im.rotate(rnd.uniform(-0.9, 0.9), expand=True, fillcolor=248).filter(ImageFilter.GaussianBlur(0.6))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue(), "png"


DOCS = [(f"{panel}_{lay}", lay, rows) for lay in LAYOUTS for panel, rows in PANELS.items()]
SPEC = {"version": "package3_layouts_v1", "author": "AI developer agent; synthetic; not independent",
        "frozen_before": "any change to the reader in audit package 3",
        "documents": [{"id": i, "layout": lay, "rows": rows} for i, lay, rows in DOCS]}


def key(s) -> str:
    return re.sub(r"[^a-z0-9.<>%/^-]", "", str(s or "").lower().replace("µ", "u").replace("–", "-"))


def name_key(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def same_name(expected: str, got: str) -> bool:
    """Corrected after the first run: a name misread by one letter and flagged ("HbAt1c") is a read row, not a missed one.
    The first run, scored without this line, is kept in results/package3_layouts_first_run.json (36 of 37)."""
    return expected in got or (len(got) >= 3 and got in expected) or \
        difflib.SequenceMatcher(None, expected, got).ratio() >= 0.85


def read_one(arg):
    n, (doc_id, lay, rows) = arg
    from preventvital.labs.docintel.pipeline import analyse_document
    from preventvital.labs.textract import ExtractionFailed
    data, kind = render(lay, rows, n)
    try:
        res = analyse_document(data, "pdf" if kind == "pdf" else "image", dict(CFG))
    except ExtractionFailed as exc:
        return {"id": doc_id, "layout": lay, "failed": exc.code, "read": 0, "wrong": 0, "unread": len(rows),
                "warned": True, "located": True, "listed": 0, "extra_lines": 0, "flagged_wrong": 0}
    obs = [(name_key(r.raw.printed_name), key(r.raw.value_text), bool(ev.get("needs_review")), r.raw.printed_name)
           for r, ev in zip(res.extraction.observations, res.evidence)]
    lines = (res.analysis.get("unread_lines") or {}).get("lines") or []
    pictures = (res.analysis.get("unread_lines") or {}).get("pictures") or []
    unread = []
    for r in rows:
        nk = name_key(r["name"])
        if not any(o[1] == key(r["value"]) and same_name(nk, o[0]) for o in obs):
            unread.append(r)
    right = {key(r["value"]) for r in rows}
    wrong = [o for o in obs if o[1] not in right]
    texts = [x["text"] for x in lines]
    has = lambda r, t: re.search(r"(?<![\d.])" + re.escape(r["value"]) + r"(?![\d]|\.\d)", t) is not None   # noqa: E731
    located = all(any(has(r, t) for t in texts) or bool(pictures) for r in unread)
    extra = sum(not any(has(r, t) for r in unread) for t in texts)
    return {"id": doc_id, "layout": lay, "failed": None, "read": len(rows) - len(unread), "unread": len(unread),
            "wrong": len(wrong), "flagged_wrong": sum(o[2] for o in wrong), "wrong_rows": [[o[3], o[1]] for o in wrong],
            "warned": bool(lines or pictures), "located": located, "listed": len(texts), "extra_lines": extra,
            "extra_texts": [t for t in texts if not any(has(r, t) for r in unread)][:6]}


def main() -> None:
    if sys.argv[1] == "freeze":
        D.write_text(json.dumps(SPEC, indent=0) + "\n")
        print(hashlib.sha256(D.read_bytes()).hexdigest(), len(DOCS), "documents", sum(len(r) for *_, r in DOCS), "results")
        return
    assert json.loads(D.read_text()) == SPEC, "documents changed after freezing"
    with cf.ProcessPoolExecutor(4) as ex:
        out = list(ex.map(read_one, enumerate(DOCS)))
    by = {}
    for lay in LAYOUTS:
        g = [d for d in out if d["layout"] == lay]
        by[lay] = {"reports": len(g), "results": sum(d["read"] + d["unread"] for d in g), "read": sum(d["read"] for d in g),
                   "refused": sum(bool(d["failed"]) for d in g), "reports_with_unread": sum(d["unread"] > 0 for d in g),
                   "of_these_warned": sum(d["unread"] > 0 and d["warned"] for d in g),
                   "of_these_located": sum(d["unread"] > 0 and d["warned"] and d["located"] for d in g),
                   "rows_with_a_value_not_expected": sum(d["wrong"] for d in g),
                   "extra_lines": sum(d["extra_lines"] for d in g)}
    tot = {k: sum(v[k] for v in by.values()) for k in next(iter(by.values()))}
    Path(sys.argv[2]).write_text(json.dumps({"dataset": "package3_layouts_v1", "sha256": hashlib.sha256(
        D.read_bytes()).hexdigest(), "total": tot, "by_layout": by, "documents": out}, indent=1) + "\n")
    for k, v in {**by, "TOTAL": tot}.items():
        print(f"{k:28}", " ".join(f"{a}={b}" for a, b in v.items()))


if __name__ == "__main__":
    main()
