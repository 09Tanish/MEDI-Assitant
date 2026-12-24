"""
Clinical rule configuration API (PR 4).

GET  /api/v1/clinical/readiness                                   any signed-in user
GET  /api/v1/admin/clinical/rules                                  admin or clinician
POST /api/v1/admin/clinical/rules                                  admin: submit a DRAFT (never approved on import)
POST /api/v1/admin/clinical/rules/<rule_id>/versions/<v>/review    clinician only: approve or reject a draft
POST /api/v1/admin/clinical/rules/<rule_id>/versions/<v>/retire    clinician or admin

Approval identity is the authenticated clinician account plus the name and
qualification that clinician enters; it cannot be supplied in the configuration.
"""

from __future__ import annotations

from flask import current_app, jsonify, request
from sqlalchemy import select

from ..api import bp, rate_limit
from ..core import audit
from ..core.authz import login_required, require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN
from . import service
from .models import ClinicalRuleRecord


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _err(exc: service.ClinicalConfigError) -> ApiError:
    return ApiError(exc.status, exc.code, exc.message)


@bp.get("/clinical/readiness")
@login_required
def clinical_readiness():
    s = get_session()
    try:
        return jsonify(service.readiness(s, _cfg()))
    finally:
        s.rollback()


@bp.get("/admin/clinical/rules")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_list_rules():
    s = get_session()
    rows = s.scalars(select(ClinicalRuleRecord).order_by(ClinicalRuleRecord.rule_id, ClinicalRuleRecord.version)).all()
    out = [service.record_json(r) for r in rows]
    s.rollback()
    return jsonify(
        {"rules": out, "environment": _cfg()["ENV_NAME"], "synthetic_rules_allowed": not service.is_production(_cfg())}
    )


@bp.post("/admin/clinical/rules")
@roles_required(ROLE_ADMIN)
def admin_create_rule():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Request body must be a JSON object.")
    try:
        with transaction() as s:
            rec = service.create_draft(s, _cfg(), data, actor_user_id=user.id)
            out = service.record_json(rec)
    except service.ClinicalConfigError as exc:
        audit.record("clinical.rule.create", "failure", actor_user_id=user.id, details={"error_code": exc.code})
        raise _err(exc) from exc
    audit.record(
        "clinical.rule.create",
        actor_user_id=user.id,
        target_type="clinical_rule",
        target_id=out["id"],
        details={"rule_id": out["rule_id"], "version": out["version"], "kind": out["kind"]},
    )
    return jsonify({"rule": out}), 201


@bp.post("/admin/clinical/rules/<rule_id>/versions/<int:version>/review")
@roles_required(ROLE_CLINICIAN)
def admin_review_rule(rule_id: str, version: int):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"decision", "approver_name", "note", "attestation"}, {"decision", "approver_name"})
    if data.get("decision") == "approved" and data.get("attestation") is not True:
        raise ApiError(
            400,
            "attestation_required",
            "Approving requires confirming that you have reviewed the "
            "configuration and its sources and are qualified to approve it.",
        )
    note = data.get("note")
    if note is not None and (not isinstance(note, str) or len(note) > 1000):
        raise ApiError(400, "invalid_field", "Note must be text under 1000 characters.", fields=["note"])
    name = data.get("approver_name")
    if not isinstance(name, str) or len(name) > 200:
        raise ApiError(400, "invalid_field", "Enter your name and qualification.", fields=["approver_name"])
    try:
        with transaction() as s:
            rec = service.review(
                s,
                _cfg(),
                rule_id,
                version,
                data.get("decision"),
                approver_user_id=user.id,
                approver_name=name.strip(),
                note=note,
            )
            out = service.record_json(rec)
    except service.ClinicalConfigError as exc:
        audit.record(
            "clinical.rule.review",
            "failure",
            actor_user_id=user.id,
            details={"error_code": exc.code, "rule_id": rule_id, "version": version},
        )
        raise _err(exc) from exc
    audit.record(
        "clinical.rule.review",
        actor_user_id=user.id,
        target_type="clinical_rule",
        target_id=out["id"],
        details={"rule_id": rule_id, "version": version, "decision": out["status"]},
    )
    return jsonify({"rule": out})


@bp.post("/admin/clinical/rules/<rule_id>/versions/<int:version>/retire")
@roles_required(ROLE_CLINICIAN, ROLE_ADMIN)
def admin_retire_rule(rule_id: str, version: int):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    try:
        with transaction() as s:
            out = service.record_json(service.retire(s, rule_id, version, actor_user_id=user.id))
    except service.ClinicalConfigError as exc:
        raise _err(exc) from exc
    audit.record(
        "clinical.rule.retire",
        actor_user_id=user.id,
        target_type="clinical_rule",
        target_id=out["id"],
        details={"rule_id": rule_id, "version": version},
    )
    return jsonify({"rule": out})
