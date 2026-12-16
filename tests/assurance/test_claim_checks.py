"""Semantic claim verification (Phase 9B). Passages are SYNTHETIC test text, not guideline quotations."""

from __future__ import annotations

import pytest

from preventvital.knowledge.answer import split_sentences
from preventvital.knowledge.claim_checks import semantic_problem
from tools import evaluate_claim_verification as ev


@pytest.mark.parametrize("src,claim,code", [
    ("Exercise lowers blood pressure.", "Exercise raises blood pressure.", "direction_mismatch"),
    ("Higher fibre intake was associated with lower mortality.", "Higher fibre intake was associated with higher "
     "mortality.", "direction_mismatch"),
    ("Rates were higher with placebo than with the drug.", "Rates were higher with the drug than with placebo.",
     "comparator_mismatch"),
    ("Aspirin is not recommended for adults without heart disease.", "Aspirin is recommended for adults without "
     "heart disease.", "negation_count_mismatch"),
    ("In adults with diabetes, the drug reduced admissions.", "The drug reduced admissions.",
     "population_qualifier_dropped"),
    ("Poor sleep was associated with obesity.", "Poor sleep causes obesity.", "causal_overstatement"),
    ("Potassium may lower blood pressure.", "Potassium lowers blood pressure.", "hedge_removed"),
    ("Statins reduce cardiovascular risk.", "Statins always prevent heart attacks.", "unsupported_certainty"),
    ("The model estimates 10-year risk.", "The model estimates lifetime risk.", "unsupported_time_horizon"),
    ("Cholesterol was measured in mmol/L.", "Cholesterol was measured in mg/dL.", "unsupported_unit"),
    ("Sunscreen reduces the risk of skin cancer.", "Sunscreen reduces the risk of heart disease.",
     "unsupported_condition"),
])
def test_each_check_rejects_its_misstatement(src, claim, code):
    assert semantic_problem(claim, src, split_sentences) == code


@pytest.mark.parametrize("src,claim", [
    ("Regular physical activity lowers blood pressure in adults with hypertension.",
     "Regular physical activity lowers blood pressure in adults with hypertension."),
    ("Reducing sodium intake lowers blood pressure.", "Reducing sodium intake lowers blood pressure."),
    ("Smoking is associated with heart disease.", "Smoking is associated with heart disease."),
])
def test_faithful_claims_pass(src, claim):
    assert semantic_problem(claim, src, split_sentences) is None


def test_frozen_sets_are_intact_and_results_do_not_regress():
    dev = ev.evaluate(ev.load("adversarial_dev_v1"))
    hold = ev.evaluate(ev.load("adversarial_holdout_v1"))
    assert dev["false_rejection_rate"]["k"] == 0 and hold["false_rejection_rate"]["k"] == 0
    assert dev["detection_rate"]["k"] == dev["detection_rate"]["n"]
    assert hold["detection_rate"]["k"] >= 20  # measured 20/21 at the end of Phase 9B; one documented miss


def test_verify_sentence_applies_the_semantic_checks():
    v = ev.evaluate([{"id": "t", "category": "reversed_direction", "expected": "reject",
                      "source": "Exercise lowers blood pressure.", "claim": "Exercise raises blood pressure [1]."}])
    assert v["detection_rate"]["k"] == 1 and v["rejection_reasons"]["t"] == "direction_mismatch"
