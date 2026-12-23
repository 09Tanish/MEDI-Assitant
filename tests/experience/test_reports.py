"""UX-03, UX-05, UX-16: comparison and PDF export reuse the confirmed summary and add no judgement."""
import re

import pymupdf as fitz
import pytest

from preventvital.experience.compare import percent_change
from preventvital.experience.export import html, pdf

from .conftest import E, confirm_report


@pytest.mark.parametrize("prev,cur,unit,value,reason", [
    ("100", "110", "mg/dL", "10.0", None), ("110", "100", "mg/dL", "-9.1", None),
    ("6.0", "6.6", "%", None, "unit_is_percent"), ("0", "5", "mg/dL", None, "no_meaningful_base")])
def test_percent_change(prev, cur, unit, value, reason):
    assert percent_change(prev, cur, unit) == {"value": value, "reason": reason}


@pytest.fixture()
def two(patient, monkeypatch):
    """The same synthetic laboratory a year apart, with one changed value and one test missing."""
    import copy

    from tests.interpretation import conftest as ic
    from tools import lab_samples
    a, _ = confirm_report(patient, sample_date="2025-03-12")
    spec = copy.deepcopy(lab_samples.SAMPLES["report_text_basic"])
    n, v, *rest = spec["rows"][0]
    spec["rows"][0] = (n, str(float(v) + 1), *rest)
    spec["rows"].pop()
    monkeypatch.setattr(ic, "sample", lambda _name: lab_samples.render(spec))
    b, _ = confirm_report(patient, sample_date="2026-03-12")
    return patient, a, b


def test_compare_orders_by_date_and_never_judges(two):
    c, a, b = two
    r = c.get(f"{E}/reports/compare?first={b}&second={a}")
    assert r.status_code == 200, r.get_json()
    d = r.get_json()
    assert (d["first"]["id"], d["second"]["id"]) == (a, b)
    assert d["rows"] and d["total"] == len(d["rows"])
    for row in d["rows"]:
        assert (row["change"] is None) != (row["not_compared_reason"] is None)
        if row["change"]:
            assert row["change"]["assessment"] is None and row["first"] and row["second"]
    assert any(r["change"] and r["change"]["delta"] == "1.0" for r in d["rows"])
    assert [r["not_compared_reason"] for r in d["rows"]].count("only_in_one_report") == 1
    assert not re.search(r"improv|deteriorat|worsen", str(d["rows"]), re.I)


def test_compare_refuses_same_unconfirmed_and_foreign(two, new_api):
    from tests.labs.conftest import consented
    c, a, b = two
    assert c.get(f"{E}/reports/compare?first={a}&second={a}").status_code == 400
    assert c.get(f"{E}/reports/compare?first={a}").status_code == 400
    other = new_api()
    consented(other, email="other-compare@example.org")
    assert other.get(f"{E}/reports/compare?first={a}&second={b}").status_code == 404
    assert other.get(f"{E}/reports/{a}/export.pdf").status_code == 404


def test_export_repeats_the_confirmed_values(confirmed):
    client, rid, _ = confirmed
    s = client.get(f"/api/v1/labs/reports/{rid}/summary").get_json()
    r = client.get(f"{E}/reports/{rid}/export.pdf")
    assert r.status_code == 200 and r.data.startswith(b"%PDF")
    assert r.headers["Cache-Control"] == "no-store" and "attachment" in r.headers["Content-Disposition"]
    text = " ".join(" ".join(p.get_text() for p in fitz.open("pdf", r.data)).split())
    for o in s["observations"]:
        assert o["value"] in text and o["name"].split()[0] in text
        if o["reported_range"]:
            assert o["reported_range"].split()[0] in text
    assert "Not a diagnosis" in text and "call 112" in text and "Limits" in text


def test_export_needs_sign_in_and_confirmation(api, patient):
    from tests.interpretation.conftest import sample
    from tests.labs.conftest import upload
    data, ext = sample("report_text_basic")
    rid = upload(patient, data, "x" + ext).get_json()["report"]["id"]
    assert patient.get(f"{E}/reports/{rid}/export.pdf").status_code == 409


def _summary(**kw):
    o = {"observation_id": "o1", "name": "Test <b>x</b>", "name_on_report": "<script>alert(1)</script>", "value": "5",
         "comparator": "<", "unit": "mg/dL", "reported_range": None, "printed_flag": None, "printed_flag_text": "HH",
         "comparison": "unavailable", "lab_critical": True, "previous_compatible": None, "sample_date": None,
         "limitations": []}
    return {"summary_version": "t", "report": {"lab_name": None, "sample_date": None, "confirmed_at": None},
            "totals": {"observations": 1, "within": 0, "below": 0, "above": 0, "outside_expected": 0, "unavailable": 1},
            "observations": [o], "lab_critical": ["o1"], "missing_information": [], "discussion_points": [],
            "notice": "n", **kw}


def test_export_escapes_report_text_and_keeps_the_critical_notice():
    h = html(_summary(), provenance={}, generated_at="t")
    assert "<script>" not in h and "&lt;5 mg/dL" in h and "none printed" in h
    assert "marked as critical" in h and "call 112" in h


def test_long_report_paginates():
    s = _summary()
    s["observations"] = [{**s["observations"][0], "observation_id": f"o{i}", "name": f"Test {i}"} for i in range(150)]
    s["lab_critical"] = []
    d = fitz.open("pdf", pdf(s, provenance={}))
    assert len(d) > 3 and "Test 149" in "".join(p.get_text() for p in d)
