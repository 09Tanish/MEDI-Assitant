"""CR-05 / CR-14: mathematical reproduction of published examples, boundaries, invalid inputs and determinism.

Passing these shows the code reproduces published arithmetic. It is NOT evidence of clinical validity for anyone.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import pytest

from preventvital.cardio import equations as E
from preventvital.cardio import globorisk, reference

P = dict(age=55, total_cholesterol_mg_dl=213, hdl_mg_dl=50, sbp_mmhg=120, bp_treated=False, smoker=False,
         diabetes=False)
FR = dict(sex="male", age=50, bmi=25, sbp_mmhg=130, bp_treated=False, smoker=False, diabetes=False)


def test_every_published_reference_case_reproduces():
    results = reference.run_all()
    assert len(results) == 42
    assert [r for r in results if not r["passed"]] == []


@pytest.mark.parametrize("group,lp,risk", [("white_female", -29.67, 2.1), ("african_american_female", 86.16, 3.0),
                                           ("white_male", 60.69, 5.3), ("african_american_male", 18.97, 6.1)])
def test_pce_goff_2013_worked_example(group, lp, risk):
    r = E.pce_2013(group=group, **P)
    assert r.linear_predictor == pytest.approx(lp, abs=0.011)
    assert abs(r.risk_percent_1dp - risk) <= 0.15  # published logs are rounded; documented tolerance
    assert r.to_dict()["status"] == "mathematical_reproduction_not_a_clinical_estimate"


def test_white_male_difference_is_the_documented_rounding_effect():
    r = E.pce_2013(group="white_male", **P)
    assert r.risk_percent_1dp == 5.4  # published 5.3; explained by 2-dp logarithms in Table A, recorded not hidden


@pytest.mark.parametrize("age,ok", [(39, False), (40, True), (79, True), (79.9, True), (80, False)])
def test_pce_age_boundaries(age, ok):
    args = {**P, "age": age}
    if ok:
        assert 0 < E.pce_2013(group="white_female", **args).risk < 1
    else:
        with pytest.raises(E.NotApplicable):
            E.pce_2013(group="white_female", **args)


@pytest.mark.parametrize("field,value", [("total_cholesterol_mg_dl", 0), ("hdl_mg_dl", -1), ("sbp_mmhg", math.nan),
                                         ("sbp_mmhg", math.inf), ("age", "55"), ("hdl_mg_dl", None)])
def test_pce_rejects_invalid_numbers(field, value):
    with pytest.raises(E.InvalidInput):
        E.pce_2013(group="white_female", **{**P, field: value})


@pytest.mark.parametrize("field", ["bp_treated", "smoker", "diabetes"])
@pytest.mark.parametrize("value", [None, 0, 1, "no", "unknown"])
def test_yes_no_inputs_are_never_inferred(field, value):
    with pytest.raises(E.InvalidInput):
        E.pce_2013(group="white_female", **{**P, field: value})


@pytest.mark.parametrize("group", [None, "", "south_asian", "other", "asian_indian"])
def test_pce_population_group_is_never_assumed(group):
    with pytest.raises((E.InvalidInput, E.NotApplicable)):
        E.pce_2013(group=group, **P)


def test_framingham_reference_sets_differ_and_are_deterministic():
    a = [E.framingham_bmi_2008(**FR, reference_set=s).risk for s in E.FRAMINGHAM_REFERENCE_SETS]
    assert len(set(round(x, 6) for x in a)) == 3  # recalibrations are not interchangeable
    assert a == [E.framingham_bmi_2008(**FR, reference_set=s).risk for s in E.FRAMINGHAM_REFERENCE_SETS]


def test_framingham_rejects_unknown_reference_set_and_sex():
    with pytest.raises(E.InvalidInput):
        E.framingham_bmi_2008(**FR, reference_set="india_corrected")
    with pytest.raises(E.InvalidInput):
        E.framingham_bmi_2008(**{**FR, "sex": "unknown"})


def test_results_carry_coefficient_provenance():
    r = E.pce_2013(group="white_female", **P)
    assert r.coefficients_sha256 == E.coefficients_sha256() and len(r.coefficients_sha256) == 64
    assert E.coefficients()["pce_2013"]["source"]["pmid"]


def test_monotonic_in_systolic_pressure():
    lo = E.pce_2013(group="white_male", **{**P, "sbp_mmhg": 110}).risk
    hi = E.pce_2013(group="white_male", **{**P, "sbp_mmhg": 160}).risk
    assert hi > lo


def test_globorisk_equals_the_authors_r_code_for_india():
    """528 synthetic India profiles computed by the authors' own R package (tools/globorisk_reference_grid.R)."""
    rows = list(csv.DictReader((Path(__file__).with_name("globorisk_india_grid.csv")).open()))
    assert len(rows) == 528
    for r in rows:
        kw = dict(sex=["male", "female"][int(r["sex"])], age=int(r["age"]), sbp_mmhg=float(r["sbp"]),
                  smoker=r["smk"] == "1")
        lab = globorisk.india(version="lab", total_cholesterol_mmol_l=float(r["tc"]), diabetes=r["dm"] == "1", **kw)
        assert lab.risk == pytest.approx(float(r["lab"]), abs=1e-12)
        office = globorisk.india(version="office", bmi=float(r["bmi"]), **kw)
        assert office.risk == pytest.approx(float(r["office"]), abs=1e-12)


G = dict(sex="male", age=50, sbp_mmhg=130, smoker=False)


@pytest.mark.parametrize("change,exc", [({"age": 39}, E.NotApplicable), ({"age": 81}, E.NotApplicable),
                                        ({"sex": "other"}, E.InvalidInput), ({"smoker": None}, E.InvalidInput),
                                        ({"sbp_mmhg": 13}, E.InvalidInput)])
def test_globorisk_boundaries(change, exc):
    with pytest.raises(exc):
        globorisk.india(version="office", bmi=25, **{**G, **change})


def test_globorisk_refuses_cholesterol_in_the_wrong_unit_and_missing_inputs():
    with pytest.raises(E.InvalidInput):
        globorisk.india(version="lab", total_cholesterol_mmol_l=190, diabetes=False, **G)   # a mg/dL value
    with pytest.raises(E.InvalidInput):
        globorisk.india(version="lab", total_cholesterol_mmol_l=5, diabetes=None, **G)
    with pytest.raises(E.InvalidInput):
        globorisk.india(version="office", bmi=None, **G)
