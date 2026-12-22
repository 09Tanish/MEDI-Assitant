"""Clinical model registry loader and validator (Phase 23, CR-13).

The registry (governance/clinical_model_registry.json) describes models; it never approves one. Approval for
personal use lives only in the cardio_model_approvals governance table, and an approval names the sha256 of the
exact registry entry and coefficients file it was given for, so editing either invalidates it.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

REGISTRY_PATH = Path(__file__).resolve().parents[2] / "governance" / "clinical_model_registry.json"

CATEGORIES = ("risk_prediction", "health_construct", "research_only", "specialist_disease_specific")
IMPLEMENTATION = ("implemented", "blocked_source_unavailable", "not_implemented_research_context_only",
                  "not_permitted_general_population")
REQUIRED = ("model_id", "version", "name", "category", "predicted_outcome", "horizon_years", "development_population",
            "validation_evidence", "indian_applicability", "required_inputs", "eligibility", "equation_provenance",
            "licence", "implementation_status", "reference_verification", "eligibility_verified", "approval",
            "limitations", "effective_date", "retirement_date", "personal_use_permitted")
CALCULATORS = {"pce_2013", "framingham_bmi_2008", "framingham_bmi_2008_india_carrs",
               "framingham_bmi_2008_india_icmr", "le8_2022", "globorisk_lab_india", "globorisk_office_india"}


class RegistryError(ValueError):
    pass


def validate(reg: dict) -> list[str]:
    """Problems with the registry file (empty list = valid)."""
    errs: list[str] = []
    prohibited = [p.lower() for p in reg.get("prohibited_outcomes") or []]
    if not prohibited:
        errs.append("prohibited_outcomes missing")
    seen: set[str] = set()
    for m in reg.get("models") or []:
        mid = m.get("model_id", "?")
        missing = [k for k in REQUIRED if k not in m]
        if missing:
            errs.append(f"{mid}: missing {missing}")
            continue
        if mid in seen:
            errs.append(f"{mid}: duplicate")
        seen.add(mid)
        if m["category"] not in CATEGORIES:
            errs.append(f"{mid}: unknown category")
        if m["implementation_status"] not in IMPLEMENTATION:
            errs.append(f"{mid}: unknown implementation_status")
        if m["implementation_status"] == "implemented" and mid not in CALCULATORS:
            errs.append(f"{mid}: marked implemented but no calculator exists")
        # Approval and personal use are never granted by this file.
        if m["approval"].get("status") != "not_approved" or m["approval"].get("record") is not None:
            errs.append(f"{mid}: approval can only come from the clinician review workflow, not the registry file")
        if m["personal_use_permitted"] is not False:
            errs.append(f"{mid}: personal_use_permitted must be false in the registry file")
        outcome = (m["predicted_outcome"] or "").lower()
        if m["category"] in ("risk_prediction", "health_construct", "research_only") and any(
                p in outcome for p in prohibited):
            errs.append(f"{mid}: general-population models may not predict {outcome!r}")
        if m["category"] == "specialist_disease_specific" and m["implementation_status"] != \
                "not_permitted_general_population":
            errs.append(f"{mid}: specialist disease-specific tools are never implemented for the public")
        if m["category"] == "health_construct" and m["predicted_outcome"] is not None:
            errs.append(f"{mid}: a health construct predicts no outcome")
    return errs


@lru_cache(maxsize=1)
def load() -> dict:
    reg = json.loads(REGISTRY_PATH.read_text())
    errs = validate(reg)
    if errs:
        raise RegistryError("; ".join(errs))
    return reg


def models() -> dict[str, dict]:
    return {m["model_id"]: m for m in load()["models"]}


def entry_sha256(model_id: str) -> str:
    m = models()[model_id]
    return hashlib.sha256(json.dumps(m, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def parameters_sha256(model_id: str) -> str:
    """Hash of the file that holds a model's parameters (an approval names it, so any edit invalidates it)."""
    from . import equations, globorisk
    if model_id.startswith("globorisk_"):
        return globorisk.parameters_sha256()
    if model_id == "le8_2022":
        return hashlib.sha256((Path(__file__).with_name("le8.py")).read_bytes()).hexdigest()
    return equations.coefficients_sha256()


def personal_use_blockers(m: dict) -> list[str]:
    """Reasons, independent of any approval, why this model could not produce a personal estimate."""
    out = []
    if m["category"] != "risk_prediction" and m["category"] != "health_construct":
        out.append("not_a_personal_assessment_model")
    if m["implementation_status"] != "implemented":
        out.append(m["implementation_status"])
    if not str(m["reference_verification"]).startswith("verified"):
        out.append("reference_verification_incomplete")
    if not m["eligibility_verified"]:
        out.append("eligibility_rules_unverified")
    return out


def public_summary(m: dict) -> dict:
    keys = ("model_id", "version", "name", "category", "predicted_outcome", "horizon_years", "development_population",
            "indian_applicability", "required_inputs", "eligibility", "implementation_status",
            "reference_verification", "limitations", "licence", "validation_evidence", "equation_provenance")
    return {k: m[k] for k in keys} | {"approval_status": m["approval"]["status"],
                                      "personal_use_blockers": personal_use_blockers(m)}
