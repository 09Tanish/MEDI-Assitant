"""Shared input limits of the cardiovascular models (AUD-04-002)."""
import json
import math
from pathlib import Path

import pytest

from preventvital.cardio import equations as E
from preventvital.cardio import globorisk, le8, limits

DATA = json.loads((Path(__file__).parents[2] / "docs/audit/datasets/package3_wrong_units_v1.json").read_text())
FLAGS = dict(bp_treated=False, smoker=False, diabetes=False)
PCE = dict(group="white_female", age=55, total_cholesterol_mg_dl=213, hdl_mg_dl=50, sbp_mmhg=120, **FLAGS)
FRAMINGHAM = dict(sex="male", age=50, bmi=25, sbp_mmhg=130, **FLAGS)
LAB = dict(version="lab", sex="male", age=50, sbp_mmhg=130, smoker=False, diabetes=False, total_cholesterol_mmol_l=5.0)
OFFICE = dict(version="office", sex="male", age=50, sbp_mmhg=130, smoker=False, bmi=25)
MODELS = {"pce": (E.pce_2013, PCE), "framingham": (E.framingham_bmi_2008, FRAMINGHAM), "globorisk_lab": (globorisk.india, LAB),
          "globorisk_office": (globorisk.india, OFFICE)}
METRIC = {"sbp_mmhg": lambda v: le8.blood_pressure(v, 76, False), "dbp_mmhg": lambda v: le8.blood_pressure(118, v, False),
          "bmi": le8.bmi, "non_hdl_mg_dl": lambda v: le8.blood_lipids(v, False),
          "fasting_glucose_mg_dl": lambda v: le8.blood_glucose(diabetes=False, fasting_glucose_mg_dl=v),
          "hba1c_pct": lambda v: le8.blood_glucose(diabetes=False, hba1c_pct=v)}


def test_the_list_has_thirty_inputs():
    assert len(DATA["inputs"]) == 30


@pytest.mark.parametrize("case", DATA["inputs"], ids=lambda c: f"{c['field']}={c['value']}")
def test_every_wrong_unit_input_is_refused_by_every_model(case):
    field, tried = case["field"], 0
    for fn, base in MODELS.values():
        if field in base:
            tried += 1
            with pytest.raises((E.InvalidInput, E.NotApplicable)):
                fn(**{**base, field: case["value"]})
    if field in METRIC:
        tried += 1
        m = METRIC[field](case["value"])
        assert m.status == "invalid_input" and m.points is None
        assert "check the unit" in m.detail
    assert tried


@pytest.mark.parametrize("name", limits.LIMITS)
def test_limits_are_inclusive_and_refuse_the_next_value(name):
    lo, hi, unit, source = limits.LIMITS[name]
    assert limits.problem(name, lo) is None and limits.problem(name, hi) is None
    assert unit in limits.problem(name, math.nextafter(lo, -math.inf))
    assert unit in limits.problem(name, math.nextafter(hi, math.inf))
    assert limits.problem(name, math.nan) and limits.problem(name, True) and limits.problem(name, "120")
    assert source


def test_limits_without_a_source_say_so():
    ours = {k for k, v in limits.LIMITS.items() if "[CLINICAL]" in v[3]}
    assert ours == {"dbp_mmhg", "hdl_mg_dl", "non_hdl_mg_dl", "fasting_glucose_mg_dl", "hba1c_pct"}


def test_framingham_age_is_the_published_range_in_completed_years():
    for age in (30, 74, 74.9):
        assert 0 < E.framingham_bmi_2008(**{**FRAMINGHAM, "age": age}).risk < 1
    for age in (29.9, 75, 17):
        with pytest.raises(E.NotApplicable):
            E.framingham_bmi_2008(**{**FRAMINGHAM, "age": age})


def test_hdl_cannot_exceed_the_total_it_is_part_of():
    with pytest.raises(E.InvalidInput, match="lower than total"):
        E.pce_2013(**{**PCE, "total_cholesterol_mg_dl": 90, "hdl_mg_dl": 90})


def test_diastolic_pressure_must_be_the_lower_one():
    assert le8.blood_pressure(80, 120, False).status == "invalid_input"


def test_a_refused_metric_leaves_no_composite():
    r = le8.score({"mepa_score": 15, "activity_minutes_per_week": 150, "nicotine_status": "never",
                   "lives_with_indoor_smoker": False, "sleep_hours": 7.5, "bmi": 23.0, "non_hdl_mg_dl": 3.1,
                   "lipid_drug_treated": False, "diabetes": False, "fasting_glucose_mg_dl": 90, "sbp_mmhg": 118,
                   "dbp_mmhg": 76, "bp_treated": False})
    assert r.composite is None and r.composite_status == "incomplete"
