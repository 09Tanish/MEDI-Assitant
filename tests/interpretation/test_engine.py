"""The deterministic engine on its own: ranges, units, rules and limitations. Synthetic values only."""
from __future__ import annotations

import copy

import pytest

from preventvital.clinical.schema import parse_config
from preventvital.interpretation import engine
from preventvital.interpretation.ranges import parse_reference
from tests.interpretation.conftest import SYNTHETIC_BORDERLINE, SYNTHETIC_CRITICAL

NO_POP = {"age_years": None, "sex": None, "pregnancy": None}


def obs(value="90", range_text="70 - 100", unit="mg/dL", comparator=None, test_id="glucose_fasting", **extra):
    out = {"test_id": test_id, "test_name": "Synthetic", "value": value, "comparator": comparator, "unit": unit,
           "reference_range_text": range_text, "printed_flag": None, "printed_flag_text": None,
           "canonical_value": value, "canonical_unit": unit if test_id else None, "sample_date": "2026-03-12"}
    out.update(extra)
    return out


def state(o, rules=(), pop=NO_POP):
    return engine.interpret(o, list(rules), pop)


def codes(result):
    return [lim["code"] for lim in result["limitations"]]


def snap(config: dict, version: int = 1) -> dict:
    conf = parse_config(copy.deepcopy(config))
    return {"record_id": "r", "rule_id": conf.rule_id, "version": version, "kind": conf.kind, "checksum": "c",
            "approver_name": "Synthetic Reviewer", "approval_date": "2026-01-02T00:00:00+00:00",
            "config": conf.model_dump(mode="json")}


@pytest.mark.parametrize("value,range_text,expected", [
    ("70", "70 - 100", "within_reference_range"),        # closed interval: both ends inclusive
    ("100", "70 - 100", "within_reference_range"),
    ("100.01", "70 - 100", "above_reference_range"),
    ("69.99", "70 - 100", "below_reference_range"),
    ("4.05", "4.0 - 5.6", "within_reference_range"),     # decimals
    ("199", "< 200", "within_reference_range"),
    ("200", "< 200", "above_reference_range"),           # '<' is exclusive
    ("200", "<= 200", "within_reference_range"),         # '<=' is inclusive
    ("40", "> 40", "below_reference_range"),             # '>' is exclusive
    ("40", ">= 40", "within_reference_range"),
    ("41", "> 40", "within_reference_range"),
    ("90", "70-100 mg/dL", "within_reference_range"),    # unit printed in the range and equal to the value's
])
def test_reference_range_boundaries(value, range_text, expected):
    assert state(obs(value, range_text))["result_state"] == expected


def test_comparison_is_labelled_arithmetic_not_health():
    r = state(obs("90", "70 - 100"))
    assert r["basis"] == "reported_reference_range"
    assert "not a clinical interpretation" in r["reference_comparison"]["explanation"]
    assert codes(r)[0] == "reference_range_is_not_a_diagnosis"
    text = " ".join(lim["text"] for lim in r["limitations"]).lower()
    assert "does not mean you are healthy" in text and "not a diagnosis" in text
    assert r["reference_comparison"]["value_used"] == "90" and r["reference_comparison"]["unit"] == "mg/dL"


@pytest.mark.parametrize("range_text,reason,expected", [
    (None, "reference_range_missing", "insufficient_information"),
    ("", "reference_range_missing", "insufficient_information"),
    ("3.9 - 5.5 mmol/L", "reference_range_unit_mismatch", "unknown"),            # never compare units
    ("Male: 13 - 17 Female: 12 - 15", "reference_range_context_specific", "unknown"),
    ("Desirable < 200", "reference_range_context_specific", "unknown"),
    ("Fasting 70 - 100", "reference_range_context_specific", "unknown"),
    ("70 - 100 / 110", "reference_range_ambiguous", "unknown"),
    ("see note", "reference_range_ambiguous", "unknown"),
])
def test_missing_ambiguous_and_context_specific_ranges(range_text, reason, expected):
    r = state(obs("90", range_text))
    assert r["result_state"] == expected
    assert r["reference_comparison"]["reason"] == reason and reason in codes(r)
    assert r["reference_comparison"]["range_used"] is None


def test_missing_result_unit_is_insufficient():
    r = state(obs("90", "70 - 100", unit=None))
    assert r["result_state"] == "insufficient_information" and "result_unit_missing" in codes(r)


def test_censored_values():
    assert state(obs("0.4", "0.5 - 1.0", comparator="<"))["result_state"] == "below_reference_range"
    r = state(obs("0.7", "0.5 - 1.0", comparator="<"))      # could be inside or below
    assert r["result_state"] == "unknown" and "censored_value_straddles_limit" in codes(r)
    assert state(obs("1000", "< 200", comparator=">"))["result_state"] == "above_reference_range"


def test_qualitative_results():
    assert state(obs("Negative", "Negative", unit=None))["result_state"] == "within_reference_range"
    assert state(obs("Positive", "Negative", unit=None))["result_state"] == "outside_reference_range"
    assert state(obs("Trace", "Negative", unit=None))["result_state"] == "unknown"
    assert state(obs("90", "Negative"))["reference_comparison"]["reason"] == "numeric_qualitative_mismatch"
    assert parse_reference("Nil", None).qualitative == "negative"


def test_original_value_and_unit_are_preserved():
    o = obs("5.8", "4 - 6", unit="mmol/L", canonical_value="104.5", canonical_unit="mg/dL")
    r = state(o)
    assert r["reference_comparison"]["value_used"] == "5.8" and r["reference_comparison"]["unit"] == "mmol/L"
    assert o["value"] == "5.8"                                    # input untouched


def test_unknown_test_id_gets_no_rules_but_still_a_comparison():
    r = state(obs("85", "30 - 400", unit="ng/mL", test_id=None), [snap(SYNTHETIC_CRITICAL)])
    assert r["result_state"] == "within_reference_range"
    assert "test_not_identified" in codes(r) and r["clinical_rules"]["rules"] == []


def test_critical_screening_unavailable_without_approved_rules():
    r = state(obs("900", "70 - 100"))
    crit = r["clinical_rules"]["critical_value"]
    assert crit["status"] == "clinical_configuration_unavailable"
    assert "has not been safety-screened" in crit["message"] and r["result_state"] == "above_reference_range"
    assert "critical_screening_unavailable" in codes(r) and "borderline_rules_unavailable" in codes(r)


def test_lab_printed_critical_flag_is_preserved_without_rules():
    r = state(obs("900", "70 - 100", printed_flag="high", printed_flag_text="HH"))
    assert r["lab_printed_flag"] == {"flag": "high", "text": "HH", "printed_critical": True}
    assert "lab_printed_critical_flag" in codes(r)
    assert r["result_state"] == "above_reference_range"           # the engine does not invent "critical"
    assert state(obs("101", "70 - 100", printed_flag_text="H"))["lab_printed_flag"]["printed_critical"] is False


def test_approved_critical_rule_framework():
    rule = snap(SYNTHETIC_CRITICAL)                                  # synthetic: >= 103 mg/dL
    hit = state(obs("103", "70 - 100"), [rule])
    assert hit["result_state"] == "critical" and hit["basis"] == "approved_clinical_rule"
    assert hit["clinical_rules"]["rules"][0]["label"] == "critical high"
    assert hit["reference_comparison"]["state"] == "above_reference_range"    # kept separately
    miss = state(obs("102", "70 - 100"), [rule])
    assert miss["result_state"] == "above_reference_range"
    assert miss["clinical_rules"]["critical_value"]["status"] == "no_match"
    assert "not a safety clearance" in miss["clinical_rules"]["critical_value"]["message"]
    # Exclusive bound
    excl = snap({**SYNTHETIC_CRITICAL, "critical_high_inclusive": False})
    assert state(obs("103", "70 - 100"), [excl])["result_state"] == "above_reference_range"


def test_rule_uses_canonical_value_or_refuses_incompatible_units():
    rule = snap(SYNTHETIC_CRITICAL)
    o = obs("6.0", "3.9 - 5.5", unit="mmol/L", canonical_value="108.1", canonical_unit="mg/dL")
    r = state(o, [rule])
    assert r["result_state"] == "critical" and r["clinical_rules"]["rules"][0]["value_used"] == "108.1"
    r = state(obs("6.0", "3.9 - 5.5", unit="mmol/L", canonical_value=None, canonical_unit=None), [rule])
    assert r["clinical_rules"]["rules"][0]["reason"] == "rule_unit_incompatible"
    assert r["clinical_rules"]["critical_value"]["status"] == "insufficient_information"


def test_borderline_needs_known_population():
    rule = snap(SYNTHETIC_BORDERLINE)                                # synthetic band 6.0 <= x < 6.5, age >= 18
    o = obs("6.1", "4.0 - 5.6", unit="%", test_id="hba1c")
    unknown = state(o, [rule], NO_POP)
    assert unknown["result_state"] == "above_reference_range" and "rule_population_unknown" in codes(unknown)
    adult = state(o, [rule], {"age_years": 40, "sex": None, "pregnancy": None})
    assert adult["result_state"] == "borderline" and adult["clinical_rules"]["borderline"]["status"] == "matched"
    child = state(o, [rule], {"age_years": 12, "sex": None, "pregnancy": None})
    assert child["result_state"] == "above_reference_range"
    assert child["clinical_rules"]["borderline"]["status"] == "not_applicable"
    assert state(obs("6.5", "4.0 - 5.6", unit="%", test_id="hba1c"), [rule],
                 {"age_years": 40, "sex": None, "pregnancy": None})["result_state"] == "above_reference_range"


def test_pregnancy_sex_and_method_specific_rules_are_never_guessed():
    preg = snap({**SYNTHETIC_CRITICAL, "rule_id": "synthetic-test-preg",
                 "population": {"description": "Synthetic pregnant population", "pregnancy": "pregnant_only"}})
    r = state(obs("200", "70 - 100"), [preg], {"age_years": 30, "sex": "female", "pregnancy": None})
    assert r["result_state"] == "above_reference_range" and "rule_population_unknown" in codes(r)
    sex = snap({**SYNTHETIC_CRITICAL, "rule_id": "synthetic-test-sex",
                "population": {"description": "Synthetic males", "sex": "male"}})
    assert "rule_population_unknown" in codes(state(obs("200", "70 - 100"), [sex], NO_POP))
    method = snap({**SYNTHETIC_CRITICAL, "rule_id": "synthetic-test-method", "method": "synthetic assay"})
    assert "rule_method_unknown" in codes(state(obs("200", "70 - 100"), [method], NO_POP))


def test_engine_is_deterministic():
    o, rules = obs("103", "70 - 100"), [snap(SYNTHETIC_CRITICAL)]
    assert state(o, rules) == state(copy.deepcopy(o), copy.deepcopy(rules))
    assert state(o, rules)["engine_version"] == engine.ENGINE_VERSION


def test_states_are_closed_set():
    for value, rng in [("90", "70 - 100"), ("90", None), ("90", "see note"), ("Positive", "Negative")]:
        assert state(obs(value, rng))["result_state"] in engine.RESULT_STATES
