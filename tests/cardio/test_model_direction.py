"""AUD-04-003: where the published equations give a lower risk for a worse value, and that each model card says so.

The numbers are those of docs/audit/scripts/calculators.py. A change of them means that a formula or a coefficient changed."""
from __future__ import annotations

from collections import Counter
from itertools import product

import pytest

from preventvital.cardio import equations as E
from preventvital.cardio import globorisk as G
from preventvital.cardio import registry

YES_NO = [False, True]
PCE = {"age": [40, 50, 60, 70, 79], "total_cholesterol_mg_dl": [140, 200, 260], "hdl_mg_dl": [30, 50, 80],
       "sbp_mmhg": [110, 140, 170], "bp_treated": YES_NO, "smoker": YES_NO, "diabetes": YES_NO}
FRAMINGHAM = {"age": [30, 50, 70], "bmi": [18, 25, 35], "sbp_mmhg": [110, 140, 170], "bp_treated": YES_NO, "smoker": YES_NO,
              "diabetes": YES_NO}
OFFICE = {"age": [40, 55, 70, 80], "sbp_mmhg": [110, 140, 170], "bmi": [18, 25, 35], "smoker": YES_NO}
LAB = {"age": [40, 55, 70, 80], "sbp_mmhg": [110, 140, 170], "total_cholesterol_mmol_l": [3.5, 5, 7], "diabetes": YES_NO,
       "smoker": YES_NO}


def lower_than_expected(fn, grid: dict) -> tuple[int, Counter]:
    """Comparisons made, and those in which more of a risk factor (or less HDL) gave a lower risk: (factor, smoker) -> count."""
    keys, compared, found = list(grid), 0, Counter()
    for values in product(*grid.values()):
        base = dict(zip(keys, values, strict=True))
        for k in keys:
            later = grid[k][grid[k].index(base[k]) + 1:]
            if k == "bp_treated" or not later:
                continue
            compared += 1
            change = fn(**{**base, k: later[0]}).risk - fn(**base).risk
            if (-change if k == "hdl_mg_dl" else change) < -1e-9:
                found[k, base["smoker"]] += 1
    return compared, found


def card(model_id: str) -> str:
    return " ".join(registry.models()[model_id]["limitations"])


def test_2013_equations_and_their_card():
    each = {g: lower_than_expected(lambda g=g, **k: E.pce_2013(group=g, **k), PCE) for g in E.PCE_GROUPS}
    assert {g: sum(f.values()) for g, (_n, f) in each.items()} == {
        "white_female": 312, "african_american_female": 336, "white_male": 108, "african_american_male": 0}
    total = sum((f for _n, f in each.values()), Counter())
    assert {k: sum(v for (x, _s), v in total.items() if x == k) for k, _smoker in total} == {
        "hdl_mg_dl": 432, "total_cholesterol_mg_dl": 144, "smoker": 108, "age": 72}      # never pressure or diabetes
    n, bad = sum(n for n, _f in each.values()), sum(sum(f.values()) for _n, f in each.values())
    assert f"{bad} of {n:,} comparisons" in card("pce_2013")


@pytest.mark.parametrize(("version", "grid", "expected"), [("office", OFFICE, {"male": 15, "female": 0}), ("lab", LAB, {"male": 40, "female": 6})])
def test_globorisk_india_and_its_card(version, grid, expected):
    each = {s: lower_than_expected(lambda s=s, **k: G.india(version=version, sex=s, **k), grid) for s in expected}
    assert {s: sum(f.values()) for s, (_n, f) in each.items()} == expected
    assert {k for _n, f in each.values() for k, _smoker in f} == {"age", "smoker"}       # never pressure, weight, cholesterol or diabetes
    n = sum(n for n, _f in each.values())
    assert f"{sum(expected.values())} of {n} comparisons" in card(f"globorisk_{version}_india")


def test_framingham_keeps_the_expected_direction():
    for sex in ("male", "female"):
        n, found = lower_than_expected(lambda s=sex, **k: E.framingham_bmi_2008(sex=s, **k), FRAMINGHAM)
        assert n and not found


def test_every_card_with_the_limit_forbids_a_what_if_comparison():
    for m in ("pce_2013", "globorisk_office_india", "globorisk_lab_india"):
        assert "No comparison of the kind 'your risk if you stopped smoking' may be offered" in card(m)
        assert not registry.models()[m]["personal_use_permitted"]
