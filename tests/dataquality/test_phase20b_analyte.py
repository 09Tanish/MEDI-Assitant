"""Phase 20B (W14 / DQ-03): evidence-cited analyte-specific conversions."""
from __future__ import annotations

import copy
import json
from decimal import Decimal

import pytest

from preventvital.measures import analyte as A
from preventvital.dataquality import compatibility as C
from preventvital.dataquality import detection as Det
from preventvital.measures import units as U

REG = json.loads(A.PATH.read_text(encoding="utf-8"))


def test_registry_is_not_clinically_approved():
    assert REG["clinical_use"] == "not_approved" and REG["approval"]["approved"] is False
    assert REG["status"] == "engineering_verified_not_clinically_approved"


@pytest.mark.parametrize("e", [e for e in REG["entries"] if e["status"] == "evidence_cited"],
                         ids=lambda e: e["test_ids"][0])
def test_cited_molar_mass_matches_formula_independently(e):
    ev = e["evidence"]
    assert ev["chebi_id"].startswith("CHEBI:") and len(ev["sha256"]) == 64 and ev["url"].startswith("https://")
    derived = A.formula_mass(ev["formula"], REG["atomic_weights"]["values"])
    assert abs(derived - Decimal(ev["molar_mass_g_per_mol"])) <= Decimal("0.02")


def test_loader_refuses_a_cited_mass_that_disagrees_with_its_formula():
    bad = copy.deepcopy(REG)
    bad["entries"][0]["evidence"]["molar_mass_g_per_mol"] = "181.5"
    with pytest.raises(A.AnalyteRegistryError):
        A.validate(bad)


def test_loader_refuses_clinical_use_without_an_approver():
    bad = copy.deepcopy(REG)
    bad["clinical_use"] = "approved"
    with pytest.raises(A.AnalyteRegistryError):
        A.validate(bad)


def test_formula_parser_refuses_unknown_elements_and_junk():
    with pytest.raises(A.AnalyteRegistryError):
        A.formula_mass("C6H12O6Na", REG["atomic_weights"]["values"])
    with pytest.raises(A.AnalyteRegistryError):
        A.formula_mass("C6 H12", REG["atomic_weights"]["values"])


@pytest.mark.parametrize("test_id,value,frm,to,expected", [
    ("glucose_fasting", "99", "mg/dL", "mmol/L", "5.50"),
    ("glucose_fasting", "5.5", "mmol/L", "mg/dL", "99.1"),
    ("cholesterol_total", "200", "mg/dL", "mmol/L", "5.172"),
    ("hdl_cholesterol", "1.30", "mmol/L", "mg/dl", "50.27"),
    ("creatinine", "1.0", "mg/dL", "umol/L", "88.4"),
    ("creatinine", "88", "µmol/L", "mg/dL", "0.995"),
])
def test_performed_conversions(test_id, value, frm, to, expected):
    c = A.convert(test_id, value, frm, to)
    assert c.status == A.PERFORMED and c.value == expected
    t = c.transformation()
    assert t["clinical_use"] == "not_approved" and t["original"]["value"] == value
    assert t["evidence"]["chebi_id"].startswith("CHEBI:")


def test_performed_conversion_agrees_with_catalogue_factor_reference():
    """The catalogue's own (unreviewed) factors agree with the cited molar masses to their printed precision."""
    assert abs(Decimal(A.convert("glucose_fasting", "1", "mmol/L", "mg/dL").unrounded) - Decimal("18.016")) < \
        Decimal("0.001")
    assert abs(Decimal(A.convert("cholesterol_total", "1", "mmol/L", "mg/dL").unrounded) - Decimal("38.67")) < \
        Decimal("0.005")
    assert abs(Decimal(A.convert("creatinine", "1", "mg/dL", "µmol/L").unrounded) - Decimal("88.4")) < \
        Decimal("0.05")


@pytest.mark.parametrize("test_id,frm,to", [
    ("triglycerides", "mg/dL", "mmol/L"), ("vitamin_d_25oh", "ng/mL", "nmol/L"),
    ("vitamin_b12", "pg/mL", "pmol/L"), ("hba1c", "%", "mmol/mol"),
])
def test_conventions_and_regressions_are_not_performed(test_id, frm, to):
    c = A.convert(test_id, "5", frm, to)
    assert c.status == A.NOT_PERFORMED and c.value is None and "NOT PERFORMED" in c.reason


def test_unknown_test_wrong_units_and_bad_values_refused():
    assert A.convert("unknown_test", "5", "mg/dL", "mmol/L").status == A.NO_ENTRY
    assert A.convert("glucose_fasting", "5", "mg/dL", "g/L").status == A.NOT_PERFORMED
    assert A.convert("glucose_fasting", "5", "mg/dL", None).status == A.NOT_PERFORMED
    assert A.convert("glucose_fasting", 5.5, "mmol/L", "mg/dL").status == U.INVALID_VALUE  # floats refused
    assert A.convert("glucose_fasting", "abc", "mmol/L", "mg/dL").status == U.INVALID_VALUE


def test_generic_unit_module_still_refuses_analyte_conversions():
    assert U.convert("99", "mg/dL", "mmol/L").status == U.ANALYTE_SPECIFIC


def _v(oid, rid, value, unit, test="glucose_fasting", date="2026-01-05"):
    return {"observation_id": oid, "report_id": rid, "confirmation": "confirmed", "domain": "laboratory",
            "identity": {"test_id": test}, "dates": {"sample": date},
            "current": {"value": value, "unit": unit, "comparator": None}}


def test_consistency_within_printed_precision():
    ok = A.consistent_within_reported_precision("glucose_fasting", "99", "mg/dL", "5.5", "mmol/L")
    assert ok["consistent"] is True
    bad = A.consistent_within_reported_precision("glucose_fasting", "110", "mg/dL", "5.5", "mmol/L")
    assert bad["consistent"] is False
    assert A.consistent_within_reported_precision("triglycerides", "150", "mg/dL", "1.7", "mmol/L")[
        "consistent"] is None


def test_detection_uses_cited_conversion_only_to_annotate_a_conflict():
    """Frozen v1 case D07: analyte-specific units cannot be shown equal while the registry is not approved. The cited
    conversion only explains whether the two printed values agree; the pair stays a conflict (both excluded until the
    user reviews), never a duplicate (which would count one result once)."""
    same = Det._same_result(_v("a", "r1", "99", "mg/dL"), _v("b", "r2", "5.5", "mmol/L"))
    assert same == (False, "unit_differs_consistent_after_cited_analyte_conversion")
    diff = Det._same_result(_v("a", "r1", "130", "mg/dL"), _v("b", "r2", "5.5", "mmol/L"))
    assert diff == (False, "unit_differs_value_differs_after_cited_analyte_conversion")
    tg = Det._same_result(_v("a", "r1", "150", "mg/dL", "triglycerides"),
                          _v("b", "r2", "1.7", "mmol/L", "triglycerides"))
    assert tg == (False, "unit_differs")
    groups = Det.detect([_v("a", "r1", "99", "mg/dL"), _v("b", "r2", "5.5", "mmol/L")], {"r1": "h1", "r2": "h2"})
    assert [g["kind"] for g in groups] == ["conflict"]
    assert groups[0]["reasons"] == ["unit_differs_consistent_after_cited_analyte_conversion"]


def test_an_approved_registry_would_be_needed_before_detection_relies_on_it(monkeypatch):
    approved = {**A.registry(), "clinical_use": "approved"}
    monkeypatch.setattr(A, "registry", lambda: approved)
    same = Det._same_result(_v("a", "r1", "99", "mg/dL"), _v("b", "r2", "5.5", "mmol/L"))
    assert same == (True, "consistent_after_cited_analyte_conversion")


def test_trend_still_excludes_converted_points_until_clinical_approval():
    s = C.series([_v("a", "r1", "99", "mg/dL"), _v("b", "r2", "5.6", "mmol/L", date="2026-02-05"),
                  _v("c", "r3", "101", "mg/dL", date="2026-03-05")])
    pts = {p["observation_id"]: p for p in s["points"]}
    assert s["plot_unit"] == "mg/dL" and not pts["b"]["plotted"]
    assert pts["b"]["excluded_reason"] == "unit_conversion_not_verified"
    assert pts["b"]["analyte_conversion"] == "cited_clinical_approval_pending"
    cmp = C.compare(_v("a", "r1", "99", "mg/dL"), _v("b", "r2", "5.6", "mmol/L"))
    assert cmp["result"] == C.UNCERTAIN and cmp["analyte_conversion"] == "cited_clinical_approval_pending"


def test_clinical_engines_do_not_import_the_analyte_module():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / "preventvital"
    users = [str(p.relative_to(root)) for p in root.rglob("*.py")
             if "measures.analyte" in p.read_text(encoding="utf-8") or
             ("import analyte" in p.read_text(encoding="utf-8") and p.parent.name not in ("dataquality", "measures"))]
    assert users == []
