"""Clinical rule governance: validation, review workflow, roles, production refusal of synthetic rules."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from sqlalchemy import select, update

from preventvital.clinical import service as clinical
from preventvital.clinical.models import ClinicalRuleRecord
from preventvital.clinical.schema import parse_config
from tests.interpretation.conftest import (ADMIN, SYNTHETIC_BORDERLINE, SYNTHETIC_CRITICAL, consented, rule, staff,
                                           submit_and_approve)

PROD = {"ENV_NAME": "production"}
DEV = {"ENV_NAME": "development"}


def _session(flask_app):
    return flask_app.extensions["preventvital"].db.session_factory()


# ------------------------------------------------------------------ schema
@pytest.mark.parametrize("changes,fragment", [
    ({"source_references": []}, "source_references"),
    ({"limitations": []}, "limitations"),
    ({"test_id": "made_up_test"}, "test_id"),
    ({"unit": "furlongs"}, "unit"),
    ({"critical_high": 103}, "valid string"),                  # thresholds must be explicit decimal strings
    ({"critical_high": None}, "needs critical_low or critical_high"),
    ({"synthetic": False}, "synthetic"),                       # synthetic- prefix without the flag
    ({"rule_id": "Bad Id!"}, "rule_id"),
    ({"bands": [{"label": "x", "low": "1"}]}, "bands"),       # critical rules carry thresholds only
    ({"population": {}}, "description"),
    ({"effective_date": "soon"}, "effective_date"),
])
def test_invalid_configurations_are_rejected(changes, fragment):
    with pytest.raises(ValueError) as exc:
        parse_config(rule(SYNTHETIC_CRITICAL, **changes))
    assert fragment in str(exc.value)


@pytest.mark.parametrize("key", ["review_status", "status", "approver", "approved_by", "approval_date", "approved"])
def test_approval_identity_cannot_be_imported(key):
    with pytest.raises(ValueError):
        parse_config(rule(SYNTHETIC_CRITICAL, **{key: "approved"}))


def test_required_governance_fields_are_present():
    conf = parse_config(SYNTHETIC_BORDERLINE)
    for field in ("rule_id", "version", "source_references", "effective_date", "population", "test_id", "unit",
                  "limitations"):
        assert getattr(conf, field) not in (None, [], "")


# ------------------------------------------------------------------ workflow (service)
def test_draft_review_retire_lifecycle(app):
    with _session(app) as s:
        rec = clinical.create_draft(s, DEV, rule(SYNTHETIC_CRITICAL), actor_user_id="admin-1")
        assert rec.status == "draft" and rec.approver_name is None
        assert clinical.active_rules(s, DEV, "glucose_fasting")[0] == []          # drafts are never used
        with pytest.raises(clinical.ClinicalConfigError) as exc:
            clinical.review(s, DEV, rec.rule_id, 1, "approved", approver_user_id="admin-1", approver_name="X")
        assert exc.value.code == "self_review_forbidden"
        clinical.review(s, DEV, rec.rule_id, 1, "approved", approver_user_id="doc-1", approver_name="Dr Synthetic")
        active, _ = clinical.active_rules(s, DEV, "glucose_fasting")
        assert [(a.rule_id, a.version, a.approver_name) for a in active] == [(rec.rule_id, 1, "Dr Synthetic")]
        with pytest.raises(clinical.ClinicalConfigError) as exc:
            clinical.review(s, DEV, rec.rule_id, 1, "rejected", approver_user_id="doc-1", approver_name="Dr S")
        assert exc.value.code == "not_draft"
        # A new version supersedes (retires) the previous approved one.
        clinical.create_draft(s, DEV, rule(SYNTHETIC_CRITICAL, version=2, critical_high="110"), actor_user_id="a")
        clinical.review(s, DEV, rec.rule_id, 2, "approved", approver_user_id="doc-1", approver_name="Dr Synthetic")
        assert [a.version for a in clinical.active_rules(s, DEV, "glucose_fasting")[0]] == [2]
        assert clinical.get_record(s, rec.rule_id, 1).status == "retired"
        clinical.retire(s, rec.rule_id, 2, actor_user_id="doc-1")
        assert clinical.active_rules(s, DEV, "glucose_fasting")[0] == []
        with pytest.raises(clinical.ClinicalConfigError) as exc:
            clinical.create_draft(s, DEV, rule(SYNTHETIC_CRITICAL), actor_user_id="a")
        assert exc.value.status == 409


def test_rejected_and_future_rules_are_not_used(app):
    future = (date.today() + timedelta(days=30)).isoformat()
    with _session(app) as s:
        clinical.create_draft(s, DEV, rule(SYNTHETIC_CRITICAL), actor_user_id="a")
        clinical.review(s, DEV, SYNTHETIC_CRITICAL["rule_id"], 1, "rejected", approver_user_id="d",
                        approver_name="Dr S")
        clinical.create_draft(s, DEV, rule(SYNTHETIC_BORDERLINE, effective_date=future), actor_user_id="a")
        clinical.review(s, DEV, SYNTHETIC_BORDERLINE["rule_id"], 1, "approved", approver_user_id="d",
                        approver_name="Dr S")
        assert clinical.active_rules(s, DEV, "glucose_fasting") == ([], [])
        rules, refused = clinical.active_rules(s, DEV, "hba1c")
        assert rules == [] and refused == ["rule_not_yet_effective"]


def test_production_rejects_synthetic_configurations(app):
    with _session(app) as s:
        with pytest.raises(clinical.ClinicalConfigError) as exc:
            clinical.create_draft(s, PROD, rule(SYNTHETIC_CRITICAL), actor_user_id="a")
        assert exc.value.code == "synthetic_rejected"
        # A synthetic rule approved elsewhere (e.g. a copied database) is never usable in production.
        clinical.create_draft(s, DEV, rule(SYNTHETIC_CRITICAL), actor_user_id="a")
        with pytest.raises(clinical.ClinicalConfigError):
            clinical.review(s, PROD, SYNTHETIC_CRITICAL["rule_id"], 1, "approved", approver_user_id="d",
                            approver_name="Dr S")
        clinical.review(s, DEV, SYNTHETIC_CRITICAL["rule_id"], 1, "approved", approver_user_id="d",
                        approver_name="Dr S")
        assert len(clinical.active_rules(s, DEV, "glucose_fasting")[0]) == 1
        rules, refused = clinical.active_rules(s, PROD, "glucose_fasting")
        assert rules == [] and refused == ["synthetic_rule_refused_in_production"]
        ready = clinical.readiness(s, PROD)
        glucose = next(t for t in ready["tests"] if t["test_id"] == "glucose_fasting")
        assert glucose["critical_value_screening"] == "clinical_configuration_unavailable"
        assert ready["synthetic_rules_allowed"] is False


def test_tampered_or_incomplete_approved_rows_are_refused(app):
    with _session(app) as s:
        clinical.create_draft(s, DEV, rule(SYNTHETIC_CRITICAL), actor_user_id="a")
        rec = clinical.review(s, DEV, SYNTHETIC_CRITICAL["rule_id"], 1, "approved", approver_user_id="d",
                              approver_name="Dr S")
        def edit(**values):                                               # edited outside the workflow
            s.execute(update(ClinicalRuleRecord).values(**values).execution_options(synchronize_session=False))
            s.expire_all()
        edit(config={**rec.config, "critical_high": "1"})
        rules, refused = clinical.active_rules(s, DEV, "glucose_fasting")
        assert rules == [] and refused == ["checksum_mismatch"]
        edit(config=parse_config(rule(SYNTHETIC_CRITICAL)).model_dump(mode="json"), approver_name=None)     # no name
        assert clinical.active_rules(s, DEV, "glucose_fasting") == ([], ["approval_record_incomplete"])


def test_no_rules_are_shipped(app):
    with _session(app) as s:
        assert s.scalars(select(ClinicalRuleRecord)).all() == []
        ready = clinical.readiness(s, DEV)
    assert ready["approved_rules_available"] is False
    assert all(t["critical_value_screening"] == "clinical_configuration_unavailable" for t in ready["tests"])


# ------------------------------------------------------------------ API and roles
def test_rule_api_role_enforcement(app, api, new_api):
    consented(api, "patient@example.test")
    assert api.post(ADMIN, rule(SYNTHETIC_CRITICAL)).status_code == 403             # patients
    assert api.get(ADMIN).status_code == 403
    assert new_api().get(ADMIN).status_code == 401                                  # anonymous
    admin = staff(app, new_api, "admin", "admin@example.test")
    doc = staff(app, new_api, "clinician", "doc@example.test")
    assert doc.post(ADMIN, rule(SYNTHETIC_CRITICAL)).status_code == 403             # clinicians review only
    resp = admin.post(ADMIN, rule(SYNTHETIC_CRITICAL))
    assert resp.status_code == 201 and resp.get_json()["rule"]["status"] == "draft"
    bad = admin.post(ADMIN, rule(SYNTHETIC_CRITICAL, rule_id="synthetic-x", approved_by="Dr Fake"))
    assert bad.status_code == 400 and bad.get_json()["code"] == "invalid_configuration"
    url = f"{ADMIN}/{SYNTHETIC_CRITICAL['rule_id']}/versions/1/review"
    body = {"decision": "approved", "approver_name": "Synthetic Reviewer"}
    assert admin.post(url, {**body, "attestation": True}).status_code == 403        # admins cannot approve
    assert doc.post(url, body).get_json()["code"] == "attestation_required"
    resp = doc.post(url, {**body, "attestation": True})
    assert resp.status_code == 200
    out = resp.get_json()["rule"]
    assert out["status"] == "approved" and out["approver_name"] == "Synthetic Reviewer"
    assert out["approver_user_id"] and out["approval_date"]
    listed = doc.get(ADMIN).get_json()["rules"]
    assert [r["status"] for r in listed] == ["approved"]
    assert api.get("/api/v1/clinical/readiness").status_code == 200
    assert new_api().get("/api/v1/clinical/readiness").status_code == 401
    retire = f"{ADMIN}/{SYNTHETIC_CRITICAL['rule_id']}/versions/1/retire"
    assert api.post(retire).status_code == 403
    assert admin.post(retire).get_json()["rule"]["status"] == "retired"


def test_clinician_cannot_approve_own_submission(app, new_api):
    both = staff(app, new_api, "admin", "both@example.test")
    with _session(app) as s:
        from preventvital.models import Role, User
        user = s.scalar(select(User).where(User.email == "both@example.test"))
        user.roles.append(s.scalar(select(Role).where(Role.name == "clinician")))
        s.commit()
    assert both.post(ADMIN, rule(SYNTHETIC_CRITICAL)).status_code == 201
    resp = both.post(f"{ADMIN}/{SYNTHETIC_CRITICAL['rule_id']}/versions/1/review",
                     {"decision": "approved", "approver_name": "Self", "attestation": True})
    assert resp.status_code == 403 and resp.get_json()["code"] == "self_review_forbidden"


def test_production_api_rejects_synthetic(app, new_api, monkeypatch):
    # The production flag is what the governance code reads; other production settings are out of scope here.
    monkeypatch.setitem(app.extensions["preventvital"].cfg, "ENV_NAME", "production")
    admin = staff(app, new_api, "admin", "prod-admin@example.test")
    resp = admin.post(ADMIN, rule(SYNTHETIC_CRITICAL))
    assert resp.status_code == 400 and resp.get_json()["code"] == "synthetic_rejected"
    ready = admin.get("/api/v1/clinical/readiness").get_json()
    assert ready["environment"] == "production" and ready["synthetic_rules_allowed"] is False


def test_cli_imports_drafts_only(app, tmp_path):
    path = tmp_path / "rules.json"
    path.write_text(json.dumps([rule(SYNTHETIC_CRITICAL), rule(SYNTHETIC_BORDERLINE, approved_by="Dr Fake")]))
    runner = app.test_cli_runner()
    out = runner.invoke(args=["preventvital", "clinical", "import", str(path)])
    assert out.exit_code == 1
    assert "draft  synthetic-test-glucose-critical v1" in out.output and "REJECTED" in out.output
    listing = runner.invoke(args=["preventvital", "clinical", "list"]).output
    assert "draft SYNTHETIC" in listing and "approved" not in listing
    ready = runner.invoke(args=["preventvital", "clinical", "readiness"]).output
    assert "No clinical rules are shipped" in ready and "clinical_configuration_unavailable" in ready
    assert "approve" not in " ".join(c for c in app.cli.commands["preventvital"].commands["clinical"].commands)


def test_approval_through_helper(app, new_api):
    submit_and_approve(app, new_api, rule(SYNTHETIC_CRITICAL))
    with _session(app) as s:
        assert len(clinical.active_rules(s, DEV, "glucose_fasting")[0]) == 1
