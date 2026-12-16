"""Pure validation, unit handling, BMI and trend arithmetic (PR 9). Synthetic values only."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from preventvital.core.errors import ApiError
from preventvital.health import calculations as calc
from preventvital.health import catalogue as cat
from preventvital.health import validation as v
from preventvital.health.service import summarize

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
WHEN = "2026-12-17T08:00:00+05:30"


def obs(kind, values, unit=None, **kw):
    body = {"kind": kind, "values": values, "measured_at": WHEN, **kw}
    if unit:
        body["unit"] = unit
    return v.observation(body, NOW)


def err(fn) -> ApiError:
    with pytest.raises(ApiError) as e:
        fn()
    return e.value


def test_blood_pressure_kept_as_entered_and_canonical():
    p = obs("blood_pressure", {"systolic": "126", "diastolic": 81}, "mmHg")
    assert p["record"]["components"] == {"systolic": {"value": "126", "unit": "mmHg"},
                                         "diastolic": {"value": "81", "unit": "mmHg"}}
    assert p["measured_at"] == datetime(2026, 12, 17, 2, 30, tzinfo=timezone.utc)  # stored in UTC


@pytest.mark.parametrize("kind,value,unit,expected", [
    ("weight", "154", "lb", "69.9"),          # 154 * 0.45359237 = 69.853...
    ("weight", 70, "kg", "70.0"),
    ("height", "1.72", "m", "172.0"),
    ("height", "68", "in", "172.7"),          # 68 * 2.54 = 172.72
    ("waist_circumference", "34", "in", "86.4"),
    ("body_temperature", "98.6", "degF", "37.0"),
    ("body_temperature", "36.8", "Cel", "36.8"),
])
def test_exact_unit_conversion(kind, value, unit, expected):
    p = obs(kind, {"value": value}, unit)
    assert p["record"]["components"]["value"]["value"] == expected
    assert p["record"]["entered"]["value"] == {"value": str(Decimal(str(value))), "unit": unit}


def test_kpa_blood_pressure_converted():
    p = obs("blood_pressure", {"systolic": "16", "diastolic": "10.7"}, "kPa")
    assert p["record"]["components"]["systolic"]["value"] == "120"   # 16 * 7.50062 = 120.01
    assert p["record"]["components"]["diastolic"]["value"] == "80"   # 10.7 * 7.50062 = 80.26


@pytest.mark.parametrize("kind,values,unit,code", [
    ("weight", {"value": 70}, "stone", "unit_not_supported"),
    ("blood_pressure", {"systolic": 80, "diastolic": 120}, "mmHg", "inconsistent_values"),
    ("blood_pressure", {"systolic": 120}, "mmHg", "invalid_field"),
    ("weight", {"value": 7000}, "kg", "value_out_of_range"),
    ("oxygen_saturation", {"value": 101}, "%", "value_out_of_range"),
    ("heart_rate", {"value": True}, "/min", "invalid_field"),
    ("heart_rate", {"value": "1e3"}, "/min", "invalid_field"),
    ("heart_rate", {"value": "NaN"}, "/min", "invalid_field"),
    ("glucose", {"value": 5}, None, "invalid_field"),
])
def test_invalid_measurements_rejected(kind, values, unit, code):
    assert err(lambda: obs(kind, values, unit)).code == code


def test_time_zone_required_and_future_rejected():
    assert err(lambda: v.observation({"kind": "heart_rate", "values": {"value": 70},
                                      "measured_at": "2026-12-17T08:00:00"}, NOW)).extra["fields"] == ["measured_at"]
    future = (NOW + timedelta(hours=1)).isoformat()
    assert "future" in err(lambda: v.observation({"kind": "heart_rate", "values": {"value": 70},
                                                  "measured_at": future}, NOW)).message


def test_methods_and_context_are_closed_lists():
    assert err(lambda: obs("heart_rate", {"value": 70}, method="smartwatch_magic")).extra["fields"] == ["method"]
    assert err(lambda: obs("heart_rate", {"value": 70}, context={"mood": "happy"})).code == "unknown_fields"
    assert err(lambda: obs("blood_pressure", {"systolic": 120, "diastolic": 80},
                           context={"rested_minutes": 999})).extra["fields"] == ["rested_minutes"]


def test_entry_limits_are_not_classifications():
    """The catalogue carries entry limits only; nothing labels a value."""
    for k in cat.KINDS.values():
        for c in k.components:
            lo, hi = c.entry_limits
            assert lo < hi
    src = (cat.__file__, v.__file__)
    for path in src:
        text = open(path, encoding="utf-8").read().lower()
        for word in ("hypertens" + "ive", "obese", "overweight\"", "normal range", "abnormal\""):
            assert word not in text


def test_lifestyle_answers_validated_without_scores():
    answers = {"duration_hours": "6.5", "quality": "fairly_bad"}
    p = v.lifestyle({"domain": "sleep", "answers": answers}, date(2026, 12, 17))
    assert p["answers"] == {"duration_hours": "6.5", "quality": "fairly_bad"}
    assert "score" not in str(p)
    e = err(lambda: v.lifestyle({"domain": "tobacco", "answers": {"status": "never", "amount_per_day": 5}},
                                date(2026, 12, 17)))
    assert e.code == "inconsistent_values"
    assert err(lambda: v.lifestyle({"domain": "sleep", "answers": {}}, date(2026, 12, 17))).code == "missing_fields"
    assert err(lambda: v.lifestyle({"domain": "sleep", "answers": {"duration_hours": 30}},
                                   date(2026, 12, 17))).extra["fields"] == ["duration_hours"]


def test_history_none_reported_is_explicit_and_exclusive():
    assert v.history({"category": "allergy", "none_reported": True})["record"] == {"none_reported": True}
    assert err(lambda: v.history({"category": "allergy", "none_reported": True,
                                  "details": {"substance": "x"}})).code == "invalid_field"
    assert err(lambda: v.history({"category": "medication", "details": {"reason": "x"}})).code == "missing_fields"


def test_family_history_has_no_names_and_no_premature_rule():
    assert err(lambda: v.family({"details": {"relative": "father", "condition": "stroke",
                                             "name": "Synthetic Person"}})).code == "unknown_fields"
    p = v.family({"entry_type": "premature_cvd_answer", "answer": "unsure"})
    assert p["record"] == {"question": cat.PREMATURE_CVD_QUESTION, "answer": "unsure"}


def test_goal_metrics_exclude_clinical_targets():
    e = err(lambda: v.goal({"title": "BP", "category": "custom", "metric": "systolic_bp", "target_value": 120,
                            "direction": "at_most"}, date(2026, 12, 17)))
    assert e.extra["fields"] == ["metric"] and "clinician" in e.message
    g = v.goal({"title": "Walk more", "category": "physical_activity", "metric": "moderate_minutes_per_week",
                "target_value": 150, "direction": "at_least"}, date(2026, 12, 17))
    assert g["unit"] == "min/wk"


def test_bmi_formula_and_height_choice():
    assert calc.bmi(Decimal("70.0"), Decimal("172.0")) == Decimal("23.7")   # 70 / 1.72^2 = 23.66
    assert calc.bmi(Decimal("55.5"), Decimal("160.0")) == Decimal("21.7")   # 21.68
    h1 = {"id": "a", "measured_at": NOW - timedelta(days=100)}
    h2 = {"id": "b", "measured_at": NOW - timedelta(days=10)}
    h3 = {"id": "c", "measured_at": NOW + timedelta(days=10)}
    assert calc.pick_height(NOW, [h1, h2, h3])["id"] == "b"
    assert calc.pick_height(NOW - timedelta(days=200), [h1, h2, h3])["id"] == "a"   # earliest after
    assert calc.pick_height(NOW, []) is None
    with pytest.raises(ValueError):
        calc.bmi(Decimal(70), Decimal(0))


def test_trend_summary_is_arithmetic_only():
    pts = [(NOW - timedelta(days=3), Decimal(130)), (NOW - timedelta(days=2), Decimal(124)), (NOW, Decimal(127))]
    s = summarize(pts, 0)
    assert s["count"] == 3 and s["min"] == "124" and s["max"] == "130" and s["mean"] == "127.0"
    assert s["difference_latest_minus_first"] == "-3"
    assert "not an assessment" in s["difference_note"]
    for word in ("improv", "worse", "better", "deteriorat"):
        assert word not in s["difference_note"].replace("improved or worsened", "")
    assert summarize([], 0) is None
    assert "difference_latest_minus_first" not in summarize(pts[:1], 0)
