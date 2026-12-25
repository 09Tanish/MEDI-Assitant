"""Clinical release gates (Phase 9B): enforcement in production, roles, attestation, independence, staleness."""

from __future__ import annotations

import re

import pytest

from preventvital.assurance import gates, registry
from tests.assurance.conftest import ADMIN, A, gate_body
from tests.assurance.helpers import dual_approve, pass_all_gates
from tests.interpretation.conftest import staff
from tests.score.conftest import real_like, recent, store_config


def _approved_score(flask_app):
    store_config(flask_app, real_like(effective_date=recent()), status="approved", approver_user_id="synthetic-a",
                 approver_name="Synthetic Approver", approval_date=__import__("preventvital.core.db",
                                                                            fromlist=["utcnow"]).utcnow(),
                 created_by="synthetic-b")


def _two_reviews(flask_app):
    from sqlalchemy import select

    from preventvital.score.models import ScoringConfigRecord
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        key = s.scalar(select(ScoringConfigRecord.formula_id))
    dual_approve(flask_app, "score_config", key)


def _active(flask_app):
    from preventvital.score import service
    ext = flask_app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        return service.active_config(s, ext.cfg)


def test_production_refuses_approved_score_until_every_gate_passes(app, monkeypatch):
    _approved_score(app)
    active, refused = _active(app)
    assert active is not None and active.mode == "approved"  # development: governed by approval only
    monkeypatch.setitem(app.extensions["preventvital"].cfg, "ENV_NAME", "production")
    active, refused = _active(app)
    assert active is None and "dual_approval_missing" in refused        # RB-2: one approver is not enough
    _two_reviews(app)
    active, refused = _active(app)
    assert active is None and "release_gate_not_passed" in refused
    pass_all_gates(app, "vital_score")
    active, refused = _active(app)
    assert active is not None and active.mode == "approved"


def test_one_missing_gate_keeps_the_capability_refused(app, monkeypatch):
    from preventvital.assurance.models import ReleaseGateDecision
    _approved_score(app)
    _two_reviews(app)
    pass_all_gates(app, "vital_score")
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        s.add(ReleaseGateDecision(capability_id="vital_score", gate_id="authorization", decision="revoked",
                                  capability_fingerprint=registry.get().capability_fingerprint("vital_score"),
                                  evidence_ref="x", rationale="SYNTHETIC revoke", decided_by="synthetic-z",
                                  decider_name="Z", decider_role="admin", attested=True))
        s.commit()
    monkeypatch.setitem(ext.cfg, "ENV_NAME", "production")
    assert _active(app)[0] is None


def test_decisions_for_an_older_capability_definition_are_stale(app, monkeypatch):
    _approved_score(app)
    _two_reviews(app)
    pass_all_gates(app, "vital_score")
    ext = app.extensions["preventvital"]
    monkeypatch.setitem(ext.cfg, "ENV_NAME", "production")
    assert _active(app)[0] is not None
    monkeypatch.setattr(registry.Registry, "capability_fingerprint", lambda self, cid: "changed-definition")
    with ext.db.session_factory() as s:
        st = gates.capability_status(s, "vital_score")
    assert {g["status"] for g in st["gates"]} == {"stale"}
    assert _active(app)[0] is None


@pytest.mark.parametrize("cap", ["health_risk_rules", "preventive_program_matching", "lab_interpretation_rules",
                                 "vital_score"])
def test_every_runtime_gated_capability_is_refused_in_production(app, cap):
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        assert gates.release_problem(s, {**ext.cfg, "ENV_NAME": "production"}, cap) == "release_gate_not_passed"
        assert gates.release_problem(s, ext.cfg, cap) is None


@pytest.mark.parametrize("cap,code", [("diagnostic_output", "capability_prohibited_by_intended_use"),
                                      ("medication_advice", "capability_prohibited_by_intended_use"),
                                      ("who_cvd_risk_estimate", "capability_not_implemented"),
                                      ("no_such_capability", "unknown_capability")])
def test_prohibited_unimplemented_and_unknown_capabilities_are_always_refused(app, cap, code):
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        assert gates.release_problem(s, ext.cfg, cap) == code
        assert gates.release_problem(s, {**ext.cfg, "ENV_NAME": "production"}, cap) == code


def test_emergency_safety_net_is_never_switched_off_by_missing_gates(app):
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        assert gates.release_problem(s, {**ext.cfg, "ENV_NAME": "production"}, "emergency_signposting") is None


def test_gate_decisions_need_the_catalogue_role_and_attestation(app, new_api, api):
    doc = staff(app, new_api, "clinician", "doc@example.test")
    adm = staff(app, new_api, "admin", "adm@example.test")
    assert doc.post(f"{ADMIN}/gates", gate_body()).status_code == 201
    r = adm.post(f"{ADMIN}/gates", gate_body(gate="safety_assessment"))
    assert r.status_code == 403 and r.get_json()["code"] == "wrong_decider_role"
    r = doc.post(f"{ADMIN}/gates", gate_body(gate="safety_assessment", attestation=False))
    assert r.status_code == 400 and r.get_json()["code"] == "attestation_required"
    r = doc.post(f"{ADMIN}/gates", gate_body(gate="safety_assessment", evidence_ref=" "))
    assert r.status_code == 400
    api.register()
    assert api.post(f"{ADMIN}/gates", gate_body()).status_code == 403
    assert new_api().post(f"{ADMIN}/gates", gate_body()).status_code == 401


def test_independent_gates_need_a_different_decider(app, new_api):
    doc = staff(app, new_api, "clinician", "doc1@example.test")
    assert doc.post(f"{ADMIN}/gates", gate_body(gate="evidence_review")).status_code == 201
    r = doc.post(f"{ADMIN}/gates", gate_body(gate="independent_clinical_validation"))
    assert r.status_code == 403 and r.get_json()["code"] == "independence_required"
    other = staff(app, new_api, "clinician", "doc2@example.test")
    assert other.post(f"{ADMIN}/gates", gate_body(gate="independent_clinical_validation")).status_code == 201


def test_prohibited_capability_cannot_be_gated_and_unknown_gate_rejected(app, new_api):
    doc = staff(app, new_api, "clinician", "doc3@example.test")
    r = doc.post(f"{ADMIN}/gates", gate_body(capability="diagnostic_output"))
    assert r.status_code == 409
    assert doc.post(f"{ADMIN}/gates", gate_body(gate="made_up_gate")).status_code == 400
    assert doc.post(f"{ADMIN}/gates", gate_body(capability="nope")).status_code == 404
    assert doc.post(f"{ADMIN}/gates", gate_body(decision="approved")).status_code == 400


def test_public_release_status_shows_no_decider_identities(app, new_api, api):
    doc = staff(app, new_api, "clinician", "doc4@example.test")
    doc.post(f"{ADMIN}/gates", gate_body())
    body = api.get(f"{A}/release-status").get_json()
    vs = next(c for c in body["capabilities"] if c["capability"] == "vital_score")
    assert any(g["status"] == "passed" for g in vs["gates"])
    assert "Synthetic Reviewer" not in str(body)
    detail = doc.get(f"{ADMIN}/gates/vital_score").get_json()
    assert "Synthetic Reviewer (test)" in str(detail)


def test_gate_decisions_are_audited(app, new_api):
    from sqlalchemy import select

    from preventvital.models import AuditEvent
    doc = staff(app, new_api, "clinician", "doc5@example.test")
    doc.post(f"{ADMIN}/gates", gate_body())
    with app.extensions["preventvital"].db.session_factory() as s:
        ev = s.scalars(select(AuditEvent).where(AuditEvent.action == "assurance.gate.decision")).all()
    assert ev and ev[-1].details["capability"] == "vital_score" and ev[-1].details["gate"] == "evidence_review"


def test_no_code_path_records_gate_decisions_automatically():
    """Only the authenticated API writes ReleaseGateDecision rows (tests use an explicit synthetic helper)."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / "preventvital"
    writers = [p for p in root.rglob("*.py")
               if re.search(r"(?<!class )ReleaseGateDecision\(", p.read_text(encoding="utf-8"))]
    assert [p.name for p in writers] == ["gates.py"]
