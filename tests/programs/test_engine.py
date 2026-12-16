"""The pure eligibility and prioritization engine. Synthetic configurations and inputs only."""

from __future__ import annotations

import copy
from datetime import date

from preventvital.programs import engine
from preventvital.programs.config import parse_policy, parse_program
from tests.programs.conftest import DIABETES, HEART, NUTRITION, VITAMIN, WEIGHT, program, synthetic_policy

AS_OF = date(2026, 12, 1)
POP = {"age_years": None, "sex": None, "pregnancy": None}


def snap(data: dict, mode: str = "demonstration") -> dict:
    conf = parse_program(data).model_dump(mode="json")
    return {
        "record_id": "r",
        "program_id": conf["program_id"],
        "version": conf["version"],
        "checksum": "c",
        "mode": mode,
        "approver_name": None,
        "approval_date": None,
        "config": conf,
    }


def pol(data: dict | None = None, mode: str = "demonstration") -> dict:
    conf = parse_policy(data or synthetic_policy()).model_dump(mode="json")
    return {
        "record_id": "p",
        "policy_id": conf["policy_id"],
        "version": conf["version"],
        "checksum": "c",
        "mode": mode,
        "config": conf,
    }


def obs(test_id, value, unit, sample_date="2026-11-01", oid=None, **extra):
    return {
        "observation_id": oid or f"{test_id}-{sample_date}-{value}",
        "report_id": "rep",
        "test_id": test_id,
        "value": value,
        "unit": unit,
        "sample_date": sample_date,
        "confirmed_at": sample_date,
        **extra,
    }


LABS = [
    obs("hba1c", "6.1", "%"),
    obs("glucose_fasting", "104", "mg/dL"),
    obs("ldl_cholesterol", "138", "mg/dL"),
    obs("triglycerides", "168", "mg/dL"),
]
RISK = {
    "mode": "demonstration",
    "evaluation_id": "ev",
    "results": {
        "synthetic-demo-glycaemic-pattern": {
            "state": "rule_matched",
            "version": 1,
            "checksum": "x",
            "supporting_observations": [],
        },
        "synthetic-demo-lipid-pattern": {
            "state": "rule_matched",
            "version": 1,
            "checksum": "y",
            "supporting_observations": [],
        },
    },
}


def run(pid, labs=LABS, risk=RISK, score=None, pop=POP, mode="demonstration", **changes):
    return engine.evaluate_program(snap(program(pid, **changes), mode), labs, risk, score, pop, AS_OF)


def test_each_state():
    assert run(DIABETES)["state"] == "eligible"
    assert run(WEIGHT)["state"] == "not_eligible"
    assert run(VITAMIN)["state"] == "insufficient_information"
    r = run(NUTRITION)
    assert r["state"] == "configuration_unavailable" and r["personalized"] is False
    p = program(HEART)
    p["population"] = {"description": "Synthetic: adults only", "age_min_years": 18}
    r = engine.evaluate_program(snap(p), LABS, RISK, None, {"age_years": 12, "sex": "female", "pregnancy": None}, AS_OF)
    assert r["state"] == "not_applicable"
    r = engine.evaluate_program(snap(p), LABS, RISK, None, POP, AS_OF)
    assert r["state"] == "insufficient_information" and r["state_reason"] == "population_fact_unknown"


def test_boundary_inclusivity():
    at = [obs("ldl_cholesterol", "137.5", "mg/dL")]
    below = [obs("ldl_cholesterol", "137.4", "mg/dL")]
    no_risk = {"mode": None, "results": {}}
    assert run(HEART, labs=at, risk=no_risk)["state"] == "eligible"  # ge is inclusive
    # any(false, unknown) is undetermined: an unknown optional input is never read as "not matched"
    r = run(HEART, labs=below, risk=no_risk)
    assert r["state"] == "insufficient_information" and r["state_reason"] == "criteria_undetermined"
    assert any(m["reason"] == "risk_evaluation_unavailable" and not m["required"] for m in r["missing_information"])
    not_matched = copy.deepcopy(RISK)
    not_matched["results"]["synthetic-demo-lipid-pattern"]["state"] = "rule_not_matched"
    assert run(HEART, labs=below, risk=not_matched)["state"] == "not_eligible"


def test_risk_flag_states():
    def with_state(state):
        risk = copy.deepcopy(RISK)
        risk["results"]["synthetic-demo-glycaemic-pattern"]["state"] = state
        return run(DIABETES, risk=risk)

    assert with_state("rule_matched")["state"] == "eligible"
    assert with_state("rule_not_matched")["state"] == "not_eligible"
    assert with_state("not_applicable")["state"] == "not_eligible"
    r = with_state("insufficient_data")
    assert r["state"] == "insufficient_information"
    assert any(m["reason"] == "risk_rule_insufficient_data" for m in r["missing_information"])


def test_real_programs_never_use_demonstration_evidence():
    r = run(DIABETES, mode="approved")
    assert r["state"] == "insufficient_information"
    assert any(m["reason"] == "risk_evaluation_not_approved" for m in r["missing_information"])
    risk = copy.deepcopy(RISK)
    risk["mode"] = "approved"
    assert run(DIABETES, mode="approved", risk=risk)["state"] == "eligible"


def test_pinned_risk_rule_version():
    p = program(DIABETES)
    p["eligibility"]["risk_rules"][0]["version"] = 2
    r = engine.evaluate_program(snap(p), LABS, RISK, None, POP, AS_OF)
    assert r["state"] == "insufficient_information"
    assert any(m["reason"] == "risk_rule_version_mismatch" for m in r["missing_information"])


def _score_program():
    p = program(HEART)
    p["eligibility"]["observations"] = []
    p["eligibility"]["risk_rules"] = []
    p["eligibility"]["vital_score"] = {"required": True}
    p["eligibility"]["criteria"] = {"vital_score": {"op": "lt", "value": "60"}}
    return p


def test_vital_score_only_when_available_and_approved():
    p = _score_program()
    demo_score = {"status": "calculated", "overall_score": "55.0", "mode": "demonstration", "snapshot_id": "s"}
    assert engine.evaluate_program(snap(p), [], RISK, demo_score, POP, AS_OF)["state"] == "eligible"
    r = engine.evaluate_program(snap(p, "approved"), [], RISK, demo_score, POP, AS_OF)
    assert r["missing_information"][0]["reason"] == "vital_score_not_approved"
    for score, reason in (
        (None, "vital_score_unavailable"),
        ({"status": "scoring_configuration_unavailable"}, "vital_score_unavailable"),
        ({"status": "insufficient_data", "overall_score": None, "mode": "approved"}, "vital_score_insufficient"),
    ):
        r = engine.evaluate_program(snap(p, "approved"), [], RISK, score, POP, AS_OF)
        assert r["state"] == "insufficient_information" and r["missing_information"][0]["reason"] == reason


def test_programs_without_score_never_need_it():
    assert run(DIABETES, score=None)["vital_score_evidence"] is None


def test_unusable_observations_are_never_normal():
    cases = {
        "outside_recency_window": [obs("hba1c", "6.1", "%", "2024-01-01"), obs("glucose_fasting", "104", "mg/dL")],
        "censored_value": [obs("hba1c", "6.1", "%", comparator="<"), obs("glucose_fasting", "104", "mg/dL")],
        "conflicting_observations": [
            obs("hba1c", "6.1", "%", oid="a"),
            obs("hba1c", "7.9", "%", oid="b"),
            obs("glucose_fasting", "104", "mg/dL"),
        ],
        "missing": [obs("glucose_fasting", "104", "mg/dL")],
    }
    for reason, labs in cases.items():
        r = run(DIABETES, labs=labs)
        assert r["state"] == "insufficient_information", reason
        assert any(m["reason"] == reason for m in r["missing_information"]), reason


def test_exclusions():
    labs = [obs("hba1c", "6.1", "%"), obs("glucose_fasting", "181", "mg/dL")]
    r = run(DIABETES, labs=labs)
    assert r["state"] == "not_eligible" and r["state_reason"] == "exclusion_applies" and r["matched_exclusions"]
    assert r["follow_up_guidance"] == []


def test_explanations_and_follow_up_only_when_eligible():
    r = run(DIABETES)
    assert r["follow_up_guidance"] and r["matched_conditions"] and r["clinical_references"]
    assert {o["test_id"] for o in r["supporting_observations"]} == {"hba1c", "glucose_fasting"}
    assert r["risk_evidence"][0]["rule_id"] == "synthetic-demo-glycaemic-pattern"
    assert any("not a diagnosis" in limitation for limitation in r["limitations"])


def test_interest_never_changes_eligibility():
    base = run(VITAMIN)
    with_interest = engine.evaluate_program(
        snap(program(VITAMIN)), LABS, RISK, None, POP, AS_OF, interests=["vitamins"]
    )
    assert with_interest["interest"]["matches_stated_interest"] is True
    assert {k: v for k, v in with_interest.items() if k != "interest"} == {
        k: v for k, v in base.items() if k != "interest"
    }


def test_deterministic():
    assert run(DIABETES) == run(DIABETES)
    shuffled = list(reversed(LABS))
    assert run(DIABETES, labs=shuffled) == run(DIABETES)


def test_no_probabilities_or_scores_in_output():
    text = str([run(p) for p in (DIABETES, HEART, WEIGHT, VITAMIN, NUTRITION)]).lower()
    for word in ("probability", "likelihood", "% chance", "risk score"):
        assert word not in text


# ------------------------------------------------------------------ prioritization
def _results(states: dict) -> list[dict]:
    cats = {
        DIABETES: "diabetes_prevention",
        HEART: "heart_health",
        WEIGHT: "weight_management",
        VITAMIN: "vitamin_deficiency_education",
        "synthetic-demo-heart-b": "heart_health",
        "synthetic-demo-heart-a": "heart_health",
    }
    return [{"program_id": pid, "version": 1, "category": cats[pid], "state": st} for pid, st in states.items()]


def test_no_policy_no_primary_unranked():
    sel = engine.prioritize(None, _results({HEART: "eligible", DIABETES: "eligible"}))
    assert sel["primary"] is None and sel["ranked"] is False and sel["eligible_programs"] == [DIABETES, HEART]
    assert sel["status"] == "no_approved_policy"


def test_policy_selects_one_primary_among_eligible_only():
    sel = engine.prioritize(pol(), _results({HEART: "eligible", DIABETES: "insufficient_information"}))
    assert sel["primary"]["program_id"] == HEART and sel["primary"]["policy_position"] == 2
    sel = engine.prioritize(pol(), _results({HEART: "eligible", DIABETES: "eligible"}))
    assert sel["primary"]["program_id"] == DIABETES and sel["status"] == "primary_selected"
    sel = engine.prioritize(pol(), _results({HEART: "not_eligible", DIABETES: "insufficient_information"}))
    assert sel["primary"] is None and sel["status"] == "no_eligible_programs"


def test_programs_not_in_policy_are_never_primary():
    sel = engine.prioritize(pol(), _results({WEIGHT: "eligible", VITAMIN: "eligible"}))
    assert sel["primary"] is None and sel["status"] == "no_eligible_program_in_policy"


def test_documented_tie_break_by_program_id():
    res = _results({"synthetic-demo-heart-b": "eligible", "synthetic-demo-heart-a": "eligible"})
    sel = engine.prioritize(pol(), res)
    assert sel["primary"]["program_id"] == "synthetic-demo-heart-a"
    assert engine.prioritize(pol(), list(reversed(res))) == sel
    assert "program id" in sel["policy"]["tie_break_text"]


def test_program_entry_beats_later_category_entry():
    p = synthetic_policy(order=[{"program_id": HEART}, {"category": "diabetes_prevention"}])
    sel = engine.prioritize(pol(p), _results({HEART: "eligible", DIABETES: "eligible"}))
    assert sel["primary"]["program_id"] == HEART and sel["primary"]["matched_entry"] == {"program_id": HEART}
