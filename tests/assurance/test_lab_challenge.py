"""Synthetic lab challenge evaluation and the Phase 9B parser fixes. All reports are SYNTHETIC."""

from __future__ import annotations

from tools import evaluate_lab_challenge as lc


def _extract(spec_id):
    from preventvital.config import load_config
    from preventvital.labs.files import inspect_upload
    from preventvital.labs.pipeline import run_extraction
    spec = next(s for s in lc.SPECS if s["id"] == spec_id)
    data, name = lc.render(spec)
    cfg = load_config("testing")
    return run_extraction(data, inspect_upload(data, name, cfg).kind, cfg)


def test_scientific_notation_multiplier_stays_with_the_unit():
    res = _extract("sci_notation")
    wbc = next(o for o in res.observations if "Leucocyte" in o.raw.printed_name)
    assert wbc.raw.value_text == "7.2" and wbc.raw.unit_text == "x10^3/uL"
    assert wbc.raw.reference_range_text == "4.0 - 11.0"
    assert wbc.normalized.canonical_value is None  # an unrecognised unit is never converted or scored


def test_different_patient_names_raise_a_warning():
    assert "multiple_patient_names" in _extract("multipage_name_mismatch").report_warnings
    assert "multiple_patient_names" not in _extract("unit_variants").report_warnings


def test_challenge_evaluation_runs_and_reports_intervals():
    pdf_only = [s for s in lc.SPECS if s["format"] in ("pdf", "pdf_multipage")]
    orig = lc.SPECS[:]
    try:
        lc.SPECS[:] = pdf_only
        res = lc.evaluate()
    finally:
        lc.SPECS[:] = orig
    o = res["overall"]
    assert res["synthetic_only"] is True and o["numeric_value"]["ci95"] is not None
    assert res["critical_errors"] == []
    assert o["identity_mismatch_warned"]["k"] == 1
