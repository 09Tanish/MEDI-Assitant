"""Health risk insights through the API: unavailable state, governance, demo mode, explainable flags,
critical-first ordering, snapshots, reproducibility, consent, ownership, deletion, erasure, encryption.
Synthetic data only."""
from __future__ import annotations

import pytest
from sqlalchemy import select, update

from preventvital.risk.models import RiskEvaluation, RiskEvaluationInput, RiskRuleRecord
from tests.foundation.conftest import PASSWORD
from tests.risk.conftest import (ADMIN, DEMO_LABEL, RISKS, by_rule, confirm_report, consented, demo_activate,
                                 real_like, recent, set_production, staff, store_rule, submit_and_approve, synthetic)

CONFIRM_DELETE = {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"}


def _rows(flask_app, model=RiskEvaluation):
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        return s.scalars(select(model)).all()


def _db(flask_app, stmt):
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        s.execute(stmt)
        s.commit()


# ------------------------------------------------------------------ unavailable
def test_no_rules_means_unavailable(patient, app):
    confirm_report(patient, sample_date=recent())
    body = patient.get(RISKS).get_json()
    assert body["status"] == "clinical_configuration_unavailable"
    assert all(c["state"] == "clinical_configuration_unavailable" for c in body["categories"])
    assert len(body["categories"]) == 8 and "says nothing" in body["message"]
    assert _rows(app) == []
    ready = patient.get(f"{RISKS}/readiness").get_json()
    assert ready["status"] == "clinical_configuration_unavailable" and ready["terminology_verified"] is False


def test_requires_login_and_consent(api):
    assert api.get(RISKS).status_code == 401
    assert api.get(f"{RISKS}/readiness").status_code == 401
    api.register()
    assert api.get(RISKS).status_code == 403
    assert api.get(f"{RISKS}/history").status_code == 403
    assert api.get(f"{RISKS}/readiness").status_code == 200


# ------------------------------------------------------------------ demonstration
def test_demo_covers_all_states_and_is_labelled(patient, app):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    body = patient.get(RISKS).get_json()
    assert body["status"] == "evaluated" and body["demonstration"] is True and body["demonstration_label"] == DEMO_LABEL
    rules = by_rule(body)
    assert rules["synthetic-demo-glycaemic-pattern"]["state"] == "rule_matched"
    assert rules["synthetic-demo-lipid-pattern"]["state"] == "rule_matched"          # two matched at once
    assert rules["synthetic-demo-hdl-pattern"]["state"] == "rule_not_matched"
    assert rules["synthetic-demo-thyroid-pattern"]["state"] == "insufficient_data"
    cats = {c["category"]: c for c in body["categories"]}
    assert cats["anemia_indicators"]["state"] == "clinical_configuration_unavailable"
    assert body["counts"]["rule_matched"] == 2
    m = rules["synthetic-demo-glycaemic-pattern"]
    assert m["supporting_observations"] and m["matched_conditions"] and m["clinical_references"]
    assert m["follow_up_guidance"] and m["limitations"] and m["as_of"]
    assert body["review_status"]["status"] == "synthetic_demonstration"


def test_synthetic_never_runs_in_production(patient, app, monkeypatch):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    assert patient.get(RISKS).get_json()["demonstration"] is True
    set_production(app, monkeypatch)
    body = patient.get(RISKS).get_json()
    assert body["status"] == "clinical_configuration_unavailable"
    assert "synthetic_configuration_refused_in_production" in body["refused_configuration_codes"]
    assert patient.get(f"{RISKS}/history").get_json()["evaluations"] == []


def test_demo_activation_refused_in_production(app, monkeypatch):
    from preventvital.risk import service
    set_production(app, monkeypatch)
    with pytest.raises(service.RiskConfigError) as exc:
        demo_activate(app, [synthetic()])
    assert exc.value.code == "demo_forbidden_in_production"


# ------------------------------------------------------------------ governance
def test_admin_submits_clinician_approves(app, new_api, patient):
    admin = staff(app, new_api, "admin", "radmin1@example.test")
    r = admin.post(ADMIN, real_like())
    assert r.status_code == 201 and r.get_json()["rule"]["status"] == "draft"
    confirm_report(patient, sample_date=recent())
    assert patient.get(RISKS).get_json()["status"] == "clinical_configuration_unavailable"
    doc = staff(app, new_api, "clinician", "rdoc1@example.test")
    url = f"{ADMIN}/test-governance-lipid-rule/versions/1/review"
    assert doc.post(url, {"decision": "approved", "approver_name": "Dr X"}).get_json()["code"] == "attestation_required"
    assert doc.post(url, {"decision": "approved", "approver_name": "Dr Synthetic (test)",
                          "attestation": True}).status_code == 200
    body = patient.get(RISKS).get_json()
    assert body["demonstration"] is False and body["demonstration_label"] is None
    rule = by_rule(body)["test-governance-lipid-rule"]
    assert rule["state"] == "rule_matched" and rule["approver_name"] == "Dr Synthetic (test)"
    assert body["review_status"]["status"] == "clinician_approved_rules"


def test_approved_rules_replace_demo_rules(app, new_api, patient):
    demo_activate(app)
    submit_and_approve(app, new_api, real_like())
    confirm_report(patient, sample_date=recent())
    assert set(by_rule(patient.get(RISKS).get_json())) == {"test-governance-lipid-rule"}


def test_roles_and_self_approval(app, new_api, patient):
    assert patient.post(ADMIN, real_like()).status_code == 403
    assert patient.get(ADMIN).status_code == 403
    admin = staff(app, new_api, "admin", "radmin2@example.test")
    assert admin.post(ADMIN, real_like()).status_code == 201
    r = admin.post(f"{ADMIN}/test-governance-lipid-rule/versions/1/review",
                   {"decision": "approved", "approver_name": "x", "attestation": True})
    assert r.status_code == 403
    from preventvital.models import Role, User
    with app.extensions["preventvital"].db.session_factory() as s:
        u = s.scalar(select(User).where(User.email == "radmin2@example.test"))
        u.roles.append(s.scalar(select(Role).where(Role.name == "clinician")))
        s.commit()
    r = admin.post(f"{ADMIN}/test-governance-lipid-rule/versions/1/review",
                   {"decision": "approved", "approver_name": "Dr Self", "attestation": True})
    assert r.status_code == 403 and r.get_json()["code"] == "self_review_forbidden"


def test_synthetic_cannot_be_approved_or_imported_in_production(app, new_api, monkeypatch):
    admin = staff(app, new_api, "admin", "radmin3@example.test")
    assert admin.post(ADMIN, synthetic()).status_code == 201
    doc = staff(app, new_api, "clinician", "rdoc3@example.test")
    r = doc.post(f"{ADMIN}/synthetic-demo-lipid-pattern/versions/1/review",
                 {"decision": "approved", "approver_name": "Dr X", "attestation": True})
    assert r.get_json()["code"] == "synthetic_cannot_be_approved"
    set_production(app, monkeypatch)
    assert admin.post(ADMIN, synthetic(version=2)).get_json()["code"] == "synthetic_rejected"
    assert admin.get(ADMIN).get_json()["rules"] == []


def test_approval_identity_cannot_be_imported(app, new_api):
    admin = staff(app, new_api, "admin", "radmin4@example.test")
    r = admin.post(ADMIN, {**real_like(), "approver_name": "Dr Fake", "status": "approved"})
    assert r.status_code == 400 and r.get_json()["code"] == "invalid_configuration"


def test_approved_rule_cannot_be_modified_through_the_orm(app, new_api):
    submit_and_approve(app, new_api, real_like())
    with app.extensions["preventvital"].db.session_factory() as s:
        rec = s.scalars(select(RiskRuleRecord)).one()
        rec.config = {**rec.config, "title": "changed"}
        with pytest.raises(PermissionError):
            s.commit()


@pytest.mark.parametrize("tamper,code", [
    ({"checksum": "0" * 64}, "checksum_mismatch"),
    ({"approver_name": None}, "approval_record_incomplete"),
    ({"synthetic": True}, "synthetic_configuration_refused"),
    ({"rule_id": "other-rule"}, "metadata_mismatch"),
    ({"category": "anemia_indicators"}, "metadata_mismatch"),
    ({"expiry_date": None, "effective_date": "2099-01-01"}, "configuration_not_yet_effective"),
])
def test_tampered_rules_refused(patient, app, new_api, tamper, code):
    submit_and_approve(app, new_api, real_like())
    confirm_report(patient, sample_date=recent())
    assert patient.get(RISKS).get_json()["status"] == "evaluated"
    from datetime import date
    if "effective_date" in tamper:
        tamper = {**tamper, "effective_date": date(2099, 1, 1)}
    _db(app, update(RiskRuleRecord).values(**tamper))
    body = patient.get(RISKS).get_json()
    assert body["status"] == "clinical_configuration_unavailable" and code in body["refused_configuration_codes"]


def test_expired_rule_refused(patient, app):
    store_rule(app, real_like(effective_date="2020-01-01", expiry_date="2021-01-01"), status="approved",
               approver_user_id="u2", approver_name="Dr Y", created_by="u1")
    _db(app, update(RiskRuleRecord).values(approval_date=RiskRuleRecord.created_at))
    assert "configuration_expired" in patient.get(RISKS).get_json()["refused_configuration_codes"]


def test_new_version_retires_previous_and_history_kept(app, new_api):
    submit_and_approve(app, new_api, real_like())
    submit_and_approve(app, new_api, real_like(version=2))
    assert {r.version: r.status for r in _rows(app, RiskRuleRecord)} == {1: "retired", 2: "approved"}


# ------------------------------------------------------------------ evaluations
def test_evaluation_snapshot_history_and_reproduce(patient, app):
    demo_activate(app)
    confirm_report(patient, sample_date=recent(60))
    first = patient.get(RISKS).get_json()
    assert patient.get(RISKS).get_json()["evaluation_id"] == first["evaluation_id"]  # unchanged -> same snapshot
    confirm_report(patient, sample_date=recent(5), corrections={"hdl_cholesterol": {"value": "40"}})
    second = patient.get(RISKS).get_json()
    assert second["evaluation_id"] != first["evaluation_id"]
    assert by_rule(second)["synthetic-demo-hdl-pattern"]["state"] == "rule_matched"
    hist = patient.get(f"{RISKS}/history").get_json()
    assert [e["evaluation_status"] for e in hist["evaluations"]] == ["superseded", "current"]
    change = hist["evaluations"][1]["changes_from_previous"]
    assert {"rule_id": "synthetic-demo-hdl-pattern", "version": 1, "from": "rule_not_matched", "to": "rule_matched",
            "assessment": None} in change
    for e in hist["evaluations"]:
        rep = patient.get(f"{RISKS}/{e['evaluation_id']}/reproduce").get_json()
        assert rep["identical"] is True and rep["rule_checksums_verified"] is True
    one = patient.get(f"{RISKS}/{first['evaluation_id']}").get_json()
    assert one["evaluation_status"] == "superseded" and one["demonstration_label"] == DEMO_LABEL


def test_rule_change_invalidates_current_evaluation(patient, app, new_api):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    first = patient.get(RISKS).get_json()["evaluation_id"]
    submit_and_approve(app, new_api, real_like())
    assert {r.status for r in _rows(app)} == {"superseded"}
    assert patient.get(RISKS).get_json()["evaluation_id"] != first


def test_critical_notice_comes_first(patient, app, new_api):
    from tests.interpretation.conftest import SYNTHETIC_CRITICAL
    from tests.interpretation.conftest import submit_and_approve as approve_clinical
    approve_clinical(app, new_api, SYNTHETIC_CRITICAL)  # synthetic critical rule on fasting glucose (non-production)
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    body = patient.get(RISKS).get_json()
    assert body["critical_notices"] and body["critical_notices"][0]["source"] == "approved_clinical_rule"
    assert body["critical_notices"][0]["test_id"] == "glucose_fasting" and "112" in body["critical_notice_text"]
    assert body["priority"] == "critical_notices_first"


def test_evaluation_record_is_encrypted(patient, app):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    patient.get(RISKS)
    with app.extensions["preventvital"].db.engine.connect() as conn:
        raw = conn.exec_driver_sql("SELECT record FROM risk_evaluations").scalar()
    assert "hba1c" not in raw and "6.1" not in raw and "rule_matched" not in raw


def test_cross_user_access_denied(patient, app, new_api):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    eid = patient.get(RISKS).get_json()["evaluation_id"]
    other = new_api()
    consented(other)
    assert other.get(f"{RISKS}/{eid}").status_code == 404
    assert other.get(f"{RISKS}/{eid}/reproduce").status_code == 404
    mine = other.get(RISKS).get_json()
    assert mine["evaluation_id"] != eid
    assert all(r["state"] == "insufficient_data" for r in by_rule(mine).values())  # no data: never "not matched"


# ------------------------------------------------------------------ lifecycle
def test_report_deletion_removes_evaluations(patient, app):
    demo_activate(app)
    rid, _ = confirm_report(patient, sample_date=recent())
    patient.get(RISKS)
    assert _rows(app) and _rows(app, RiskEvaluationInput)
    assert patient.delete(f"/api/v1/labs/reports/{rid}").status_code in (200, 204)
    assert _rows(app) == [] and _rows(app, RiskEvaluationInput) == []


@pytest.mark.parametrize("purpose", ["lab_report_processing", "health_data_storage"])
def test_consent_withdrawal_erases_evaluations(patient, app, purpose):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    patient.get(RISKS)
    assert patient.post(f"/api/v1/me/consents/{purpose}/withdraw", {}).status_code == 200
    assert _rows(app) == [] and patient.get(RISKS).status_code == 403


def test_account_erasure_erases_evaluations(patient, app):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    patient.get(RISKS)
    assert patient.post("/api/v1/me/deletion-requests", CONFIRM_DELETE).status_code == 202
    assert _rows(app) == [] and _rows(app, RiskEvaluationInput) == []


def test_key_rotation_includes_risk_records(patient, app):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    patient.get(RISKS)
    with app.app_context():
        from preventvital.cli import rotate_lab_encryption
        counts = rotate_lab_encryption()
    assert counts["rows"] >= 1
    assert patient.get(f"{RISKS}/history").get_json()["evaluations"]


def test_no_llm_and_no_content_logged(patient, app, caplog, monkeypatch):
    from preventvital.knowledge import llm

    def forbidden(*_a, **_k):
        raise AssertionError("an LLM was called")
    for name in dir(llm):
        cls = getattr(llm, name)
        if isinstance(cls, type) and hasattr(cls, "generate"):
            monkeypatch.setattr(cls, "generate", forbidden)
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    with caplog.at_level("DEBUG"):
        assert patient.get(RISKS).status_code == 200
    assert "rule_matched" not in caplog.text and "6.05" not in caplog.text


def test_page_served(api):
    resp = api.client.get("/classic/risks")
    assert resp.status_code == 200 and b"risk_insights.js" in resp.data
