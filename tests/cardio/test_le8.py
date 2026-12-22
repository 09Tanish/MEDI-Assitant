"""CR-04: Life's Essential 8 as a health construct (not a risk prediction). Point tables from Lloyd-Jones 2022."""
from __future__ import annotations

import pytest

from preventvital.cardio import le8

FULL = {"mepa_score": 12, "activity_minutes_per_week": 150, "nicotine_status": "never",
        "lives_with_indoor_smoker": False, "sleep_hours": 7.5, "bmi": 23.0, "non_hdl_mg_dl": 120,
        "lipid_drug_treated": False, "diabetes": False, "fasting_glucose_mg_dl": 90, "hba1c_pct": None,
        "sbp_mmhg": 118, "dbp_mmhg": 76, "bp_treated": False}


def test_composite_is_unweighted_mean_and_labelled_as_construct():
    r = le8.score(FULL).to_dict()
    assert r["composite_status"] == "complete" and r["category"] == "high"
    pts = [m["points"] for m in r["metrics"]]
    assert r["composite"] == pytest.approx(sum(pts) / 8)
    assert r["nature"] == "cardiovascular_health_construct_not_a_risk_prediction"


def test_missing_metric_gives_no_composite_and_is_never_scored_as_poor():
    r = le8.score({**FULL, "sleep_hours": None}).to_dict()
    assert r["composite"] is None
    sleep = next(m for m in r["metrics"] if m["metric"] == "sleep")
    assert sleep["status"] == "missing" and sleep["points"] is None


def test_underweight_requires_clinician_judgement():
    m = le8.bmi(17.9)
    assert m.status == "requires_clinician_judgement" and m.points is None


def test_asian_pacific_bmi_scale_is_separate_and_explicit():
    assert le8.bmi(24, "standard").points == 100 and le8.bmi(24, "asian_pacific_alternative").points == 75
    with pytest.raises(ValueError):
        le8.bmi(24, "indian_custom")


def test_glucose_inconsistency_is_not_resolved_automatically():
    m = le8.blood_glucose(diabetes=False, fasting_glucose_mg_dl=130)
    assert m.status == "requires_clinician_judgement"


def test_household_smoke_unknown_is_missing_not_assumed():
    assert le8.nicotine("never", None).status == "missing"
