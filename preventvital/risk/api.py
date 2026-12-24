"""
Health Risk Engine API (PR 6).

Patient endpoints (signed in, health_data_storage + lab_report_processing consent, own data only):
GET /api/v1/risks                         evaluate all usable rules now (stored when anything changed)
GET /api/v1/risks/history                 stored evaluations, oldest first
GET /api/v1/risks/<id>                    one stored evaluation
GET /api/v1/risks/<id>/reproduce          re-run the engine on a stored evaluation
GET /api/v1/risks/readiness               which categories have usable rules (any signed-in user)

Governance (shared rules with PR 4 / PR 5):
GET  /api/v1/admin/risk/rules                                    admin or clinician
POST /api/v1/admin/risk/rules                                    admin: submit a DRAFT
POST /api/v1/admin/risk/rules/<rule_id>/versions/<v>/review      clinician only, never the submitter
POST /api/v1/admin/risk/rules/<rule_id>/versions/<v>/retire      clinician or admin
"""

from __future__ import annotations

from flask import current_app, jsonify, request
from sqlalchemy import select

from ..api import bp, rate_limit
from ..core.environment import is_production
from ..core import audit
from ..core.authz import login_required, require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..labs import service as labs
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN
from . import service
from .models import RiskRuleRecord


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _user():
    user = require_user()
    labs.require_consents(get_session(), user.id)
    rate_limit("risk", user.id)
    return user


def _err(exc: service.RiskConfigError) -> ApiError:
    return ApiError(exc.status, exc.code, exc.message)


@bp.get("/risks")
def risks():
    user = _user()
    with transaction() as s:
        out = service.evaluate(s, _cfg(), user.id)
    audit.record("risk.view", actor_user_id=user.id, target_type="risk_evaluation",
                 target_id=out.get("evaluation_id"), details={"status": out["status"]})
    return jsonify(out)


@bp.get("/risks/readiness")
@login_required
def risks_readiness():
    s = get_session()
    try:
        return jsonify(service.readiness(s, _cfg()))
    finally:
        s.rollback()


@bp.get("/risks/history")
def risks_history():
    user = _user()
    s = get_session()
    try:
        return jsonify(service.history(s, _cfg(), user.id))
    finally:
        s.rollback()


def _owned(fn, evaluation_id: str, user):
    s = get_session()
    try:
        return fn(s, _cfg(), user.id, evaluation_id)
    except ApiError:
        audit.record("authz.cross_user_denied", "denied", actor_user_id=user.id, target_type="risk_evaluation",
                     target_id=evaluation_id)
        raise
    finally:
        s.rollback()


@bp.get("/risks/<evaluation_id>")
def risk_evaluation(evaluation_id: str):
    user = _user()
    return jsonify(_owned(service.get_evaluation, evaluation_id, user))


@bp.get("/risks/<evaluation_id>/reproduce")
def risk_reproduce(evaluation_id: str):
    user = _user()
    return jsonify(_owned(service.reproduce, evaluation_id, user))


# ------------------------------------------------------------------ governance
@bp.get("/admin/risk/rules")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_list_risk_rules():
    s = get_session()
    q = select(RiskRuleRecord).order_by(RiskRuleRecord.category, RiskRuleRecord.rule_id, RiskRuleRecord.version)
    if is_production(_cfg()):
        q = q.where(RiskRuleRecord.synthetic.is_(False))
    out = [service.record_json(r) for r in s.scalars(q).all()]
    s.rollback()
    return jsonify({"rules": out, "environment": _cfg()["ENV_NAME"],
                    "synthetic_rules_allowed": not is_production(_cfg())})


@bp.post("/admin/risk/rules")
@roles_required(ROLE_ADMIN)
def admin_create_risk_rule():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Request body must be a JSON object.")
    try:
        with transaction() as s:
            out = service.record_json(service.create_draft(s, _cfg(), data, actor_user_id=user.id))
    except service.RiskConfigError as exc:
        audit.record("risk.rule.create", "failure", actor_user_id=user.id, details={"error_code": exc.code})
        raise _err(exc) from exc
    audit.record("risk.rule.create", actor_user_id=user.id, target_type="risk_rule", target_id=out["id"],
                 details={"rule_id": out["rule_id"], "version": out["version"], "kind": out["category"]})
    return jsonify({"rule": out}), 201


@bp.post("/admin/risk/rules/<rule_id>/versions/<int:version>/review")
@roles_required(ROLE_CLINICIAN)
def admin_review_risk_rule(rule_id: str, version: int):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"decision", "approver_name", "note", "attestation"}, {"decision", "approver_name"})
    if data.get("decision") == "approved" and data.get("attestation") is not True:
        raise ApiError(400, "attestation_required",
                       "Approving requires confirming that you have reviewed the rule, its sources and follow-up "
                       "guidance, and are qualified to approve it.")
    note = data.get("note")
    if note is not None and (not isinstance(note, str) or len(note) > 1000):
        raise ApiError(400, "invalid_field", "Note must be text under 1000 characters.", fields=["note"])
    name = data.get("approver_name")
    if not isinstance(name, str) or len(name) > 200:
        raise ApiError(400, "invalid_field", "Enter your name and qualification.", fields=["approver_name"])
    try:
        with transaction() as s:
            out = service.record_json(service.review(s, _cfg(), rule_id, version, data.get("decision"),
                                                     approver_user_id=user.id, approver_name=name, note=note))
    except service.RiskConfigError as exc:
        audit.record("risk.rule.review", "failure", actor_user_id=user.id,
                     details={"error_code": exc.code, "rule_id": rule_id, "version": version})
        raise _err(exc) from exc
    audit.record("risk.rule.review", actor_user_id=user.id, target_type="risk_rule", target_id=out["id"],
                 details={"rule_id": rule_id, "version": version, "decision": out["status"]})
    return jsonify({"rule": out})


@bp.post("/admin/risk/rules/<rule_id>/versions/<int:version>/retire")
@roles_required(ROLE_CLINICIAN, ROLE_ADMIN)
def admin_retire_risk_rule(rule_id: str, version: int):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    try:
        with transaction() as s:
            out = service.record_json(service.retire(s, rule_id, version, actor_user_id=user.id))
    except service.RiskConfigError as exc:
        raise _err(exc) from exc
    audit.record("risk.rule.retire", actor_user_id=user.id, target_type="risk_rule", target_id=out["id"],
                 details={"rule_id": rule_id, "version": version})
    return jsonify({"rule": out})
