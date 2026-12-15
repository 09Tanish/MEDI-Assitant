"""Pure engine tests with the documented SYNTHETIC configuration. Numbers have no clinical meaning."""
from __future__ import annotations

import copy
import re
from datetime import date

import pytest

from preventvital.score import engine
from preventvital.score.config import parse_config
from tests.score.conftest import synthetic

AS_OF = date(2026, 6, 1)
POP = {"age_years": None, "sex": None, "pregnancy": None}


def conf(**changes) -> dict:
    return parse_config(synthetic(**changes)).model_dump(mode="json")


def obs(test_id, value, unit, sample_date="2026-05-01", **extra):
    return {"observation_id": f"o-{test_id}-{sample_date}", "report_id": "r1", "test_id": test_id, "value": value,
            "comparator": None, "unit": unit, "canonical_value": None, "canonical_unit": None,
            "sample_date": sample_date, "confirmed_at": "2026-05-02T00:00:00+00:00", **extra}


BASIC = [obs("hba1c", "6.1", "%"), obs("glucose_fasting", "104", "mg/dL"), obs("cholesterol_total", "212", "mg/dL"),
         obs("hdl_cholesterol", "44", "mg/dL"), obs("ldl_cholesterol", "138", "mg/dL"),
         obs("triglycerides", "168", "mg/dL")]


def test_synthetic_calculation_matches_hand_arithmetic():
    res = engine.compute(conf(), BASIC, POP, AS_OF)
    assert res["status"] == "calculated"
    d = {x["domain_id"]: x for x in res["domains"]}
    # metabolic: 6.1/10*100 = 61, 104/200*100 = 52 -> 56.5 ; heart: 53, 69, 44, 42 -> 52.0
    assert d["metabolic"]["score"] == "56.5" and d["heart"]["score"] == "52.0"
    assert d["liver_kidney"]["score"] is None and d["liver_kidney"]["status"] == "insufficient_data"
    assert res["overall_score"] == "54.3"  # (56.5 + 52.0) / 2 = 54.25, rounded half up
    assert res["coverage"]["value"] == "0.5000" and res["coverage"]["parameters_used"] == 6
    p = {x["parameter_id"]: x for x in res["parameters"]}
    assert p["p_hba1c"]["parameter_score"] == "61.0" and p["p_hba1c"]["contribution_to_overall"] == "15.3"
    assert p["p_alt"]["excluded_reason"] == "missing" and p["p_alt"]["contribution_to_overall"] is None


def test_deterministic_and_order_independent():
    a = engine.compute(conf(), BASIC, POP, AS_OF)
    b = engine.compute(conf(), list(reversed(copy.deepcopy(BASIC))), POP, AS_OF)
    assert a == b == engine.compute(conf(), BASIC, POP, AS_OF)


def test_missing_data_is_never_scored_as_poor():
    full = engine.compute(conf(), BASIC, POP, AS_OF)
    fewer = engine.compute(conf(), [o for o in BASIC if o["test_id"] != "glucose_fasting"], POP, AS_OF)
    d = {x["domain_id"]: x for x in fewer["domains"]}
    # metabolic is now HbA1c alone (61.0), not dragged towards zero by the missing glucose
    assert d["metabolic"]["score"] == "61.0" and d["metabolic"]["coverage"] == "0.5000"
    assert fewer["missing_parameters"] and all(m["reason"] for m in fewer["missing_parameters"])
    assert any("never counted as a poor result" in x for x in fewer["explanation"])
    assert full["overall_score"] != fewer["overall_score"]


def test_insufficient_data_returns_no_number():
    res = engine.compute(conf(), [obs("hba1c", "6.1", "%")], POP, AS_OF)
    assert res["status"] == "insufficient_data" and res["overall_score"] is None
    assert engine.compute(conf(), [], POP, AS_OF)["overall_score"] is None


def test_domain_coverage_minimum_withholds_domain():
    res = engine.compute(conf(), [obs("cholesterol_total", "212", "mg/dL")] + BASIC[:2], POP, AS_OF)
    d = {x["domain_id"]: x for x in res["domains"]}
    assert d["heart"]["score"] is None and d["heart"]["coverage"] == "0.2500"  # 1 of 4 < 0.5


@pytest.mark.parametrize("o,reason", [
    (obs("hba1c", "48", "mmol/mol"), "unit_incompatible"),
    (obs("hba1c", "6.1", "furlongs"), "unit_incompatible"),
    (obs("hba1c", "5.0", "%", comparator="<"), "censored_value"),
    (obs("hba1c", "6.1", "%", sample_date="2024-01-01"), "outside_recency_window"),
    (obs("hba1c", "6.1", "%", sample_date="2026-07-01"), "future_sample_date"),
    (obs("hba1c", "6.1", "%", sample_date=None), "missing_sample_date"),
])
def test_unusable_inputs_are_excluded_with_reason(o, reason):
    res = engine.compute(conf(), [o], POP, AS_OF)
    p = next(x for x in res["parameters"] if x["parameter_id"] == "p_hba1c")
    assert not p["used"] and p["excluded_reason"] == reason and p["parameter_score"] is None


def test_canonical_value_in_parameter_unit_is_used():
    o = obs("glucose_fasting", "5.8", "mmol/L", canonical_value="104.5", canonical_unit="mg/dL")
    p = next(x for x in engine.compute(conf(), [o], POP, AS_OF)["parameters"] if x["parameter_id"] == "p_glucose")
    assert p["used"] and p["value_used"] == "104.5"


def test_newest_result_is_used_even_if_unusable():
    older = obs("hba1c", "6.1", "%", sample_date="2026-04-01")
    newest = obs("hba1c", "6.1", "mmol/mol", sample_date="2026-05-01")
    p = next(x for x in engine.compute(conf(), [older, newest], POP, AS_OF)["parameters"]
             if x["parameter_id"] == "p_hba1c")
    assert p["excluded_reason"] == "unit_incompatible" and p["input"]["sample_date"] == "2026-05-01"


def test_bands_and_exclude_outside_range():
    c = synthetic()
    c["parameters"][0]["normalization"] = {"method": "bands", "bands": [{"low": "0", "high": "5", "score": "10"},
                                                                         {"low": "5", "high": "8", "score": "20"}]}
    c["parameters"][1]["normalization"] = {"method": "piecewise_linear", "points": [["0", "0"], ["100", "100"]],
                                           "outside_range": "exclude"}
    res = engine.compute(parse_config(c).model_dump(mode="json"), BASIC, POP, AS_OF)
    p = {x["parameter_id"]: x for x in res["parameters"]}
    assert p["p_hba1c"]["parameter_score"] == "20.0"
    assert p["p_glucose"]["excluded_reason"] == "value_outside_normalization_range"


def test_population_restriction():
    c = conf(population={"description": "Synthetic adults", "age_min_years": 18})
    res = engine.compute(c, BASIC, POP, AS_OF)
    assert res["status"] == "not_applicable" and res["status_reason"] == "population_unknown"
    assert res["overall_score"] is None
    assert engine.compute(c, BASIC, {**POP, "age_years": 12}, AS_OF)["status_reason"] == "population_not_applicable"
    assert engine.compute(c, BASIC, {**POP, "age_years": 40}, AS_OF)["status"] == "calculated"


def test_confidence_label_only_from_configuration():
    assert engine.compute(conf(), BASIC, POP, AS_OF)["confidence"]["label"] is None
    c = conf(confidence={"method": "weighted_input_coverage",
                         "bands": [{"min_coverage": "0.4", "label": "synthetic label A"},
                                   {"min_coverage": "0.9", "label": "synthetic label B"}]})
    assert engine.compute(c, BASIC, POP, AS_OF)["confidence"]["label"] == "synthetic label A"


def test_engine_has_no_health_judgement_words():
    text = " ".join(engine.compute(conf(), BASIC, POP, AS_OF)["explanation"]).lower()
    for word in ("healthy", "improv", "worse", "risk", "diagnos", "good", "bad", "normal"):
        assert re.search(r"\b" + word, text) is None, word
