"""Audit package 3 (AUD-03-001): the second fresh set. Same question and scoring as package3_layouts.py, other pages.

    python docs/audit/scripts/package3_layouts_v2.py freeze
    PYTHONPATH=<code tree> python docs/audit/scripts/package3_layouts_v2.py run OUT.json

The rules of the missed-line check were corrected after the first set was read, so that set no longer measures them
independently. These ten page designs, three panels and all values were written after the last change to the rules,
frozen before any reader saw them, and are read once. Pictures are read with the application's own settings.
Synthetic people, laboratories and values. Author: AI developer agent, who is also the implementer: not independent.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = [".", "docs/audit/scripts"]
import package3_layouts as V1  # noqa: E402
from package3_layouts import Page, R  # noqa: E402

D = Path("docs/audit/datasets/package3_layouts_v2.json")
KIDNEY = [R("Creatinine", "1.62", "mg/dL", "0.70 - 1.30"), R("Blood Urea", "58", "mg/dL", "15 - 40"),
          R("Uric Acid", "7.9", "mg/dL", "3.5 - 7.2"), R("Potassium", "5.3", "mmol/L", "3.5 - 5.1"),
          R("Calcium", "9.1", "mg/dL", "8.6 - 10.2")]
HEART = [R("Cholesterol", "243", "mg/dL", "125 - 200"), R("Triglyceride", "212", "mg/dL", "40 - 150"),
         R("HDL", "36", "mg/dL", "40 - 60"), R("LDL", "164.6", "mg/dL", "50 - 130"), R("HbA1c", "7.7", "%", "4.0 - 5.6")]
BLOOD = [R("Haemoglobin", "9.8", "g/dL", "12.0 - 15.0"), R("WBC Count", "11.4", "10^3/uL", "4.0 - 10.0"),
         R("Platelets", "148", "10^3/uL", "150 - 410"), R("Ferritin", "8.7", "ng/mL", "13 - 150"),
         R("TSH", "0.21", "uIU/mL", "0.40 - 4.20")]
PANELS = {"kidney": KIDNEY, "heart": HEART, "blood": BLOOD}
LAYOUTS = ("side_labels", "three_visits", "unit_range_first", "word_with_value", "result_on_next_line", "value_slash_range",
           "running_text", "risk_bands_below", "two_tables", "boxes_in_two_columns", "scan_result_on_next_line",
           "scan_word_with_value", "scan_two_tables", "scan_risk_bands_below")


def furniture(p: Page) -> None:
    p.right(555, 38, "VINDHYA PATH LABS (SYNTHETIC)", 13)
    p.right(555, 52, "Plot 7, Sector 11, Bhopal 462001 | Tel 0755-5550199 | Accreditation: none (test page)", 7)
    p.t(40, 76, "Test Person M"), p.t(40, 89, "Female, 38 yrs"), p.t(40, 102, "UID SYN/26/00981")
    p.t(360, 76, "Received: 02 Dec 2026, 09:20"), p.t(360, 89, "Released: 02 Dec 2026, 17:45"), p.t(360, 102, "Page 1/1")


def footer(p: Page, y: float) -> None:
    p.t(40, y + 26, "Results relate to the sample received. Repeat after 3 months if advised by your doctor.", 7.5)
    p.t(40, 806, "Verified by: Dr. Example (Reg. 11111)", 7.5)


def body(p: Page, lay: str, rows: list[dict]) -> float:   # noqa: C901 - one branch per page design
    y = 140.0
    if lay == "side_labels":                       # the table lies on its side: one column per test
        for x, s in zip((40, 40, 40, 40), ("Test", "Your result", "Unit", "Expected")):
            p.t(x, y, s, 8.5, True)
            y += 20
        for i, r in enumerate(rows):
            for j, k in enumerate(("name", "value", "unit", "range")):
                p.t(120 + i * 90, 140 + j * 20, r[k], 8.5)
        return y
    if lay == "three_visits":                      # newest visit first, no unit column
        for x, s in zip((40, 230, 310, 390, 470), ("Parameter", "Dec 2026", "Jun 2026", "Dec 2025", "Normal")):
            p.t(x, y, s, 9, True)
        for r in rows:
            y += 19
            v, dec = float(r["value"]), len(r["value"].partition(".")[2])
            for x, s in zip((40, 230, 310, 390, 470), (f'{r["name"]}, {r["unit"]}', r["value"], f"{v * 0.93:.{dec}f}",
                                                      f"{v * 1.08:.{dec}f}", r["range"])):
                p.t(x, y, s)
        return y
    if lay == "unit_range_first":
        for x, s in zip((40, 130, 250, 400), ("Unit", "Limits", "Value", "Investigation")):
            p.t(x, y, s, 9, True)
        for r in rows:
            y += 20
            for x, k in zip((40, 130, 250, 400), ("unit", "range", "value", "name")):
                p.t(x, y, r[k])
        return y
    if lay == "word_with_value":                   # the finding is written in the result cell
        for x, s in zip((40, 230, 420), ("TEST", "OBSERVATION", "USUAL RANGE")):
            p.t(x, y, s, 9, True)
        for r in rows:
            y += 20
            lo, hi = (float(v) for v in r["range"].split(" - "))
            word = "above range" if float(r["value"]) > hi else "below range" if float(r["value"]) < lo else "in range"
            p.t(40, y, r["name"]), p.t(230, y, f'{r["value"]} {r["unit"]} - {word}'), p.t(420, y, r["range"])
        return y
    if lay == "result_on_next_line":
        for r in rows:
            p.t(40, y, r["name"], 10, True), p.t(60, y + 14, f'Result {r["value"]} {r["unit"]}     Limits {r["range"]}')
            y += 36
        return y
    if lay == "value_slash_range":
        for r in rows:
            p.t(40, y, r["name"]), p.t(260, y, f'{r["value"]} / {r["range"].replace(" ", "")} {r["unit"]}')
            y += 19
        return y
    if lay == "running_text":                      # several results on one line, lines break anywhere
        text = "Findings: " + ", ".join(f'{r["name"]} {r["value"]} {r["unit"]} ({r["range"]})' for r in rows) + "."
        line = ""
        for word in text.split():
            if len(line) + len(word) > 88:
                p.t(40, y, line)
                y, line = y + 15, ""
            line += word + " "
        p.t(40, y, line)
        return y
    if lay == "risk_bands_below":                  # each result is followed by lines of limits
        for r in rows:
            lo, hi = r["range"].split(" - ")
            p.t(40, y, r["name"]), p.t(250, y, r["value"], 10, True), p.t(310, y, r["unit"])
            for k, s in enumerate((f"Low: less than {lo}", f"Usual: {lo} to {hi}", f"High: more than {hi}")):
                p.t(420, y + 10 * k, s, 7)
            y += 42
        return y
    if lay == "two_tables":                        # two tables side by side, each with its own heading
        for part, x in ((rows[:3], 40), (rows[3:], 310)):
            p.t(x, y, "Test", 9, True), p.t(x + 95, y, "Result", 9, True), p.t(x + 175, y, "Range", 9, True)
            for i, r in enumerate(part):
                p.t(x, y + 20 * (i + 1), r["name"], 8.5), p.t(x + 95, y + 20 * (i + 1), f'{r["value"]} {r["unit"]}', 8.5)
                p.t(x + 175, y + 20 * (i + 1), r["range"], 8.5)
        return y + 70
    for i, r in enumerate(rows):                   # boxes_in_two_columns
        x, yy = 40 + (i % 2) * 265, y + (i // 2) * 74
        p.p.draw_rect((x, yy - 14, x + 250, yy + 48))
        p.t(x + 8, yy, r["name"], 9.5, True), p.t(x + 8, yy + 22, r["value"], 16, True), p.t(x + 80, yy + 22, r["unit"], 9)
        p.t(x + 8, yy + 38, f'Range {r["range"]}', 8)
    return y + 3 * 74


V1.furniture, V1.footer, V1.body, V1.LAYOUTS = furniture, footer, body, LAYOUTS     # reuse render(), read_one()
DOCS = [(f"{panel}_{lay}", lay, rows) for lay in LAYOUTS for panel, rows in PANELS.items()]
SPEC = {"version": "package3_layouts_v2", "author": "AI developer agent; synthetic; not independent",
        "documents": [{"id": i, "layout": lay, "rows": rows} for i, lay, rows in DOCS]}


def main() -> None:
    script = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if sys.argv[1] == "freeze":
        D.write_text(json.dumps({**SPEC, "script_sha256": script}, indent=0) + "\n")
        print(hashlib.sha256(D.read_bytes()).hexdigest(), len(DOCS), "documents", sum(len(r) for *_, r in DOCS), "results")
        return
    assert json.loads(D.read_text()) == {**SPEC, "script_sha256": script}, "set changed after freezing"
    from preventvital.config import BaseConfig
    V1.CFG.update({k: getattr(BaseConfig, k) for k in ("LAB_OCR_ENGINE", "LAB_PREPROCESS_SCAN", "LAB_PREPROCESS_PHOTO")})
    with cf.ProcessPoolExecutor(4) as ex:
        out = list(ex.map(V1.read_one, enumerate(DOCS)))
    by = {}
    for lay in LAYOUTS:
        g = [d for d in out if d["layout"] == lay]
        by[lay] = {"reports": len(g), "results": sum(d["read"] + d["unread"] for d in g), "read": sum(d["read"] for d in g),
                   "refused": sum(bool(d["failed"]) for d in g), "reports_with_unread": sum(d["unread"] > 0 for d in g),
                   "of_these_warned": sum(d["unread"] > 0 and d["warned"] for d in g),
                   "of_these_located": sum(d["unread"] > 0 and d["warned"] and d["located"] for d in g),
                   "rows_with_a_value_not_expected": sum(d["wrong"] for d in g),
                   "of_these_flagged": sum(d["flagged_wrong"] for d in g), "extra_lines": sum(d["extra_lines"] for d in g)}
    tot = {k: sum(v[k] for v in by.values()) for k in next(iter(by.values()))}
    Path(sys.argv[2]).write_text(json.dumps({"dataset": "package3_layouts_v2", "sha256": hashlib.sha256(
        D.read_bytes()).hexdigest(), "total": tot, "by_layout": by, "documents": out}, indent=1) + "\n")
    for k, v in {**by, "TOTAL": tot}.items():
        print(f"{k:28}", " ".join(f"{a}={b}" for a, b in v.items()))


if __name__ == "__main__":
    main()
