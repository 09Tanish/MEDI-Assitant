"""CR-11/12/13/17: per-user availability, approval governance and gating. All people and values are SYNTHETIC.

No model is approved in the repository, so every personal estimate must be null. Where an approval is needed to
exercise the gate it is created only through the workflow (admin draft -> different clinician) and is still refused
because the registry records blockers (eligibility or reference verification) or the release gates.
"""
from __future__ import annotations

import pytest

from preventvital.cardio import equations, registry
from tests.cardio.conftest import staff
from tests.health.conftest import H, bp, single, tracked

C = "/api/v1/cardio"
ADMIN = "/api/v1/admin/cardio/approvals"


def approval(model_id="pce_2013", **kw):
    body = {"model_id": model_id, "version": 1, "effective_date": "2026-12-01",
            "registry_entry_sha256": registry.entry_sha256(model_id) if model_id in registry.models() else "0" * 64,
            "coefficients_sha256": equations.coefficients_sha256(),
            "approved_population": "Synthetic governance test population (test only)",
            "intended_use": "clinician_reviewed_display_with_limitations",
            "evidence_summary": "Synthetic governance test; not a real approval and never shipped."}
    body.update(kw)
    return body


def test_registry_endpoint_is_public_and_approves_nothing(api):
    r = api.get(f"{C}/models")
    assert r.status_code == 200
    body = r.get_json()
    assert {m["approval_status"] for m in body["models"]} == {"not_approved"}
    assert "sudden cardiac death" in body["prohibited_outcomes"]
    assert "not assumed to be calibrated" in body["note"]


def test_assessment_requires_sign_in(api):
    assert api.get(f"{C}/assessment").status_code == 401


def test_assessment_lists_states_and_never_estimates(api):
    user = tracked(api, history=True)
    user.put("/api/v1/me/profile", {"age": 55, "sex": "male"})
    user.post(f"{H}/vitals", bp(sys=132))
    user.post(f"{H}/vitals", single("height", 170, "cm"))
    user.post(f"{H}/vitals", single("weight", 70, "kg"))
    user.post(f"{H}/lifestyle", {"domain": "tobacco", "answers": {"status": "never"}})
    user.post(f"{H}/history", {"category": "diabetes", "none_reported": True})
    r = user.get(f"{C}/assessment").get_json()
    by = {m["model_id"]: m for m in r["models"]}
    assert all(m["estimate"] is None for m in r["models"])
    assert by["pce_2013"]["state"] == "unapproved_methodology"
    assert by["who_cvd_2019"]["state"] == "model_unavailable"
    assert by["hcm_risk_scd"]["state"] == "not_a_personal_model"
    assert by["le8_2022"]["state"] == "unapproved_methodology"
    # missing data is named, never filled; race and treatment status are never inferred
    assert "race_group" in by["pce_2013"]["inputs_missing"] and "bp_treated" in by["pce_2013"]["inputs_missing"]
    assert r["inputs"]["race_group"]["status"] == "not_recorded_by_design"
    assert r["inputs"]["sbp_mmhg"]["status"] == "available"
    assert "value" not in r["inputs"]["sbp_mmhg"]  # the summary shows provenance, not a re-statement of values
    assert "112" in r["cardiac_arrest_note"]


def test_assessment_respects_consent(api):
    api.register()
    r = api.get(f"{C}/assessment").get_json()
    assert r["inputs"]["sbp_mmhg"]["status"] == "no_consent"
    assert r["inputs"]["age"]["status"] == "missing"


def test_approval_cannot_be_imported_with_approval_fields(app, new_api):
    admin = staff(app, new_api, "admin", "cardio-admin1@example.test")
    r = admin.post(ADMIN, approval(status="approved", approver_name="Self"))
    assert r.status_code in (400, 422)


def test_admin_cannot_review_and_patient_cannot_submit(app, new_api, api):
    api.register()
    assert api.post(ADMIN, approval()).status_code == 403
    admin = staff(app, new_api, "admin", "cardio-admin2@example.test")
    assert admin.post(ADMIN, approval()).status_code == 201
    assert admin.post(f"{ADMIN}/pce_2013/versions/1/review",
                      {"decision": "approved", "approver_name": "x", "attestation": True}).status_code == 403


def test_review_requires_attestation(app, new_api):
    admin = staff(app, new_api, "admin", "cardio-admin3@example.test")
    assert admin.post(ADMIN, approval()).status_code == 201
    doc = staff(app, new_api, "clinician", "cardio-doc3@example.test")
    r = doc.post(f"{ADMIN}/pce_2013/versions/1/review", {"decision": "approved", "approver_name": "Dr Synthetic"})
    assert r.status_code == 400 and "attestation_required" in str(r.get_json())


def _approve(app, new_api, model_id, tag):
    admin = staff(app, new_api, "admin", f"cardio-admin-{tag}@example.test")
    assert admin.post(ADMIN, approval(model_id)).status_code == 201, admin.post(ADMIN, approval(model_id)).get_json()
    doc = staff(app, new_api, "clinician", f"cardio-doc-{tag}@example.test")
    r = doc.post(f"{ADMIN}/{model_id}/versions/1/review",
                 {"decision": "approved", "approver_name": "Synthetic Reviewer (test fixture)", "attestation": True})
    assert r.status_code == 200, r.get_json()


def test_an_approved_row_is_still_refused_while_registry_blockers_remain(app, new_api, api):
    """Framingham BMI eligibility is unverified in the registry: even a workflow approval cannot activate it."""
    _approve(app, new_api, "framingham_bmi_2008", "fr")
    user = tracked(api, history=True)
    r = user.get(f"{C}/assessment").get_json()
    fr = next(m for m in r["models"] if m["model_id"] == "framingham_bmi_2008")
    assert fr["state"] == "unapproved_methodology" and fr["estimate"] is None
    refusals = " ".join(r["approval_refusals"])
    assert "eligibility_rules_unverified" in refusals and "reference_verification_incomplete" in refusals


def test_approval_is_invalidated_when_registry_entry_changes(app, new_api, monkeypatch):
    from preventvital.cardio import service
    _approve(app, new_api, "pce_2013", "hash")
    ext = app.extensions["preventvital"]
    monkeypatch.setattr(registry, "entry_sha256", lambda mid: "0" * 64)
    with ext.db.session_factory() as s:
        rows, refused = service.approved_models(s, ext.cfg)
    assert rows == {} and any("registry_entry_changed" in x for x in refused)


def test_production_requires_release_gates(app, new_api, monkeypatch):
    from preventvital.cardio import service
    _approve(app, new_api, "pce_2013", "prod")
    ext = app.extensions["preventvital"]
    monkeypatch.setitem(ext.cfg, "ENV_NAME", "production")
    with ext.db.session_factory() as s:
        rows, refused = service.approved_models(s, ext.cfg)
    assert rows == {}


def test_demonstration_mode_never_applies_to_cardio(app):
    """Even a demo_active row stored directly in the database is never used."""
    from preventvital.cardio import service
    from preventvital.cardio.models import CardioModelApproval
    from preventvital.clinical.service import checksum
    ext = app.extensions["preventvital"]
    conf = service.parse_config(approval("synthetic-demo-model", synthetic=True)).model_dump(mode="json")
    with ext.db.session_factory() as s:
        s.add(CardioModelApproval(model_id="synthetic-demo-model", version=1, synthetic=True, config=conf,
                                  checksum=checksum(conf), effective_date=equations_date(), status="demo_active"))
        s.commit()
        rows, _ = service.approved_models(s, ext.cfg)
    assert rows == {}


def equations_date():
    from datetime import date
    return date(2026, 12, 1)


@pytest.mark.parametrize("bad", [{"model_id": "not_a_model"}, {"intended_use": "automatic_display"},
                                 {"registry_entry_sha256": "abc"}, {"expiry_date": "2026-11-01"}])
def test_invalid_approval_requests_are_rejected(app, new_api, bad):
    admin = staff(app, new_api, "admin", f"cardio-admin-bad-{abs(hash(str(bad)))}@example.test")
    assert admin.post(ADMIN, approval(**bad)).status_code in (400, 422)


def test_reviewed_approval_is_immutable(app, new_api):
    from sqlalchemy import select

    from preventvital.cardio.models import CardioModelApproval
    _approve(app, new_api, "pce_2013", "imm")
    with app.extensions["preventvital"].db.session_factory() as s:
        rec = s.scalar(select(CardioModelApproval).where(CardioModelApproval.model_id == "pce_2013"))
        rec.config = {**rec.config, "approved_population": "changed after approval"}
        with pytest.raises(PermissionError):
            s.commit()


def test_even_an_approved_pce_cannot_estimate_without_a_stated_population_group(app, new_api, api):
    """PCE needs a race group that PreventVital never records or infers: an approval alone never yields a number."""
    _approve(app, new_api, "pce_2013", "pcegrp")
    user = tracked(api, history=True)
    user.put("/api/v1/me/profile", {"age": 55, "sex": "male"})
    r = user.get(f"{C}/assessment").get_json()
    pce = next(m for m in r["models"] if m["model_id"] == "pce_2013")
    assert pce["state"] == "incomplete_inputs" and pce["estimate"] is None
    assert "race_group" in pce["inputs_missing"]
