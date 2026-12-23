"""Audit package 3 (AUD-03-001): nothing that could be a result disappears from a report without a sign."""
from __future__ import annotations

import json

import pymupdf
import pytest
from sqlalchemy import select, text

from preventvital.labs.catalogue import get_catalogue
from preventvital.labs.docintel import unread
from preventvital.labs.docintel.engines import Word
from preventvital.labs.docintel.pipeline import analyse_document
from preventvital.labs.models import LabReport, LabRevision

from .conftest import consented, upload

BASE = "/api/v1/labs"
CFG = {"LAB_MAX_IMAGE_PIXELS": 40_000_000, "LAB_OCR_DPI": 300, "LAB_OCR_TIMEOUT_SECONDS": 60, "LAB_LOW_CONFIDENCE": 0.8}
HEAD = ["ARAVALI TEST LAB (SYNTHETIC)", "9, Hill Road, Jaipur 302001   Ph: 0141-5550100   Cert. No. MC-0000",
        "Patient Name : Test Person Z     Lab No : SYN-77", "Age / Sex : 44 Years / Female",
        "Sample Collected On : 02-Dec-2026 08:10 AM"]
FOOT = ["Note: A fast of 10 to 12 hours is advised before a lipid test.", "Desirable: < 200; Borderline: 200 - 239",
        "Dr. Example, MD   Reg. No. 00000      Page 1 of 1"]


def pdf(rows, *, picture: bool = False) -> bytes:
    d = pymupdf.open()
    p = d.new_page(width=595, height=842)
    y = 40
    for line in [*HEAD, *rows, *FOOT]:
        for x, s in ([(40, line)] if isinstance(line, str) else line):
            p.insert_text((x, y), s, fontsize=9.5)
        y += 20
    if picture:
        pix = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.IRect(0, 0, 300, 120), False)
        pix.clear_with(200)
        p.insert_image(pymupdf.Rect(40, 600, 480, 740), stream=pix.tobytes("png"))
    return d.tobytes()


def read(rows, **kw):
    r = analyse_document(pdf(rows, **kw), "pdf", CFG)
    return r, [(o.raw.printed_name, o.raw.value_text) for o in r.extraction.observations], \
        [ln["text"] for ln in r.analysis["unread_lines"]["lines"]]


GOOD = "Haemoglobin : 13.1 g/dL (Ref: 12.0 - 15.0)"


# ------------------------------------------------------------------ the reader
def test_dotted_lines_are_read():
    _, rows, missed = read(["Blood Glucose Fasting ................. 104 mg/dL (Normal: 70-100)",
                            [(40, "Serum Creatinine ............................"), (330, "0.88 mg/dL"),
                             (440, "(Normal: 0.6-1.2)")],
                            "Calcium..................9.4 mg/dL (Normal: 8.6-10.2)"])
    assert rows == [("Blood Glucose Fasting", "104"), ("Serum Creatinine", "0.88"), ("Calcium", "9.4")] and not missed


@pytest.mark.parametrize("line", [
    "Total Leucocyte Count 7400", "ESR 27", "1 Sodium 139 mmol/L 136-145", "Pus Cells 2-4 /hpf 0-5", "Urine Sugar Nil",
    "HBsAg Non Reactive", "139 mmol/L Sodium", "HbA1c; 6.8; %", "Platelets 261000", "118 Fasting Blood Sugar", "24 Urea", "7.3 %"])
def test_every_unread_result_line_is_listed(line):
    r, rows, missed = read([GOOD, line])
    assert len(rows) == 1 and missed == [line], (rows, missed)
    assert "unread_lines" in r.extraction.report_warnings and r.extraction.stats["unread_lines"] == 1
    entry = r.analysis["unread_lines"]["lines"][0]
    assert entry["page"] == 1 and len(entry["bbox"]) == 4 and entry["reason"] in ("not_read", "text_result")


def test_a_complete_report_lists_nothing():
    """Addresses, telephone and certificate numbers, dates, ages, page numbers, notes and printed limits are not results."""
    r, rows, missed = read([GOOD, "Method : Photometry", "Prediabetes 5.7 - 6.4 %", "Deficiency < 20 ng/mL"])
    assert rows == [("Haemoglobin", "13.1")] and missed == [] and "unread_lines" not in r.extraction.report_warnings


def test_a_second_number_on_a_read_line_is_listed():
    """An earlier result in its own column was read as the current one; the row was flagged, but not the reason."""
    _, rows, missed = read(["Serum Creatinine 0.94 1.04 mg/dL 0.70 - 1.30",
                            "HDL Cholesterol 41 mg/dL 40 - 60   Urea 27 mg/dL 17 - 43"])
    assert len(rows) == 2 and len(missed) == 2


def test_a_value_in_the_wrong_column_is_listed():
    table = [[(40, "Test"), (200, "Result"), (260, "Unit"), (330, "Reference Range")],
             [(40, "Urea"), (200, "24"), (260, "mg/dL"), (330, "17-43")],
             [(40, "Potassium"), (262, "4.4 mmol/L"), (330, "3.5-5.1")]]
    _, _, missed = read(table)
    assert missed == ["Potassium  4.4 mmol/L  3.5-5.1"]


def test_picture_on_a_text_page_is_reported():
    r, _, _ = read([GOOD], picture=True)
    assert "picture_not_read" in r.extraction.report_warnings and r.analysis["unread_lines"]["pictures"][0]["page"] == 1


def test_leaders_never_touch_a_decimal_point():
    w = [Word("Urea......13.1", 0, 0, 140, 10, 1.0), Word("0.88", 200, 0, 230, 10, 1.0)]
    out = unread.split_leaders(w)
    assert [x.text for x in out] == ["Urea", "13.1", "0.88"] and out[0].x1 <= out[1].x0


def test_why_unread_keeps_ordinary_text_out():
    cat = get_catalogue()
    for t in ("Vitamin B12", "BIOCHEMISTRY", "Reported On : 18-Nov-2026 04:10 PM", "Page 2 of 3", "www.example.org",
              "Helpline 1800 000 0000", "12, MG Road, Sector 14, Gurugram 122001", "Expected 13.0 - 17.0 g/dL", "Age / Sex : 44 Years / Female"):
        assert unread.why_unread(t, cat) is None, t
    # a time span in a note, and a line with only the usual limits; a time that IS the result is still listed
    for t in ("Repeat after 3 months if advised by your doctor.", "Avoid food for 12 hours before the test", "Usual: 3.5 to 7.2"):
        assert unread.why_unread(t, cat) is None, t
    for t in ("Bleeding time 3 min", "Clotting time 5 minutes 30 seconds", "Stone free for 3 months, uric acid 7.9 mg/dL"):
        assert unread.why_unread(t, cat), t


# -------------------------------------------------------------- service and API
@pytest.fixture()
def missed_report(lab_api):
    resp = upload(lab_api, pdf([GOOD, "ESR 27", "Total Leucocyte Count 7400"]))
    assert resp.status_code == 201
    return lab_api, resp.get_json()["report"]


def test_confirmation_waits_for_every_line(missed_report):
    api, report = missed_report
    rid = report["id"]
    assert "unread_lines" in report["blocking_warnings"] and report["unread_lines"]["open"] == 2
    resp = api.post(f"{BASE}/reports/{rid}/confirm", {})
    assert resp.status_code == 409 and resp.get_json()["report"] == ["unread_lines"]
    first, second = report["unread_lines"]["lines"]
    added = api.post(f"{BASE}/reports/{rid}/observations",
                     {"line_id": first["id"], "printed_name": "ESR", "value": "27", "unit": "mm/hr"})
    assert added.status_code == 201, added.get_json()
    obs = added.get_json()["observation"]
    assert obs["raw"]["source"] == "user_entered" and obs["raw"]["value_text"] == "27" and obs["raw"]["source_text"] == "ESR 27"
    assert obs["provenance"]["page"] == 1 and obs["confirmed"] is None
    assert added.get_json()["report"]["unread_lines"]["open"] == 1
    assert api.post(f"{BASE}/reports/{rid}/confirm", {}).status_code == 409
    done = api.post(f"{BASE}/reports/{rid}/unread-lines", {"line_ids": [second["id"]]}).get_json()["report"]
    assert done["unread_lines"]["open"] == 0 and "unread_lines" not in [w["code"] for w in done["warnings"]]
    assert [ln["decision"] for ln in done["unread_lines"]["lines"]] == ["added", "not_a_result"]
    for o in api.get(f"{BASE}/reports/{rid}/observations").get_json()["observations"]:   # the reader's own row check
        fields = o["provenance"]["open_required_fields"]
        if fields:
            assert o["raw"]["source"] != "user_entered"
            assert api.patch(f"{BASE}/reports/{rid}/observations/{o['id']}", {"verified_fields": fields}).status_code == 200
    ok = api.post(f"{BASE}/reports/{rid}/confirm", {})
    assert ok.status_code == 200, ok.get_json()
    rows = {o["test_name"]: o for o in api.get(BASE + "/observations").get_json()["observations"]}
    assert rows["ESR"]["typed_by_user"] is True and rows["Haemoglobin"]["typed_by_user"] is False
    history = api.get(f"{BASE}/reports/{rid}/revisions").get_json()["revisions"]
    assert history[0]["changes"]["added"]["to"]["value"] == "27" and history[1]["changes"]["unread_lines"]["to"]
    # locked once confirmed
    assert api.post(f"{BASE}/reports/{rid}/observations", {"printed_name": "Urea", "value": "20"}).status_code == 409
    assert api.post(f"{BASE}/reports/{rid}/unread-lines", {"all": True}).status_code == 409


def test_typed_results_pass_the_same_checks(missed_report):
    api, report = missed_report
    url = f"{BASE}/reports/{report['id']}/observations"
    bad = api.post(url, {"printed_name": "TSH", "value": "two point one", "unit": "uIU/mL"}).get_json()["observation"]
    assert "invalid_number" in bad["blocking_warnings"]
    dup = api.post(url, {"printed_name": "Hemoglobin", "value": "9.9", "unit": "g/dL"}).get_json()["observation"]
    assert "conflicting_values" in [w["code"] for w in dup["warnings"]]
    for body, code in (({"printed_name": "TSH"}, 400), ({"printed_name": "TSH", "value": " "}, 400),
                       ({"printed_name": "TSH", "value": "1", "line_id": "u99"}, 400),
                       ({"printed_name": "TSH", "value": "1", "page": 7}, 400),
                       ({"printed_name": "TSH", "value": "1", "test_id": "tsh"}, 400)):
        assert api.post(url, body).status_code == code, body
    assert api.post(f"{BASE}/reports/{report['id']}/unread-lines", {"line_ids": ["u99"]}).status_code == 400
    assert api.post(f"{BASE}/reports/{report['id']}/unread-lines", {}).status_code == 400


def test_other_people_cannot_see_or_change_lines(missed_report, new_api):
    _, report = missed_report
    other = new_api()
    consented(other, "other-lines@example.com")
    assert other.post(f"{BASE}/reports/{report['id']}/unread-lines", {"all": True}).status_code == 404
    assert other.post(f"{BASE}/reports/{report['id']}/observations",
                      {"printed_name": "TSH", "value": "1"}).status_code == 404


def test_line_text_is_encrypted_and_never_in_counts_or_audit(missed_report, app):
    _, report = missed_report
    with app.extensions["preventvital"].db.session_factory() as s:
        row = s.execute(text("select analysis, stats, warnings from lab_reports")).one()
        assert "Leucocyte" not in json.dumps([str(c) for c in row])
        assert "Leucocyte" in json.dumps(s.scalar(select(LabReport)).analysis)
        assert "Leucocyte" not in str(s.execute(text("select details from audit_events")).all())
        assert s.scalar(select(LabRevision)) is None


def test_report_read_before_the_check_says_so(missed_report, app):
    api, report = missed_report
    with app.extensions["preventvital"].db.session_factory() as s:
        r = s.get(LabReport, report["id"])
        r.analysis = {k: v for k, v in r.analysis.items() if k != "unread_lines"}
        s.commit()
    got = api.get(f"{BASE}/reports/{report['id']}").get_json()["report"]
    assert got["unread_lines"]["checked"] is False
    after = api.patch(f"{BASE}/reports/{report['id']}/metadata", {"lab_name": "Aravali"}).get_json()["report"]
    codes = [w["code"] for w in after["warnings"]]
    assert "unread_lines_not_checked" in codes and "unread_lines_not_checked" not in after["blocking_warnings"]
