"""Phase 20B (W15 / DQ-12): printed method, specimen and fasting status (Phase 21 capture) drive the compatibility
rules for both pairs and trend series. Nothing is inferred when they are missing."""
from __future__ import annotations

from preventvital.dataquality import compatibility as C


def _v(oid, value, *, test="glucose_fasting", date="2026-01-05", unit="mg/dL", **method):
    m = {"assay": None, "specimen": None, "fasting_status": None, "collection_time": None, "device": None,
         "position": None, "site": None, "context": None}
    m.update(method)
    return {"observation_id": oid, "report_id": f"r-{oid}", "identity": {"test_id": test},
            "dates": {"sample": date}, "current": {"value": value, "unit": unit, "comparator": None}, "method": m}


def test_requirements_come_from_the_loinc_method_specific_category():
    assert C.method_requirements("ldl_cholesterol") == ("assay",)
    assert C.method_requirements("glucose_fasting") == ()
    assert C.method_requirements("not_a_test") == ()


def test_pair_differing_specimen_is_incompatible_and_case_is_ignored():
    a = _v("a", "99", specimen="Serum")
    assert C.compare(a, _v("b", "101", specimen="PLASMA"))["reason"] == "method_differs:specimen"
    assert C.compare(a, _v("b", "101", specimen=" serum. "))["result"] == C.COMPATIBLE


def test_no_synonym_inference():
    """'Ser' is not assumed to mean 'serum'; different printed text counts as different."""
    assert C.compare(_v("a", "99", specimen="Ser"), _v("b", "99", specimen="Serum"))["result"] == C.INCOMPATIBLE


def test_ldl_requires_printed_assay_on_both_results():
    a = _v("a", "100", test="ldl_cholesterol", assay="Direct")
    b = _v("b", "104", test="ldl_cholesterol")
    assert C.compare(a, b) == {"result": C.UNCERTAIN, "reason": "method_not_recorded:assay"}
    calc = _v("c", "104", test="ldl_cholesterol", assay="Calculated (Friedewald)")
    assert C.compare(a, calc)["reason"] == "method_differs:assay"
    same = _v("d", "104", test="ldl_cholesterol", assay="direct")
    assert C.compare(a, same)["result"] == C.COMPATIBLE


def test_explicit_empty_requirement_still_respected():
    a = _v("a", "100", test="ldl_cholesterol", assay="Direct")
    b = _v("b", "104", test="ldl_cholesterol")
    assert C.compare(a, b, required_method=())["result"] == C.COMPATIBLE


def test_series_excludes_minority_method_and_keeps_unknowns():
    pts = [_v("a", "99", date="2026-01-01", specimen="Serum"), _v("b", "101", date="2026-02-01", specimen="Serum"),
           _v("c", "97", date="2026-03-01", specimen="Capillary whole blood"), _v("d", "100", date="2026-04-01")]
    s = {p["observation_id"]: p for p in C.series(pts)["points"]}
    assert s["a"]["plotted"] and s["b"]["plotted"] and s["d"]["plotted"]
    assert not s["c"]["plotted"] and s["c"]["excluded_reason"] == "method_differs:specimen"


def test_series_tie_excludes_every_point_recording_that_field():
    pts = [_v("a", "99", date="2026-01-01", fasting_status="Fasting"),
           _v("b", "130", date="2026-02-01", fasting_status="Post prandial"), _v("c", "100", date="2026-03-01")]
    s = {p["observation_id"]: p for p in C.series(pts)["points"]}
    assert s["a"]["excluded_reason"] == s["b"]["excluded_reason"] == "method_differs_no_majority:fasting_status"
    assert s["c"]["plotted"]


def test_series_ldl_without_printed_assay_is_not_plotted():
    pts = [_v("a", "100", test="ldl_cholesterol", date="2026-01-01", assay="Direct"),
           _v("b", "104", test="ldl_cholesterol", date="2026-02-01")]
    s = {p["observation_id"]: p for p in C.series(pts)["points"]}
    assert s["a"]["plotted"] and s["b"]["excluded_reason"] == "method_not_recorded:assay"
