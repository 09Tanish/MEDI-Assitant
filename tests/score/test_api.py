"""Vital Score through the API: unavailable state, governance, demo mode, snapshots, history,
reproducibility, consent withdrawal, ownership, deletion and erasure. Synthetic data only."""
from __future__ import annotations

import pytest
from sqlalchemy import select, update

from preventvital.score.models import ScoringConfigRecord, VitalScoreInput, VitalScoreSnapshot
from tests.foundation.conftest import PASSWORD
from tests.score.conftest import (ADMIN, DEMO_LABEL, SCORE, confirm_report, consented, demo_activate, real_like,
                                  recent, set_production, staff, store_config, submit_and_approve, synthetic)

CONFIRM_DELETE = {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"}


def _rows(flask_app, model=VitalScoreSnapshot):
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        return s.scalars(select(model)).all()


def _db(flask_app, stmt):
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        s.execute(stmt)
        s.commit()


# ------------------------------------------------------------------ unavailable state
def test_no_configuration_means_no_number(patient, app):
    confirm_report(patient, sample_date=recent())
    body = patient.get(SCORE).get_json()
    assert body["status"] == "scoring_configuration_unavailable"
    assert body["overall_score"] is None and body["domains"] == []
    assert "not available" in body["message"]
    assert _rows(app) == []
    assert patient.get(f"{SCORE}/domains").get_json()["status"] == "scoring_configuration_unavailable"
    assert patient.get(f"{SCORE}/history").get_json()["snapshots"] == []


def test_requires_login_and_consent(api, new_api):
    assert api.get(SCORE).status_code == 401
    assert api.get(f"{SCORE}/readiness").status_code == 401
    api.register()
    resp = api.get(SCORE)
    assert resp.status_code == 403 and resp.get_json()["code"] == "consent_required"
    assert api.get(f"{SCORE}/readiness").status_code == 200


def test_readiness_reports_unavailable(patient):
    body = patient.get(f"{SCORE}/readiness").get_json()
    assert body["status"] == "scoring_configuration_unavailable" and body["formula"] is None


# ------------------------------------------------------------------ demonstration mode
def test_demo_score_is_labelled_and_matches_fixture(patient, app):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    body = patient.get(SCORE).get_json()
    assert body["status"] == "calculated" and body["overall_score"] == "54.3"
    assert body["demonstration"] is True and body["demonstration_label"] == DEMO_LABEL
    assert body["clinical_validation"]["status"] == "synthetic_demonstration"
    assert body["clinical_validation"]["approved_by"] is None
    assert body["formula"]["formula_id"] == "synthetic-demo-vital-score"
    assert patient.get(f"{SCORE}/readiness").get_json()["demonstration_label"] == DEMO_LABEL


def test_synthetic_never_scores_in_production(patient, app, monkeypatch):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    assert patient.get(SCORE).get_json()["overall_score"] == "54.3"
    set_production(app, monkeypatch)
    body = patient.get(SCORE).get_json()
    assert body["status"] == "scoring_configuration_unavailable" and body["overall_score"] is None
    assert "synthetic_configuration_refused_in_production" in body["refused_configuration_codes"]
    assert patient.get(f"{SCORE}/history").get_json()["snapshots"] == []  # demo snapshots hidden


def test_demo_activation_refused_in_production(app, monkeypatch):
    from preventvital.score import service
    set_production(app, monkeypatch)
    with pytest.raises(service.ScoreConfigError) as exc:
        demo_activate(app)
    assert exc.value.code == "demo_forbidden_in_production"


def test_demo_activation_only_for_synthetic(app):
    from preventvital.score import service
    store_config(app, real_like())
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s, pytest.raises(service.ScoreConfigError) as exc:
        service.demo_activate(s, ext.cfg, "test-governance-formula", 1)
    assert exc.value.code == "not_synthetic"


# ------------------------------------------------------------------ governance
def test_admin_import_is_draft_and_clinician_approves(app, new_api, patient):
    admin = staff(app, new_api, "admin", "admin1@example.test")
    resp = admin.post(ADMIN, real_like())
    assert resp.status_code == 201 and resp.get_json()["config"]["status"] == "draft"
    confirm_report(patient, sample_date=recent())
    assert patient.get(SCORE).get_json()["status"] == "scoring_configuration_unavailable"  # draft is not used
    doc = staff(app, new_api, "clinician", "doc1@example.test")
    url = f"{ADMIN}/test-governance-formula/versions/1/review"
    assert doc.post(url, {"decision": "approved", "approver_name": "Dr Synthetic"}).status_code == 400  # attestation
    resp = doc.post(url, {"decision": "approved", "approver_name": "Dr Synthetic (test)", "attestation": True})
    assert resp.status_code == 200 and resp.get_json()["config"]["approver_name"] == "Dr Synthetic (test)"
    body = patient.get(SCORE).get_json()
    assert body["status"] == "calculated" and body["demonstration"] is False
    assert body["clinical_validation"] == {"status": "clinician_approved_configuration", "demonstration": False,
                                           "label": None, "approved_by": "Dr Synthetic (test)",
                                           "approval_date": resp.get_json()["config"]["approval_date"]}


def test_roles_enforced(app, new_api, patient):
    assert patient.post(ADMIN, real_like()).status_code == 403
    assert patient.get(ADMIN).status_code == 403
    admin = staff(app, new_api, "admin", "admin2@example.test")
    assert admin.post(ADMIN, real_like()).status_code == 201
    r = admin.post(f"{ADMIN}/test-governance-formula/versions/1/review",
                   {"decision": "approved", "approver_name": "x", "attestation": True})
    assert r.status_code == 403  # admins cannot approve


def test_no_configuration_may_approve_itself(app, new_api):
    doc = staff(app, new_api, "clinician", "doc2@example.test")
    # A clinician who is also the submitter: give them admin too.
    from preventvital.models import Role, User
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        u = s.scalar(select(User).where(User.email == "doc2@example.test"))
        u.roles.append(s.scalar(select(Role).where(Role.name == "admin")))
        s.commit()
    assert doc.post(ADMIN, real_like()).status_code == 201
    r = doc.post(f"{ADMIN}/test-governance-formula/versions/1/review",
                 {"decision": "approved", "approver_name": "Dr Self", "attestation": True})
    assert r.status_code == 403 and r.get_json()["code"] == "self_review_forbidden"


def test_synthetic_cannot_be_approved(app, new_api):
    admin = staff(app, new_api, "admin", "admin3@example.test")
    assert admin.post(ADMIN, synthetic()).status_code == 201
    doc = staff(app, new_api, "clinician", "doc3@example.test")
    r = doc.post(f"{ADMIN}/synthetic-demo-vital-score/versions/1/review",
                 {"decision": "approved", "approver_name": "Dr X", "attestation": True})
    assert r.status_code == 400 and r.get_json()["code"] == "synthetic_cannot_be_approved"


def test_synthetic_rejected_and_hidden_in_production(app, new_api, monkeypatch):
    store_config(app, synthetic())
    set_production(app, monkeypatch)
    admin = staff(app, new_api, "admin", "admin4@example.test")
    r = admin.post(ADMIN, synthetic(version=2))
    assert r.status_code == 400 and r.get_json()["code"] == "synthetic_rejected"
    assert admin.get(ADMIN).get_json()["configs"] == []


def test_import_with_approval_fields_rejected(app, new_api):
    admin = staff(app, new_api, "admin", "admin5@example.test")
    r = admin.post(ADMIN, {**real_like(), "approver_name": "Dr Fake", "status": "approved"})
    assert r.status_code == 400 and r.get_json()["code"] == "invalid_configuration"


@pytest.mark.parametrize("tamper,code", [
    ({"checksum": "0" * 64}, "checksum_mismatch"),
    ({"approver_name": None}, "approval_record_incomplete"),
    ({"synthetic": True}, "synthetic_configuration_refused"),
    ({"formula_id": "other-formula"}, "metadata_mismatch"),
])
def test_tampered_approved_configuration_refused(patient, app, new_api, tamper, code):
    submit_and_approve(app, new_api, real_like())
    confirm_report(patient, sample_date=recent())
    assert patient.get(SCORE).get_json()["status"] == "calculated"
    _db(app, update(ScoringConfigRecord).values(**tamper))
    body = patient.get(SCORE).get_json()
    assert body["status"] == "scoring_configuration_unavailable" and body["overall_score"] is None
    assert code in body["refused_configuration_codes"]


def test_config_content_tamper_refused(patient, app, new_api):
    submit_and_approve(app, new_api, real_like())
    with app.extensions["preventvital"].db.session_factory() as s:
        rec = s.scalars(select(ScoringConfigRecord)).one()
        changed = dict(rec.config)
        changed["domains"] = [{**d, "weight": "9"} for d in changed["domains"]]
        s.execute(update(ScoringConfigRecord).values(config=changed))      # past the application, in the database
        s.commit()
    body = patient.get(SCORE).get_json()
    assert "checksum_mismatch" in body["refused_configuration_codes"] and body["overall_score"] is None


def test_unapproved_expired_and_future_configs_refused(patient, app):
    store_config(app, real_like(), status="approved", approver_user_id="x", approver_name="Dr Fake")
    assert "approval_record_incomplete" in patient.get(SCORE).get_json()["refused_configuration_codes"]
    _db(app, update(ScoringConfigRecord).values(approval_date=ScoringConfigRecord.created_at,
                                                created_by="x"))
    assert "self_approval_refused" in patient.get(SCORE).get_json()["refused_configuration_codes"]
    store_config(app, real_like(version=2, effective_date="2099-01-01"), status="approved",
                 approver_user_id="y", approver_name="Dr Y")
    store_config(app, real_like(version=3, effective_date="2020-01-01", expiry_date="2021-01-01"),
                 status="approved", approver_user_id="y", approver_name="Dr Y")
    _db(app, update(ScoringConfigRecord).where(ScoringConfigRecord.version > 1)
        .values(approval_date=ScoringConfigRecord.created_at))
    codes = patient.get(SCORE).get_json()["refused_configuration_codes"]
    assert {"configuration_not_yet_effective", "configuration_expired"} <= set(codes)


def test_new_approval_retires_previous(app, new_api):
    submit_and_approve(app, new_api, real_like())
    submit_and_approve(app, new_api, real_like(version=2))
    status = {r.version: r.status for r in _rows(app, ScoringConfigRecord)}
    assert status == {1: "retired", 2: "approved"}


# ------------------------------------------------------------------ snapshots, history, reproducibility
def test_snapshot_versioning_history_and_reproduce(patient, app, new_api):
    demo_activate(app)
    confirm_report(patient, sample_date=recent(60))
    first = patient.get(SCORE).get_json()
    again = patient.get(SCORE).get_json()
    assert first["snapshot_id"] == again["snapshot_id"]  # unchanged inputs -> same snapshot
    confirm_report(patient, sample_date=recent(10), corrections={"hba1c": {"value": "7.0"}})
    second = patient.get(SCORE).get_json()
    assert second["snapshot_id"] != first["snapshot_id"] and second["overall_score"] != first["overall_score"]
    hist = patient.get(f"{SCORE}/history").get_json()
    assert [h["snapshot_status"] for h in hist["snapshots"]] == ["superseded", "current"]
    change = hist["snapshots"][1]["change_from_previous"]
    assert change["comparable"] is True and change["assessment"] is None and change["delta"]
    assert hist["trend_assessment"] is None and "not an assessment" in hist["change_note"]
    assert hist["snapshots"][1]["contributing_parameters"]
    for snap in hist["snapshots"]:
        rep = patient.get(f"{SCORE}/snapshots/{snap['snapshot_id']}/reproduce").get_json()
        assert rep["identical"] is True and rep["configuration_checksum_verified"] is True
    doms = patient.get(f"{SCORE}/domains").get_json()
    assert {d["domain_id"] for d in doms["domains"]} == {"metabolic", "heart", "liver_kidney", "nutrition"}
    assert len(doms["domain_history"]["metabolic"]) == 2


def test_changes_across_formula_versions_are_not_compared(patient, app):
    from preventvital.score import service
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    patient.get(SCORE)
    store_config(app, synthetic(version=2, recency={"policy": "latest_within_window", "max_age_days": 400}))
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        service.demo_activate(s, ext.cfg, "synthetic-demo-vital-score", 2)
        s.commit()
    patient.get(SCORE)
    change = patient.get(f"{SCORE}/history").get_json()["snapshots"][-1]["change_from_previous"]
    assert change == {"comparable": False, "reason": "different_formula_version", "delta": None, "assessment": None}


def test_snapshot_record_is_encrypted(patient, app):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    patient.get(SCORE)
    with app.extensions["preventvital"].db.engine.connect() as conn:
        raw = conn.exec_driver_sql("SELECT record FROM vital_score_snapshots").scalar()
    assert "hba1c" not in raw and "6.1" not in raw


def test_cross_user_access_denied(patient, app, new_api):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    sid = patient.get(SCORE).get_json()["snapshot_id"]
    other = new_api()
    consented(other)
    assert other.get(f"{SCORE}/snapshots/{sid}/reproduce").status_code == 404
    body = other.get(SCORE).get_json()
    assert body["status"] == "insufficient_data" and body["overall_score"] is None  # no data of their own
    assert all(s["snapshot_id"] != sid for s in other.get(f"{SCORE}/history").get_json()["snapshots"])


# ------------------------------------------------------------------ deletion, withdrawal, erasure
def test_lab_report_deletion_removes_derived_scores(patient, app):
    demo_activate(app)
    rid, _ = confirm_report(patient, sample_date=recent())
    patient.get(SCORE)
    assert _rows(app) and _rows(app, VitalScoreInput)
    assert patient.delete(f"/api/v1/labs/reports/{rid}").status_code in (200, 204)
    assert _rows(app) == [] and _rows(app, VitalScoreInput) == []
    body = patient.get(SCORE).get_json()
    assert body["overall_score"] is None and body["coverage"]["parameters_used"] == 0


def test_deleting_one_report_removes_all_snapshots_that_read_it(patient, app):
    demo_activate(app)
    rid1, _ = confirm_report(patient, sample_date=recent(60))
    patient.get(SCORE)
    confirm_report(patient, sample_date=recent(10), corrections={"hba1c": {"value": "7.0"}})
    patient.get(SCORE)
    assert len(_rows(app)) == 2
    patient.delete(f"/api/v1/labs/reports/{rid1}")
    assert _rows(app) == []  # both snapshots read report 1 (the second as an older candidate)


@pytest.mark.parametrize("purpose", ["lab_report_processing", "health_data_storage"])
def test_consent_withdrawal_erases_scores(patient, app, purpose):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    patient.get(SCORE)
    assert _rows(app)
    assert patient.post(f"/api/v1/me/consents/{purpose}/withdraw", {}).status_code == 200
    assert _rows(app) == []
    assert patient.get(SCORE).status_code == 403


def test_account_erasure_erases_scores(patient, app):
    demo_activate(app)
    confirm_report(patient, sample_date=recent())
    patient.get(SCORE)
    assert patient.post("/api/v1/me/deletion-requests", CONFIRM_DELETE).status_code == 202
    assert _rows(app) == [] and _rows(app, VitalScoreInput) == []


def test_score_content_not_logged_and_no_llm(patient, app, caplog, monkeypatch):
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
        assert patient.get(SCORE).status_code == 200
    assert "54.3" not in caplog.text and "61.0" not in caplog.text


def test_page_served(api):
    resp = api.client.get("/classic/vital-score")
    assert resp.status_code == 200 and b"vital_score.js" in resp.data
