"""
Phase 18: weighted and applicability-adjusted coverage over the existing condition x dimension grid.

The grid itself (profiles.CONDITIONS x ALL_CONDITION_DIMENSIONS, status complete / partial / missing) is unchanged,
so the historical denominators stay comparable:

  historical     the original 71 conditions x 40 dimensions = 2,840 cells (PR 8 baseline)
  current        all 88 conditions x 40 dimensions = 3,520 cells (PR 8B onward)

Three measures are reported side by side, never merged:

  unweighted     complete cells / all cells (the historical measure)
  applicable     complete cells / cells that are not explicitly inapplicable (NOT_APPLICABLE below, each with a
                 reason; marked [CLINICAL] for confirmation). Inapplicable cells are listed, not hidden.
  weighted       sum of weights of complete applicable cells / sum of weights of applicable cells, where
                 weight = tier weight (Tier 1 = 3, Tier 2 = 2, Tier 3 = 1, from the Phase 18 research tiers)
                 x dimension weight (emergency_warning_signs 2, india_specific_evidence 1.5, otherwise 1).

The weights express the Phase 18 priorities (clinical importance, emergency relevance, Indian applicability). They
are not usage statistics: PreventVital has no measured question-frequency data, and none is invented here.
"""

from __future__ import annotations

from .profiles import ALL_CONDITION_DIMENSIONS, CONDITIONS, ORIGINAL_CONDITION_COUNT

TIER_1 = {
    "coronary_artery_disease", "heart_attack", "heart_failure", "arrhythmia", "atrial_fibrillation", "cardiac_arrest",
    "cardiomyopathy", "valvular_heart_disease", "congenital_heart_disease", "pericarditis",
    "peripheral_arterial_disease", "aortic_disease", "pulmonary_hypertension", "hypertension", "hypotension",
    "dyslipidemia", "type_2_diabetes", "type_1_diabetes", "prediabetes", "gestational_diabetes", "hypoglycemia",
    "diabetes_complications", "obesity", "metabolic_syndrome", "conduction_disorders", "inherited_arrhythmias",
    "myocarditis", "venous_thromboembolism", "familial_hypercholesterolaemia", "rheumatic_heart_disease",
}
TIER_2 = {
    "stroke", "chronic_kidney_disease", "kidney_stones", "fatty_liver_disease", "cirrhosis", "liver_disease",
    "hepatitis_b_c", "pancreatitis", "copd", "asthma", "interstitial_lung_disease", "sleep_apnea", "bronchiectasis",
    "breast_cancer", "cervical_cancer", "oral_cancer", "lung_cancer", "colorectal_cancer", "prostate_cancer",
    "stomach_cancer", "liver_cancer", "esophageal_cancer", "skin_cancer", "ovarian_cancer", "pancreatic_cancer",
    "thyroid_cancer", "blood_cancers", "bladder_cancer", "kidney_cancer", "uterine_cancer", "multiple_myeloma",
    "hypothyroidism", "hyperthyroidism", "pcos", "adrenal_disorders", "pituitary_disorders", "multiple_sclerosis",
    "dementia", "parkinsons_disease", "epilepsy", "migraine", "peripheral_neuropathy",
}
TIER_WEIGHT = {1: 3.0, 2: 2.0, 3: 1.0}
DIMENSION_WEIGHT = {"emergency_warning_signs": 2.0, "india_specific_evidence": 1.5}
EMERGENCY_DIMENSIONS = ("emergency_warning_signs", "when_to_see_provider")

# (condition, dimension) -> reason. Kept deliberately short: a cell is inapplicable only when the dimension cannot
# concern the condition's population. [CLINICAL] confirmation pending.
NOT_APPLICABLE: dict[tuple[str, str], str] = {
    ("prostate_cancer", "pregnancy"): "Prostate cancer occurs in people with a prostate; pregnancy cannot apply.",
    ("prostate_cancer", "children_adolescents"): "Prostate cancer is a disease of adult men.",
    ("multiple_myeloma", "children_adolescents"): "Multiple myeloma essentially does not occur in children.",
    ("dementia", "children_adolescents"): "Dementia and Alzheimer's disease are adult-onset conditions.",
    ("parkinsons_disease", "children_adolescents"): "Parkinson's disease is an adult-onset condition.",
    ("gestational_diabetes", "children_adolescents"): "Defined by pregnancy; child-specific guidance does not apply.",
    ("gestational_diabetes", "older_adults"): "Defined by pregnancy; older-adult guidance does not apply.",
}


def tier(cid: str) -> int:
    return 1 if cid in TIER_1 else 2 if cid in TIER_2 else 3


def cell_weight(cid: str, dim: str) -> float:
    return TIER_WEIGHT[tier(cid)] * DIMENSION_WEIGHT.get(dim, 1.0)


def _measures(rows: dict[str, dict[str, str]]) -> dict:
    cells = [(c, d, s) for c, r in rows.items() for d, s in r.items()]
    applicable = [(c, d, s) for c, d, s in cells if (c, d) not in NOT_APPLICABLE]
    complete = sum(1 for *_, s in cells if s == "complete")
    partial = sum(1 for *_, s in cells if s == "partial")
    app_complete = sum(1 for *_, s in applicable if s == "complete")
    w_total = sum(cell_weight(c, d) for c, d, _ in applicable)
    w_complete = sum(cell_weight(c, d) for c, d, s in applicable if s == "complete")
    return {
        "conditions": len(rows),
        "cells": len(cells),
        "complete": complete,
        "partial": partial,
        "missing": len(cells) - complete - partial,
        "unweighted_complete_pct": round(100 * complete / len(cells), 1) if cells else 0.0,
        "complete_or_partial_pct": round(100 * (complete + partial) / len(cells), 1) if cells else 0.0,
        "not_applicable_cells": len(cells) - len(applicable),
        "applicable_cells": len(applicable),
        "applicable_complete_pct": round(100 * app_complete / len(applicable), 1) if applicable else 0.0,
        "weighted_complete_pct": round(100 * w_complete / w_total, 1) if w_total else 0.0,
    }


def coverage_report(matrix: dict) -> dict:
    """`matrix` is profiles.coverage_matrix(...) output (rows: condition -> dimension -> status)."""
    rows = matrix["rows"]
    order = list(CONDITIONS)
    historical = {c: rows[c] for c in order[:ORIGINAL_CONDITION_COUNT] if c in rows}
    by_tier = {f"tier_{t}": _measures({c: r for c, r in rows.items() if tier(c) == t}) for t in (1, 2, 3)}
    emergency = {
        d: {s: sum(1 for r in rows.values() if r[d] == s) for s in ("complete", "partial", "missing")}
        for d in EMERGENCY_DIMENSIONS
    }
    return {
        "current": _measures(rows),
        "historical_71": _measures(historical),
        "by_tier": by_tier,
        "emergency_dimensions": emergency,
        "not_applicable": [{"condition": c, "dimension": d, "reason": r}
                           for (c, d), r in sorted(NOT_APPLICABLE.items())],
        "dimensions": len(ALL_CONDITION_DIMENSIONS),
        "weights": {"tier": TIER_WEIGHT, "dimension": DIMENSION_WEIGHT},
    }
