"""
PR 8B: machine-readable, prioritised research backlog from the coverage matrix.

Every missing or partial condition x dimension cell becomes one backlog item. Items are *research tasks*, never
content: nothing here fills a cell. Classification fields are deterministic labels computed from the condition and
dimension identity (tables below) and from the corpus; the priority score only orders the work and is not a
clinical judgement.

Partial cells are re-verified: the matching source sections are listed with their character counts, so a reviewer
can check whether the short text actually addresses the dimension (`needs_human_check`).

Outputs:
  knowledge/backlog/gap_backlog.json         full backlog (items, per-condition summary, partial-cell verification)
  knowledge/backlog/coverage_snapshot_<label>.json   totals for before/after comparison (--snapshot LABEL)

Usage:  PYTHONPATH=. python tools/build_gap_backlog.py [--snapshot before|after] [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from preventvital.knowledge.profiles import (  # noqa: E402
    ALL_CONDITION_DIMENSIONS,
    COMPLETE_CHARS,
    CONDITIONS,
    ORIGINAL_CONDITION_COUNT,
    REQUESTED_NOT_ACQUIRED,
    condition_profiles,
    coverage_matrix,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "knowledge" / "backlog"

# category -> reviewing specialty (CLINICAL_REVIEW_PACKAGES uses the same mapping)
SPECIALTY = {
    "cardiovascular": "cardiology",
    "cardiac_arrest": "emergency_medicine",
    "hypertension": "cardiology",
    "dyslipidemia": "cardiology",
    "diabetes": "endocrinology",
    "endocrine": "endocrinology",
    "kidney_health": "nephrology",
    "respiratory": "pulmonology",
    "cancer": "oncology",
    "neurological": "neurology",
    "nutrition": "nutrition",
    "liver_health": "general_medicine",
    "musculoskeletal": "general_medicine",
    "autoimmune": "general_medicine",
    "mental_health": "general_medicine",
}
# Conditions where a missed or misread answer can delay emergency care.
EMERGENCY_CONDITIONS = {
    "cardiac_arrest",
    "heart_attack",
    "stroke",
    "heart_failure",
    "arrhythmia",
    "atrial_fibrillation",
    "aortic_disease",
    "hypoglycemia",
    "pulmonary_hypertension",
    "asthma",
    "copd",
    "venous_thromboembolism",
    "inherited_arrhythmias",
    "myocarditis",
}
# Conditions named as national NCD priorities in the acquired Indian sources (NP-NCD scope: CVD, diabetes,
# hypertension, stroke, common cancers, COPD, CKD). Used only to order research work.
INDIA_PRIORITY = {
    "coronary_artery_disease",
    "heart_attack",
    "hypertension",
    "type_2_diabetes",
    "prediabetes",
    "stroke",
    "copd",
    "chronic_kidney_disease",
    "oral_cancer",
    "breast_cancer",
    "cervical_cancer",
    "dyslipidemia",
    "obesity",
    "cardiac_arrest",
    "heart_failure",
    "rheumatic_heart_disease",
    "anemia",
}
HIGH_IMPORTANCE_DIMS = {
    "definition",
    "symptoms",
    "emergency_warning_signs",
    "risk_factors",
    "causes",
    "diagnosis",
    "treatment_overview",
    "prevention",
    "complications",
    "when_to_see_provider",
    "india_specific_evidence",
}
LOW_IMPORTANCE_DIMS = {"cost_access", "research_clinical_trials", "summary_key_points", "health_equity"}
PREVENTION_DIMS = {
    "prevention",
    "risk_factors",
    "screening",
    "diet_nutrition",
    "physical_activity",
    "tobacco_alcohol",
    "weight",
    "sleep_stress",
    "risk_assessment_tools",
    "public_health_programmes",
}
# What kind of source would answer a dimension. Labels describe where to look; they do not claim the source exists.
EVIDENCE_ROUTE = {
    "india_specific_evidence": "indian_peer_reviewed_or_government (ICMR, MoHFW, NP-NCD; PMC CC BY)",
    "global_guidance": "who_or_international_guideline (summary or metadata only unless openly licensed)",
    "epidemiology": "population_study (keep national statistics separate from individual risk)",
    "risk_assessment_tools": "risk_model_publication (documented, never activated)",
    "medicines_information": "patient_education_only (no doses, no start/stop advice)",
    "procedures_devices": "patient_education (NHLBI/MedlinePlus)",
    "public_health_programmes": "government_programme_documents",
    "screening": "national_screening_guidance (no invented schedules)",
}


def classify(cid: str, name: str, category: str, dim: str, status: str) -> dict:
    importance = "high" if dim in HIGH_IMPORTANCE_DIMS else "low" if dim in LOW_IMPORTANCE_DIMS else "medium"
    emergency = cid in EMERGENCY_CONDITIONS or dim == "emergency_warning_signs"
    india = cid in INDIA_PRIORITY or dim == "india_specific_evidence"
    prevention = dim in PREVENTION_DIMS
    score = (
        {"high": 3, "medium": 2, "low": 1}[importance]
        + (2 if emergency and dim in HIGH_IMPORTANCE_DIMS else 0)
        + (2 if india else 0)
        + (1 if prevention else 0)
        + (1 if status == "missing" else 0)
    )
    return {
        "id": f"{cid}:{dim}",
        "condition_id": cid,
        "condition": name,
        "category": category,
        "specialty": SPECIALTY.get(category, "general_medicine"),
        "dimension": dim,
        "status": status,
        "clinical_importance": importance,
        "prevention_relevance": prevention,
        "emergency_relevance": emergency,
        "india_relevance": india,
        "evidence_route": EVIDENCE_ROUTE.get(dim, "patient_education_or_open_access_review"),
        "licensing_need": "public_domain_or_cc_by_full_text; otherwise original summary or metadata only",
        "review_need": SPECIALTY.get(category, "general_medicine"),
        "priority_score": score,
    }


def build() -> dict:
    profiles = condition_profiles()
    matrix = coverage_matrix(profiles)
    items, partial_checks = [], []
    for cid, prof in profiles.items():
        for dim in ALL_CONDITION_DIMENSIONS:
            cell = prof["dimensions"][dim]
            if cell["status"] == "complete":
                continue
            items.append(classify(cid, prof["name"], prof["category"], dim, cell["status"]))
            if cell["status"] == "partial":
                partial_checks.append(
                    {
                        "id": f"{cid}:{dim}",
                        "sources": [
                            {k: s[k] for k in ("source_id", "section", "chars")} for s in cell["sources"]
                        ],
                        "recomputed_status": "partial",
                        "reason": f"every matching section is shorter than {COMPLETE_CHARS} characters",
                        "needs_human_check": True,
                    }
                )
    items.sort(key=lambda i: (-i["priority_score"], i["condition_id"], i["dimension"]))
    for rank, it in enumerate(items, 1):
        it["rank"] = rank
    per_condition = {
        cid: {
            "name": p["name"],
            "category": p["category"],
            **p["counts"],
            "documents": len(p["documents"]),
        }
        for cid, p in profiles.items()
    }
    return {
        "_about": "Research backlog generated by tools/build_gap_backlog.py. Items are tasks, never content; a cell "
        "becomes complete only when an acquired, licensed source section addresses it.",
        "conditions": len(CONDITIONS),
        "dimensions": len(ALL_CONDITION_DIMENSIONS),
        "totals": matrix["totals"],
        "cells": matrix["cells"],
        "per_dimension": matrix["per_dimension"],
        "per_condition": per_condition,
        "requested_not_acquired": REQUESTED_NOT_ACQUIRED,
        "partial_cell_verification": partial_checks,
        "items": items,
        "summary": {
            "open_items": len(items),
            "high_importance": sum(1 for i in items if i["clinical_importance"] == "high"),
            "emergency_relevant": sum(1 for i in items if i["emergency_relevance"]),
            "india_relevant": sum(1 for i in items if i["india_relevance"]),
            "by_specialty": {
                s: sum(1 for i in items if i["specialty"] == s) for s in sorted({i["specialty"] for i in items})
            },
        },
    }


def snapshot(data: dict) -> dict:
    original = list(CONDITIONS)[:ORIGINAL_CONDITION_COUNT]
    return {
        "original_conditions": ORIGINAL_CONDITION_COUNT,
        "original_totals": {
            st: sum(data["per_condition"][c][st] for c in original) for st in ("complete", "partial", "missing")
        },
        "conditions": data["conditions"],
        "cells": data["cells"],
        "totals": data["totals"],
        "per_condition": {k: {s: v[s] for s in ("complete", "partial", "missing")} for k, v in data["per_condition"].items()},
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", help="also write coverage_snapshot_<LABEL>.json")
    ap.add_argument("--check", action="store_true", help="fail if gap_backlog.json is out of date")
    args = ap.parse_args()
    data = build()
    blob = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    path = OUT_DIR / "gap_backlog.json"
    if args.check:
        ok = path.exists() and path.read_text() == blob
        print("gap backlog up to date" if ok else "gap backlog is stale: run tools/build_gap_backlog.py")
        return 0 if ok else 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(blob)
    if args.snapshot:
        (OUT_DIR / f"coverage_snapshot_{args.snapshot}.json").write_text(
            json.dumps(snapshot(data), indent=1) + "\n"
        )
    print(
        json.dumps(
            {
                "totals": data["totals"],
                "cells": data["cells"],
                "summary": data["summary"],
                "sha256": hashlib.sha256(blob.encode()).hexdigest()[:16],
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
