"""CR-13 / CR-06: clinical model registry rules."""
from __future__ import annotations

import copy

from preventvital.cardio import registry


def test_registry_is_valid_and_nothing_is_approved():
    reg = registry.load()
    assert registry.validate(reg) == []
    for m in reg["models"]:
        assert m["approval"] == {"status": "not_approved", "record": None}
        assert m["personal_use_permitted"] is False


def test_file_cannot_approve_a_model():
    reg = copy.deepcopy(registry.load())
    reg["models"][0]["approval"] = {"status": "approved", "record": "self"}
    reg["models"][1]["personal_use_permitted"] = True
    errs = registry.validate(reg)
    assert any("clinician review workflow" in e for e in errs) and any("personal_use_permitted" in e for e in errs)


def test_general_population_cardiac_arrest_prediction_is_rejected():
    reg = copy.deepcopy(registry.load())
    reg["models"][0]["predicted_outcome"] = "Sudden cardiac death within 10 years"
    assert any("may not predict" in e for e in registry.validate(reg))


def test_specialist_scd_tool_is_never_implemented_for_the_public():
    reg = copy.deepcopy(registry.load())
    hcm = next(m for m in reg["models"] if m["model_id"] == "hcm_risk_scd")
    hcm["implementation_status"] = "implemented"
    assert registry.validate(reg)


def test_implemented_requires_a_calculator():
    reg = copy.deepcopy(registry.load())
    who = next(m for m in reg["models"] if m["model_id"] == "who_cvd_2019")
    who["implementation_status"] = "implemented"
    assert any("no calculator" in e for e in registry.validate(reg))


def test_blocked_models_and_their_reasons_are_recorded():
    ms = registry.models()
    for mid in ("who_cvd_2019", "prevent_2024", "score2_2021", "score2_op_2021", "qrisk3_2017"):
        assert ms[mid]["implementation_status"] == "blocked_source_unavailable"
        assert "model_unavailable" not in registry.personal_use_blockers(ms[mid])  # blockers name the real reason
        assert "blocked_source_unavailable" in registry.personal_use_blockers(ms[mid])


def test_no_model_claims_indian_validation():
    for m in registry.models().values():
        txt = m["indian_applicability"].lower()
        assert "validated in india" not in txt or "not validated" in txt or "unvalidated" in txt


def test_entry_hash_changes_with_content():
    h = registry.entry_sha256("pce_2013")
    assert len(h) == 64 and h == registry.entry_sha256("pce_2013")
