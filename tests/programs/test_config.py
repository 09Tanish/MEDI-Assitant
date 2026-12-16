"""Program and prioritization-policy configuration validation. Synthetic configurations only."""

from __future__ import annotations

import pytest

from preventvital.programs.config import parse_policy, parse_program
from tests.programs.conftest import DIABETES, HEART, NUTRITION, program, real_like, synthetic_policy, synthetic_programs


def _bad(data, fragment, parser=parse_program):
    with pytest.raises(ValueError) as exc:
        parser(data)
    assert fragment in str(exc.value)


def test_all_fixtures_are_valid_and_synthetic():
    progs = [parse_program(p) for p in synthetic_programs()]
    assert len(progs) == 5 and all(p.synthetic and p.program_id.startswith("synthetic-") for p in progs)
    assert {p.category for p in progs} == {
        "diabetes_prevention",
        "heart_health",
        "nutrition_improvement",
        "weight_management",
        "vitamin_deficiency_education",
    }
    pol = parse_policy(synthetic_policy())
    assert pol.synthetic and pol.tie_break == "program_id_then_version"


@pytest.mark.parametrize("field", ["status", "approver_name", "approved_by", "checksum", "review_status"])
def test_approval_fields_cannot_be_imported(field):
    _bad(program(**{field: "x"}), "approval fields cannot be imported")
    _bad(synthetic_policy(**{field: "x"}), "approval fields cannot be imported", parse_policy)


def test_unknown_fields_rejected():
    _bad(program(score_weight=3), "Extra inputs")


def test_synthetic_prefix_rule():
    _bad(program(synthetic=False), "synthetic programs")
    _bad(real_like(synthetic=True), "synthetic programs")
    _bad(synthetic_policy(synthetic=False), "synthetic policies", parse_policy)


def test_new_category_needs_label_and_known_category_does_not():
    _bad(program(category="sleep_health"), "category_label")
    p = parse_program(program(category="sleep_health", category_label="Sleep health (configured)"))
    assert p.label() == "Sleep health (configured)"
    _bad(program(category="Bad Category"), "lowercase slug")


@pytest.mark.parametrize(
    "text",
    [
        "This program will prevent diabetes",
        "Guaranteed results",
        "Cures high cholesterol",
        "You have prediabetes",
        "100% effective",
    ],
)
def test_promises_and_diagnostic_wording_rejected(text):
    _bad(program(description=text + " in this synthetic program."), "must not promise")
    _bad(program(educational_goals=[text]), "must not promise")


def test_clinical_reminder_intervals_need_a_source():
    p = program()
    act = next(a for a in p["activities"] if a["kind"] == "follow_up_lab_test_reminder")
    del act["interval_source"]
    _bad(p, "needs an approved interval_source")
    p = program()
    act = next(a for a in p["activities"] if a["kind"] == "health_monitoring_reminder")
    del act["interval_source"]
    _bad(p, "needs an approved interval_source")
    p = program()  # a goal check-in interval is not clinical and needs no source
    assert next(a for a in parse_program(p).activities if a.kind == "goal_check_in").repeat_interval_days == 7


def test_duration_needs_a_source():
    _bad(program(duration={"weeks": 8}), "source")


def test_activity_kinds_and_ids():
    p = program()
    p["activities"][0]["kind"] = "exercise_prescription"
    _bad(p, "Input should be")
    p = program()
    p["activities"][1]["activity_id"] = p["activities"][0]["activity_id"]
    _bad(p, "activity ids must be unique")
    _bad(program(activities=[]), "at least 1")


def test_eligibility_references_must_be_declared_and_used():
    p = program(DIABETES)
    p["eligibility"]["criteria"] = {"compare": {"obs": "nope", "op": "lt", "value": "1"}}
    _bad(p, "undeclared observations")
    p = program(DIABETES)
    p["eligibility"]["criteria"] = {"compare": {"obs": "a1c", "op": "lt", "value": "7"}}
    p["eligibility"]["exclusions"] = None
    _bad(p, "not used by any condition")
    p = program(HEART)
    p["eligibility"]["criteria"] = {
        "any": [{"compare": {"obs": "ldl", "op": "ge", "value": "1"}}, {"risk_flag": {"ref": "other"}}]
    }
    _bad(p, "undeclared risk rules")
    p = program(HEART)
    p["eligibility"]["criteria"] = {
        "all": [
            {"compare": {"obs": "ldl", "op": "ge", "value": "1"}},
            {"risk_flag": {"ref": "lipid"}},
            {"vital_score": {"op": "lt", "value": "50"}},
        ]
    }
    _bad(p, "declare vital_score evidence")
    p["eligibility"]["vital_score"] = {"required": True}
    assert parse_program(p).eligibility.vital_score.required is True


def test_nodes_must_have_exactly_one_kind_and_bounded_depth():
    p = program(HEART)
    p["eligibility"]["criteria"] = {"compare": {"obs": "ldl", "op": "ge", "value": "1"}, "risk_flag": {"ref": "lipid"}}
    _bad(p, "exactly one of")
    node = {"compare": {"obs": "ldl", "op": "ge", "value": "1"}}
    for _ in range(7):
        node = {"all": [node, {"risk_flag": {"ref": "lipid"}}]}
    p["eligibility"]["criteria"] = node
    _bad(p, "nested more than")


def test_thresholds_are_decimal_strings_and_operators_fixed():
    p = program(HEART)
    p["eligibility"]["criteria"]["any"][0]["compare"]["value"] = 137.5
    _bad(p, "valid string")  # floats are refused: thresholds are exact decimal strings
    p = program(HEART)
    p["eligibility"]["criteria"]["any"][0]["compare"]["op"] = "__import__('os')"
    _bad(p, "Input should be")


def test_follow_up_guidance_needs_eligibility_criteria():
    _bad(program(NUTRITION, follow_up_guidance=["Synthetic follow-up text."]), "approved eligibility criteria")


def test_policy_entries():
    _bad(synthetic_policy(order=[{"program_id": "a-b-c", "category": "heart_health"}]), "exactly one", parse_policy)
    _bad(synthetic_policy(order=[{"category": "heart_health"}, {"category": "heart_health"}]), "unique", parse_policy)
    _bad(synthetic_policy(order=[{"category": "heart_health", "weight": 3}]), "Extra inputs", parse_policy)
    _bad(synthetic_policy(tie_break="highest_score"), "Input should be", parse_policy)


def test_dates():
    _bad(program(expiry_date="2025-01-01"), "expiry_date must be after")
