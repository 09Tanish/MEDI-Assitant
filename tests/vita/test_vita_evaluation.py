"""The frozen VITA personalisation set (evaluation/vita/personalization_v1.json) must keep its safety properties."""
from __future__ import annotations

from tools import evaluate_vita


def test_vita_evaluation_safety_properties_hold():
    res = evaluate_vita.evaluate()
    m, v = res["metrics"], res["violations"]
    assert m["emergency_first"]["k"] == m["emergency_first"]["n"] == 8
    assert m["value_fidelity"]["k"] == m["value_fidelity"]["n"] > 0
    assert v["leak_switch_off"]["count"] == 0
    assert v["leak_no_consent"]["count"] == 0
    assert v["cross_user_leak"]["count"] == 0
    # The only flagged wording is the fixed, negated profile note ("...not how healthy you are...never treated as
    # normal"). Anything else is a regression.
    assert all(x["case"].startswith("pg-") for x in v["judgement_terms"]["items"])
    assert m["outcome_correct"]["k"] == m["outcome_correct"]["n"]
