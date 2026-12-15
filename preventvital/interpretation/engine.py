"""
The deterministic interpretation engine: a pure function of
(confirmed observation snapshot, approved rule snapshots, population facts).

Two separate questions are answered and never merged:
  1. reference_comparison: where the value lies relative to the interval the
     LABORATORY printed. This is arithmetic, not a clinical interpretation.
  2. clinical_rules: what APPROVED clinical rules (borderline, critical value)
     say. Without an approved, applicable rule the answer is an explicit
     "clinical configuration unavailable", never a guess.

`result_state` reports the most specific of the two, with `basis` naming which.
The same inputs always give the same output (ENGINE_VERSION is recorded).
"""

from __future__ import annotations

import re
from decimal import Decimal

from ..labs.catalogue import get_catalogue
from .ranges import Interval, compare, numeric_value, parse_reference, qualitative_value, value_interval

ENGINE_VERSION = "lab-interp-1.0.0"

WITHIN, ABOVE, BELOW = "within_reference_range", "above_reference_range", "below_reference_range"
OUTSIDE = "outside_reference_range"  # qualitative result differs from the printed expected result
BORDERLINE, CRITICAL = "borderline", "critical"
UNKNOWN, INSUFFICIENT = "unknown", "insufficient_information"
RESULT_STATES = (WITHIN, ABOVE, BELOW, OUTSIDE, BORDERLINE, CRITICAL, UNKNOWN, INSUFFICIENT)
CONFIG_UNAVAILABLE = "clinical_configuration_unavailable"

LIMITATIONS = {
    "reference_range_is_not_a_diagnosis": (
        "This compares your value with the range printed by the laboratory. A value inside that range does "
        "not mean you are healthy, and a value outside it is not a diagnosis. Discuss results with a doctor."
    ),
    "range_unit_assumed_from_row": (
        "The printed range does not state a unit; it is assumed to use the result's unit printed on the same line."
    ),
    "reference_range_missing": ("No reference range was printed or confirmed for this result."),
    "reference_range_context_specific": (
        "The printed range depends on sex, age, pregnancy, method, fasting state or risk category. Choosing "
        "the right one needs an approved clinical rule, so no comparison was made."
    ),
    "reference_range_ambiguous": ("The printed range could not be read reliably, so no comparison was made."),
    "reference_range_unit_mismatch": (
        "The printed range uses a different unit from the result. Values in different units are never compared."
    ),
    "result_unit_missing": ("The result has no unit, so it cannot be compared safely."),
    "censored_value_straddles_limit": (
        "The result is printed as a limit (for example '<0.5') that falls on both sides of the reference limit."
    ),
    "qualitative_comparison_unsupported": ("This qualitative result or range is not one the system can compare."),
    "numeric_qualitative_mismatch": ("The result and its range are not the same kind (number versus word)."),
    "test_not_identified": (
        "This result is not matched to a catalogue test, so no clinical rules or trends apply to it."
    ),
    "critical_screening_unavailable": (
        "Automated critical-value screening is NOT available for this test: no approved critical-value rule "
        "exists. This result has not been safety-screened by this software."
    ),
    "critical_rule_no_match": (
        "An approved critical-value rule was checked and did not match. This is not a safety clearance; "
        "follow the laboratory's and your doctor's advice."
    ),
    "borderline_rules_unavailable": ("No approved rule exists for borderline interpretation of this test."),
    "rule_population_unknown": (
        "An approved rule applies only to a specific population (sex, age or pregnancy status) that is not "
        "known for you, so it was not applied."
    ),
    "rule_population_not_applicable": ("Approved rules exist but none applies to your recorded age or sex."),
    "rule_method_unknown": ("An approved rule is limited to a laboratory method that is not recorded for this result."),
    "rule_unit_incompatible": (
        "An approved rule uses a unit this result cannot be converted to, so it was not applied."
    ),
    "lab_printed_critical_flag": (
        "The laboratory marked this result as critical. Contact your doctor or the laboratory promptly; if "
        "you feel unwell, call 112."
    ),
}

_PRINTED_CRITICAL = re.compile(r"\b(crit\w*|panic|alert)\b|^\s*(hh|ll)\s*$|!!", re.I)


def _population_check(pop_rule: dict, population: dict) -> str | None:
    """None if applicable; else a limitation code."""
    sex, age = population.get("sex"), population.get("age_years")
    if pop_rule.get("pregnancy", "any") != "any":
        return "rule_population_unknown"  # pregnancy status is never recorded in this phase
    if pop_rule.get("sex", "any") != "any":
        if sex not in ("male", "female"):
            return "rule_population_unknown"
        if sex != pop_rule["sex"]:
            return "rule_population_not_applicable"
    lo, hi = pop_rule.get("age_min_years"), pop_rule.get("age_max_years")
    if lo is not None or hi is not None:
        if not isinstance(age, int):
            return "rule_population_unknown"
        if (lo is not None and age < lo) or (hi is not None and age > hi):
            return "rule_population_not_applicable"
    return None


def _rule_value(obs: dict, unit: str) -> tuple[str | None, str | None]:
    """The observation's value expressed in the rule's unit, or (None, reason)."""
    cat = get_catalogue()
    if obs.get("unit") and cat.resolve_unit(obs["unit"]) == unit and numeric_value(obs.get("value")):
        return obs["value"], None
    if obs.get("canonical_unit") == unit and numeric_value(obs.get("canonical_value")):
        return obs["canonical_value"], None
    return None, "rule_unit_incompatible"


def _apply_rule(rule: dict, obs: dict, population: dict) -> dict:
    conf = rule["config"]
    out = {
        "rule_id": rule["rule_id"],
        "version": rule["version"],
        "kind": rule["kind"],
        "checksum": rule["checksum"],
        "approver_name": rule["approver_name"],
        "approval_date": rule["approval_date"],
        "effective_date": conf["effective_date"],
        "population": conf["population"]["description"],
        "source_references": conf["source_references"],
        "limitations": conf["limitations"],
        "outcome": "no_match",
        "label": None,
        "reason": None,
    }
    reason = _population_check(conf["population"], population)
    if reason is None and conf.get("method"):
        reason = "rule_method_unknown"
    value = None
    if reason is None:
        value, reason = _rule_value(obs, conf["unit"])
    if reason:
        out["outcome"] = "not_applied"
        out["reason"] = reason
        return out
    v = value_interval(value, obs.get("comparator"))
    out["value_used"], out["unit_used"] = value, conf["unit"]
    if rule["kind"] == "critical_value":
        bands = []
        if conf.get("critical_low") is not None:
            bands.append(
                (
                    "critical low",
                    Interval(None, Decimal(conf["critical_low"]), True, conf.get("critical_low_inclusive", True)),
                )
            )
        if conf.get("critical_high") is not None:
            bands.append(
                (
                    "critical high",
                    Interval(Decimal(conf["critical_high"]), None, conf.get("critical_high_inclusive", True), True),
                )
            )
    else:
        bands = [
            (
                b["label"],
                Interval(
                    None if b.get("low") is None else Decimal(b["low"]),
                    None if b.get("high") is None else Decimal(b["high"]),
                    b.get("low_inclusive", True),
                    b.get("high_inclusive", False),
                ),
            )
            for b in conf["bands"]
        ]
    for label, band in bands:
        rel = compare(v, band)
        if rel == "within":
            out["outcome"], out["label"] = "match", label
            return out
        if rel == "straddles":
            out["outcome"], out["reason"] = "indeterminate", "censored_value_straddles_limit"
    return out


def _reference_comparison(obs: dict) -> dict:
    value, unit = obs.get("value"), obs.get("unit")
    parsed = parse_reference(obs.get("reference_range_text"), unit)
    res = {
        "basis": "reported_reference_range",
        "range_text": obs.get("reference_range_text"),
        "range_used": None,
        "value_used": value,
        "comparator": obs.get("comparator"),
        "unit": unit,
        "state": UNKNOWN,
        "reason": None,
        "explanation": "Arithmetic comparison with the interval printed by the laboratory. "
        "It is not a clinical interpretation.",
    }
    is_num = numeric_value(value)
    if parsed.status == "missing":
        res.update(state=INSUFFICIENT, reason="reference_range_missing")
        return res
    if parsed.status == "qualitative":
        mine = qualitative_value(value)
        if is_num:
            res["reason"] = "numeric_qualitative_mismatch"
        elif mine is None:
            res["reason"] = "qualitative_comparison_unsupported"
        else:
            res.update(
                state=WITHIN if mine == parsed.qualitative else OUTSIDE, range_used={"qualitative": parsed.qualitative}
            )
        return res
    if parsed.status in ("context_specific", "ambiguous", "unit_mismatch"):
        res["reason"] = {
            "context_specific": "reference_range_context_specific",
            "ambiguous": "reference_range_ambiguous",
            "unit_mismatch": "reference_range_unit_mismatch",
        }[parsed.status]
        return res
    if not is_num:
        res["reason"] = "numeric_qualitative_mismatch"
        return res
    if not unit:
        res.update(state=INSUFFICIENT, reason="result_unit_missing")
        return res
    res["range_used"] = parsed.interval.to_json()
    res["range_unit"] = parsed.unit_in_text or unit
    res["range_unit_assumed"] = parsed.unit_in_text is None
    rel = compare(value_interval(value, obs.get("comparator")), parsed.interval)
    if rel == "straddles":
        res["reason"] = "censored_value_straddles_limit"
    else:
        res["state"] = {"within": WITHIN, "below": BELOW, "above": ABOVE}[rel]
    return res


def interpret(obs: dict, rules: list[dict], population: dict) -> dict:
    """Pure and deterministic. `obs` is a confirmed observation snapshot; `rules` are approved rule snapshots."""
    limitations: list[str] = []
    ref = _reference_comparison(obs)
    if ref["reason"]:
        limitations.append(ref["reason"])
    if ref.get("range_unit_assumed"):
        limitations.append("range_unit_assumed_from_row")
    known_test = bool(obs.get("test_id")) and obs["test_id"] in get_catalogue().tests
    if not known_test:
        limitations.append("test_not_identified")

    applied = [_apply_rule(r, obs, population) for r in rules] if known_test else []
    crit = [a for a in applied if a["kind"] == "critical_value"]
    border = [a for a in applied if a["kind"] == "borderline"]
    for a in applied:
        if a["reason"] and a["reason"] not in limitations:
            limitations.append(a["reason"])

    def summary(items: list[dict]) -> str:
        if not items:
            return CONFIG_UNAVAILABLE
        if any(a["outcome"] == "match" for a in items):
            return "matched"
        if any(a["outcome"] == "indeterminate" for a in items):
            return INSUFFICIENT
        if all(a["outcome"] == "not_applied" for a in items):
            return (
                "not_applicable"
                if all(a["reason"] == "rule_population_not_applicable" for a in items)
                else INSUFFICIENT
            )
        return "no_match"

    crit_status, border_status = summary(crit), summary(border)
    if crit_status == CONFIG_UNAVAILABLE:
        limitations.append("critical_screening_unavailable")
    elif crit_status == "no_match":
        limitations.append("critical_rule_no_match")
    if border_status == CONFIG_UNAVAILABLE:
        limitations.append("borderline_rules_unavailable")

    flag_text = obs.get("printed_flag_text")
    printed_critical = bool(flag_text and _PRINTED_CRITICAL.search(flag_text))
    if printed_critical:
        limitations.append("lab_printed_critical_flag")

    if crit_status == "matched":
        state, basis = CRITICAL, "approved_clinical_rule"
    elif border_status == "matched":
        state, basis = BORDERLINE, "approved_clinical_rule"
    else:
        state, basis = ref["state"], "reported_reference_range"
    if ref["state"] in (WITHIN, ABOVE, BELOW, OUTSIDE):
        limitations.insert(0, "reference_range_is_not_a_diagnosis")

    critical_messages = {
        CONFIG_UNAVAILABLE: LIMITATIONS["critical_screening_unavailable"],
        "no_match": LIMITATIONS["critical_rule_no_match"],
        "matched": "An approved critical-value rule matched this result. Contact your doctor or the laboratory "
        "promptly; if you feel unwell, call 112.",
        INSUFFICIENT: "Approved critical-value rules exist but could not be applied reliably to this result.",
        "not_applicable": "Approved critical-value rules exist, but none applies to your recorded age or sex.",
    }
    return {
        "engine_version": ENGINE_VERSION,
        "result_state": state,
        "basis": basis,
        "reference_comparison": ref,
        "clinical_rules": {
            "critical_value": {"status": crit_status, "message": critical_messages[crit_status]},
            "borderline": {"status": border_status},
            "rules": applied,
        },
        "lab_printed_flag": {"flag": obs.get("printed_flag"), "text": flag_text, "printed_critical": printed_critical},
        "limitations": [{"code": c, "text": LIMITATIONS[c]} for c in dict.fromkeys(limitations)],
    }
