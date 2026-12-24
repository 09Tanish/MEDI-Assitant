"""
Vital Score API (PR 5).

User endpoints (signed in, health_data_storage + lab_report_processing consent, own data only):
GET /api/v1/vital-score                                   current score, or scoring_configuration_unavailable
GET /api/v1/vital-score/history                           stored snapshots, oldest first, with comparable changes
GET /api/v1/vital-score/domains                           domain breakdown with per-domain history
GET /api/v1/vital-score/snapshots/<id>/reproduce          re-run the engine on a stored snapshot
GET /api/v1/vital-score/readiness                         whether a usable configuration exists (any signed-in user)

Governance:
GET  /api/v1/admin/score/configs                                     admin or clinician
POST /api/v1/admin/score/configs                                     admin: submit a DRAFT (never approved on import)
POST /api/v1/admin/score/configs/<formula_id>/versions/<v>/review    clinician only, never the submitter
POST /api/v1/admin/score/configs/<formula_id>/versions/<v>/retire    clinician or admin

Synthetic configurations are not accepted, listed or used in production.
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
from .models import ScoringConfigRecord


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _user():
    user = require_user()
    labs.require_consents(get_session(), user.id)
    rate_limit("vital_score", user.id)
    return user


def _err(exc: service.ScoreConfigError) -> ApiError:
    return ApiError(exc.status, exc.code, exc.message)


@bp.get("/vital-score")
def vital_score():
    user = _user()
    with transaction() as s:
        out = service.current_score(s, _cfg(), user.id)
    audit.record("vital_score.view", actor_user_id=user.id, target_type="vital_score",
                 target_id=out.get("snapshot_id"), details={"status": out["status"]})
    return jsonify(out)


@bp.get("/vital-score/history")
def vital_score_history():
    user = _user()
    s = get_session()
    try:
        out = service.history(s, _cfg(), user.id)
    finally:
        s.rollback()
    return jsonify(out)


@bp.get("/vital-score/domains")
def vital_score_domains():
    user = _user()
    with transaction() as s:
        out = service.domains(s, _cfg(), user.id)
    return jsonify(out)


@bp.get("/vital-score/snapshots/<snapshot_id>/reproduce")
def vital_score_reproduce(snapshot_id: str):
    user = _user()
    s = get_session()
    try:
        out = service.reproduce(s, _cfg(), user.id, snapshot_id)
    except ApiError:
        audit.record("authz.cross_user_denied", "denied", actor_user_id=user.id, target_type="vital_score",
                     target_id=snapshot_id)
        raise
    finally:
        s.rollback()
    return jsonify(out)


@bp.get("/vital-score/readiness")
@login_required
def vital_score_readiness():
    s = get_session()
    try:
        return jsonify(service.readiness(s, _cfg()))
    finally:
        s.rollback()


# ------------------------------------------------------------------ governance
@bp.get("/admin/score/configs")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_list_score_configs():
    s = get_session()
    q = select(ScoringConfigRecord).order_by(ScoringConfigRecord.formula_id, ScoringConfigRecord.version)
    if is_production(_cfg()):
        q = q.where(ScoringConfigRecord.synthetic.is_(False))
    out = [service.record_json(r) for r in s.scalars(q).all()]
    s.rollback()
    return jsonify({"configs": out, "environment": _cfg()["ENV_NAME"],
                    "synthetic_configurations_allowed": not is_production(_cfg())})


@bp.post("/admin/score/configs")
@roles_required(ROLE_ADMIN)
def admin_create_score_config():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Request body must be a JSON object.")
    try:
        with transaction() as s:
            out = service.record_json(service.create_draft(s, _cfg(), data, actor_user_id=user.id))
    except service.ScoreConfigError as exc:
        audit.record("vital_score.config.create", "failure", actor_user_id=user.id, details={"error_code": exc.code})
        raise _err(exc) from exc
    audit.record("vital_score.config.create", actor_user_id=user.id, target_type="scoring_config",
                 target_id=out["id"], details={"formula_id": out["formula_id"], "version": out["version"]})
    return jsonify({"config": out}), 201


@bp.post("/admin/score/configs/<formula_id>/versions/<int:version>/review")
@roles_required(ROLE_CLINICIAN)
def admin_review_score_config(formula_id: str, version: int):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"decision", "approver_name", "note", "attestation"}, {"decision", "approver_name"})
    if data.get("decision") == "approved" and data.get("attestation") is not True:
        raise ApiError(400, "attestation_required",
                       "Approving requires confirming that you have reviewed the scoring methodology and its sources "
                       "and are qualified to approve it.")
    note = data.get("note")
    if note is not None and (not isinstance(note, str) or len(note) > 1000):
        raise ApiError(400, "invalid_field", "Note must be text under 1000 characters.", fields=["note"])
    name = data.get("approver_name")
    if not isinstance(name, str) or len(name) > 200:
        raise ApiError(400, "invalid_field", "Enter your name and qualification.", fields=["approver_name"])
    try:
        with transaction() as s:
            out = service.record_json(service.review(s, _cfg(), formula_id, version, data.get("decision"),
                                                     approver_user_id=user.id, approver_name=name, note=note))
    except service.ScoreConfigError as exc:
        audit.record("vital_score.config.review", "failure", actor_user_id=user.id,
                     details={"error_code": exc.code, "formula_id": formula_id, "version": version})
        raise _err(exc) from exc
    audit.record("vital_score.config.review", actor_user_id=user.id, target_type="scoring_config",
                 target_id=out["id"], details={"formula_id": formula_id, "version": version,
                                               "decision": out["status"]})
    return jsonify({"config": out})


@bp.post("/admin/score/configs/<formula_id>/versions/<int:version>/retire")
@roles_required(ROLE_CLINICIAN, ROLE_ADMIN)
def admin_retire_score_config(formula_id: str, version: int):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    try:
        with transaction() as s:
            out = service.record_json(service.retire(s, formula_id, version, actor_user_id=user.id))
    except service.ScoreConfigError as exc:
        raise _err(exc) from exc
    audit.record("vital_score.config.retire", actor_user_id=user.id, target_type="scoring_config",
                 target_id=out["id"], details={"formula_id": formula_id, "version": version})
    return jsonify({"config": out})
