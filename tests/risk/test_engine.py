"""Pure engine tests with synthetic rules. Thresholds are arbitrary and have no clinical meaning."""

from __future__ import annotations

import copy
from datetime import date

import pytest

from preventvital.risk import engine
from preventvital.risk.config import parse_config
from tests.risk.conftest import synthetic, synthetic_rules

AS_OF = date(2026, 6, 1)
POP = {"age_years": None, "sex": None, "pregnancy": None}


def snap(rule: dict) -> dict:
    conf = parse_config(rule).model_dump(mode="json")
    return {
        "rule_id": conf["rule_id"],
        "version": conf["version"],
        "checksum": "x",
        "mode": "demonstration",
        "config": conf,
    }


def obs(test_id, value, unit="mg/dL", sample_date="2026-05-01", **extra):
    return {
        "observation_id": f"o-{test_id}-{sample_date}-{value}",
        "report_id": "r1",
        "test_id": test_id,
        "value": value,
        "comparator": None,
        "unit": unit,
        "canonical_value": None,
        "canonical_unit": None,
        "sample_date": sample_date,
        "confirmed_at": "2026-05-02T00:00:00+00:00",
        "loinc": None,
        **extra,
    }


BASIC = [
    obs("hba1c", "6.1", "%"),
    obs("glucose_fasting", "104"),
    obs("cholesterol_total", "212"),
    obs("hdl_cholesterol", "44"),
    obs("ldl_cholesterol", "138"),
    obs("triglycerides", "168"),
]


def run(rule, observations=BASIC, pop=POP, tv=False):
    return engine.evaluate_rule(snap(rule), observations, pop, AS_OF, tv)


def test_demo_rules_cover_every_state():
    states = {r["rule_id"]: run(r)["state"] for r in synthetic_rules()}
    assert states == {
        "synthetic-demo-glycaemic-pattern": "rule_matched",
        "synthetic-demo-lipid-pattern": "rule_matched",
        "synthetic-demo-hdl-pattern": "rule_not_matched",
        "synthetic-demo-thyroid-pattern": "insufficient_data",
    }


def test_matched_rule_is_explained():
    r = run(synthetic("synthetic-demo-glycaemic-pattern"))
    assert r["flag_label"].startswith("Synthetic demonstration pattern") and r["follow_up_guidance"]
    assert r["matched_conditions"] == [
        "HbA1c (glycated haemoglobin) 6.1 % ≥ 6.05 %: yes",
        "Fasting plasma glucose 104 mg/dL in [103, 999) mg/dL: yes",
    ]
    sup = {s["test_id"]: s for s in r["supporting_observations"]}
    assert sup["hba1c"]["value_as_reported"] == "6.1" and sup["hba1c"]["sample_date"] == "2026-05-01"
    assert r["clinical_references"] and r["limitations"] and r["as_of"] == "2026-06-01"


def test_not_matched_is_not_an_all_clear():
    r = run(synthetic("synthetic-demo-hdl-pattern"))
    assert r["state"] == "rule_not_matched" and "not evidence that you have no health risk" in r["note"]
    assert r["follow_up_guidance"] == [] and r["flag_label"] is None


def _hdl(op, value):
    return synthetic("synthetic-demo-hdl-pattern", condition={"compare": {"obs": "hdl", "op": op, "value": value}})


@pytest.mark.parametrize(
    "op,value,expected",
    [
        ("lt", "44", "rule_not_matched"),
        ("le", "44", "rule_matched"),
        ("gt", "44", "rule_not_matched"),
        ("ge", "44", "rule_matched"),
        ("eq", "44.0", "rule_matched"),
        ("lt", "44.01", "rule_matched"),
    ],
)
def test_comparison_boundaries(op, value, expected):
    assert run(_hdl(op, value))["state"] == expected


@pytest.mark.parametrize(
    "lo_inc,hi_inc,low,high,expected",
    [
        (True, False, "44", "50", "rule_matched"),
        (False, False, "44", "50", "rule_not_matched"),
        (True, False, "40", "44", "rule_not_matched"),
        (True, True, "40", "44", "rule_matched"),
    ],
)
def test_between_inclusivity(lo_inc, hi_inc, low, high, expected):
    rule = synthetic(
        "synthetic-demo-hdl-pattern",
        condition={
            "between": {"obs": "hdl", "low": low, "high": high, "low_inclusive": lo_inc, "high_inclusive": hi_inc}
        },
    )
    assert run(rule)["state"] == expected


def test_nested_all_any():
    rule = synthetic(
        "synthetic-demo-lipid-pattern",
        condition={
            "all": [
                {
                    "any": [
                        {"compare": {"obs": "ldl", "op": "gt", "value": "999"}},
                        {
                            "all": [
                                {"compare": {"obs": "tg", "op": "ge", "value": "168"}},
                                {"compare": {"obs": "ldl", "op": "ge", "value": "100"}},
                            ]
                        },
                    ]
                },
                {"compare": {"obs": "ldl", "op": "lt", "value": "200"}},
            ]
        },
    )
    r = run(rule)
    assert r["state"] == "rule_matched" and r["conditions"]["type"] == "all"
    assert run(rule, [o for o in BASIC if o["test_id"] != "ldl_cholesterol"])["state"] == "insufficient_data"


def test_missing_optional_input_is_unknown_not_false():
    rule = synthetic("synthetic-demo-lipid-pattern")  # any(ldl >= 137, tg > 167); tg optional
    low_ldl = [obs("ldl_cholesterol", "100")]
    r = run(rule, low_ldl)
    assert r["state"] == "insufficient_data"  # tg could still make it true: never read as "not matched"
    assert any(m["ref"] == "tg" and m["reason"] == "missing" for m in r["missing_information"])
    assert run(rule, low_ldl + [obs("triglycerides", "100")])["state"] == "rule_not_matched"
    assert run(rule, [obs("ldl_cholesterol", "140")])["state"] == "rule_matched"  # true regardless of tg


def test_three_valued_policy():
    rule = synthetic(
        "synthetic-demo-lipid-pattern",
        missing_data={"policy": "three_valued"},
        condition={
            "all": [
                {"compare": {"obs": "ldl", "op": "ge", "value": "137"}},
                {"compare": {"obs": "tg", "op": "gt", "value": "167"}},
            ]
        },
    )
    assert run(rule, [obs("ldl_cholesterol", "100")])["state"] == "rule_not_matched"  # false regardless of tg
    assert run(rule, [obs("ldl_cholesterol", "140")])["state"] == "insufficient_data"


@pytest.mark.parametrize(
    "o,reason",
    [
        (obs("hdl_cholesterol", "1.1", "mmol/L"), "unit_incompatible"),  # no catalogue conversion applied here
        (obs("hdl_cholesterol", "40", "furlongs"), "unit_incompatible"),
        (obs("hdl_cholesterol", "20", comparator="<"), "censored_value"),
        (obs("hdl_cholesterol", "44", sample_date="2024-01-01"), "outside_recency_window"),
        (obs("hdl_cholesterol", "44", sample_date="2026-07-01"), "future_sample_date"),
        (obs("hdl_cholesterol", "44", sample_date=None), "missing_sample_date"),
        (obs("hdl_cholesterol", "positive"), "not_numeric"),
    ],
)
def test_unusable_inputs_give_insufficient_data(o, reason):
    r = run(synthetic("synthetic-demo-hdl-pattern"), [o])
    assert r["state"] == "insufficient_data"
    assert [m["reason"] for m in r["missing_information"]] == [reason]


def test_canonical_value_in_rule_unit_is_used():
    o = obs("hdl_cholesterol", "1.1", "mmol/L", canonical_value="42.5", canonical_unit="mg/dL")
    assert run(synthetic("synthetic-demo-hdl-pattern"), [o])["state"] == "rule_not_matched"


def test_conflicting_same_day_results():
    r = run(synthetic("synthetic-demo-hdl-pattern"), [obs("hdl_cholesterol", "44"), obs("hdl_cholesterol", "38")])
    assert r["state"] == "insufficient_data" and r["missing_information"][0]["reason"] == "conflicting_observations"
    same = run(
        synthetic("synthetic-demo-hdl-pattern"),
        [obs("hdl_cholesterol", "44"), {**obs("hdl_cholesterol", "44"), "observation_id": "dup"}],
    )
    assert same["state"] == "rule_not_matched"  # identical duplicates are not a conflict


def test_newest_result_used():
    r = run(
        synthetic("synthetic-demo-hdl-pattern"),
        [
            obs("hdl_cholesterol", "30", sample_date="2026-01-01"),
            obs("hdl_cholesterol", "44", sample_date="2026-05-01"),
        ],
    )
    assert r["state"] == "rule_not_matched" and r["supporting_observations"][0]["value_as_reported"] == "44"


def test_method_and_terminology_requirements():
    r = synthetic("synthetic-demo-hdl-pattern")
    r["observations"][0]["method"] = "synthetic method X"
    assert run(r)["missing_information"][0]["reason"] == "method_not_recorded"
    r = synthetic("synthetic-demo-hdl-pattern")
    r["observations"][0]["require_verified_terminology"] = True
    assert run(r)["missing_information"][0]["reason"] == "terminology_mapping_unverified"
    assert run(r, tv=True)["state"] == "rule_not_matched"
    r = synthetic("synthetic-demo-hdl-pattern")
    r["observations"][0]["loinc"] = "0000-0"
    assert run(r)["missing_information"][0]["reason"] == "terminology_mismatch"


def test_population():
    r = synthetic("synthetic-demo-hdl-pattern", population={"description": "Synthetic adults", "age_min_years": 18})
    assert run(r)["state"] == "insufficient_data" and run(r)["state_reason"] == "population_fact_unknown"
    assert run(r, pop={**POP, "age_years": 10})["state"] == "not_applicable"
    assert run(r, pop={**POP, "age_years": 30})["state"] == "rule_not_matched"
    preg = synthetic(
        "synthetic-demo-hdl-pattern", population={"description": "Synthetic non-pregnant", "pregnancy": "not_pregnant"}
    )
    assert run(preg, pop={**POP, "age_years": 30, "sex": "female"})["state"] == "insufficient_data"


def test_interpretation_condition():
    r = synthetic(
        "synthetic-demo-hdl-pattern", condition={"interpretation": {"obs": "hdl", "states": ["above_reference_range"]}}
    )
    above = obs("hdl_cholesterol", "44", interpretation={"result_state": "above_reference_range"})
    within = obs("hdl_cholesterol", "44", interpretation={"result_state": "within_reference_range"})
    unknown = obs("hdl_cholesterol", "44", interpretation={"result_state": "insufficient_information"})
    assert run(r, [above])["state"] == "rule_matched"
    assert run(r, [within])["state"] == "rule_not_matched"
    assert run(r, [unknown])["state"] == "insufficient_data"


def test_repeated_history_condition():
    r = synthetic(
        "synthetic-demo-hdl-pattern",
        condition={"repeated": {"obs": "hdl", "op": "lt", "value": "41.5", "min_count": 2, "within_days": 365}},
    )
    two = [
        obs("hdl_cholesterol", "40", sample_date="2026-01-01"),
        obs("hdl_cholesterol", "39", sample_date="2026-05-01"),
    ]
    assert run(r, two)["state"] == "rule_matched"
    assert run(r, two[:1])["state"] == "insufficient_data"  # not enough history is not a negative
    high = [
        obs("hdl_cholesterol", "50", sample_date="2026-01-01"),
        obs("hdl_cholesterol", "51", sample_date="2026-05-01"),
    ]
    assert run(r, high)["state"] == "rule_not_matched"


def test_deterministic_and_order_independent():
    for rule in synthetic_rules():
        a = run(rule)
        assert a == run(rule, list(reversed(copy.deepcopy(BASIC)))) == run(rule)


def test_no_probabilities_or_diagnosis_wording():
    import json
    import re

    text = json.dumps([run(r) for r in synthetic_rules()]).lower()
    assert "probability" not in text and "likelihood" not in text
    assert re.search(r"\bdiagnosed\b|\byou have (diabetes|dyslipidemia)", text) is None
