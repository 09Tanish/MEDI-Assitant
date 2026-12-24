"""
Preventive program API (PR 7).

Public (no personal data, anonymous allowed):
GET    /api/v1/programs                                 approved (or, outside production, demonstration) programs
Signed in:
GET    /api/v1/programs/readiness                       configuration status
Signed in + health_data_storage + lab_report_processing consent, own data only:
GET    /api/v1/programs/recommendations[?interests=a,b]  eligibility, interest match, primary selection
GET    /api/v1/programs/evaluations/<id>/reproduce      re-run a stored eligibility run
Signed in + health_data_storage consent, own data only (enrollment never happens automatically):
GET    /api/v1/programs/enrollments
POST   /api/v1/programs/enrollments                     {"program_id", "confirm": true, "goals"?}
PATCH  /api/v1/programs/enrollments/<id>                {"action": "pause|resume|leave"} and/or {"goals"}
DELETE /api/v1/programs/enrollments/<id>                delete the participation and its activity records
GET    /api/v1/programs/enrollments/<id>/progress
POST   /api/v1/programs/enrollments/<id>/activities     {"activity_id", "note"?, "goal_status"?}

Governance (shared rules with PR 4-6), <kind> is `configs` (programs) or `policies` (prioritization):
GET  /api/v1/admin/programs/<kind>                                   admin or clinician
POST /api/v1/admin/programs/<kind>                                   admin: submit a DRAFT
POST /api/v1/admin/programs/<kind>/<key>/versions/<v>/review         clinician only, never the submitter
POST /api/v1/admin/programs/<kind>/<key>/versions/<v>/retire         clinician or admin
"""

from __future__ import annotations

import re

from flask import current_app, jsonify, request
from sqlalchemy import select

from ..api import bp, client_ip, rate_limit
from ..core.environment import is_production
from ..consent.service import has_consent
from ..core import audit
from ..core.authz import login_required, require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..labs import service as labs
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN
from . import service

_KINDS = {"configs": "program", "policies": "policy"}
_TOPIC = re.compile(r"^[a-z][a-z0-9_]{1,39}$")


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _lab_user():
    user = require_user()
    labs.require_consents(get_session(), user.id)
    rate_limit("programs", user.id)
    return user


def _storage_user():
    user = require_user()
    if not has_consent(get_session(), user.id, "health_data_storage"):
        raise ApiError(403, "consent_required", "Consent to store health information is required to take part in "
                                                "programs.", missing_consents=["health_data_storage"])
    rate_limit("programs", user.id)
    return user


def _interests() -> list[str]:
    raw = request.args.get("interests", "")
    topics = [t.strip() for t in raw.split(",") if t.strip()]
    if len(topics) > 10 or not all(_TOPIC.match(t) for t in topics):
        raise ApiError(400, "invalid_field", "interests must be up to 10 topic ids.", fields=["interests"])
    return topics


@bp.get("/programs")
def programs_catalogue():
    rate_limit("programs_public", client_ip())
    s = get_session()
    try:
        return jsonify(service.catalogue(s, _cfg()))
    finally:
        s.rollback()


@bp.get("/programs/readiness")
@login_required
def programs_readiness():
    s = get_session()
    try:
        return jsonify(service.readiness(s, _cfg()))
    finally:
        s.rollback()


@bp.get("/programs/recommendations")
def programs_recommendations():
    user = _lab_user()
    interests = _interests()
    with transaction() as s:
        out = service.recommendations(s, _cfg(), user.id, interests)
    audit.record("program.recommendations.view", actor_user_id=user.id, target_type="program_evaluation",
                 target_id=out.get("evaluation_id"), details={"status": out["status"]})
    return jsonify(out)


def _denied(target_type: str, target_id: str, user) -> None:
    audit.record("authz.cross_user_denied", "denied", actor_user_id=user.id, target_type=target_type,
                 target_id=target_id)


@bp.get("/programs/evaluations/<evaluation_id>/reproduce")
def programs_reproduce(evaluation_id: str):
    user = _lab_user()
    s = get_session()
    try:
        return jsonify(service.reproduce(s, _cfg(), user.id, evaluation_id))
    except ApiError:
        _denied("program_evaluation", evaluation_id, user)
        raise
    finally:
        s.rollback()


@bp.get("/programs/enrollments")
def programs_enrollments():
    user = _storage_user()
    s = get_session()
    try:
        return jsonify(service.list_enrollments(s, _cfg(), user.id))
    finally:
        s.rollback()


@bp.post("/programs/enrollments")
def programs_enroll():
    user = _storage_user()
    data = json_body({"program_id", "confirm", "goals"}, {"program_id"})
    with transaction() as s:
        row = service.enroll(s, _cfg(), user.id, data.get("program_id"), data.get("goals"), data.get("confirm"))
        out = service.enrollment_json(_cfg(), row)
    audit.record("program.enroll", actor_user_id=user.id, target_type="program_enrollment", target_id=out["id"],
                 details={"status": out["status"]})
    return jsonify({"enrollment": out}), 201


def _with_owned(fn, enrollment_id: str, user, *args):
    try:
        with transaction() as s:
            return fn(s, _cfg(), user.id, enrollment_id, *args)
    except ApiError as exc:
        if exc.status == 404:
            _denied("program_enrollment", enrollment_id, user)
        raise


@bp.patch("/programs/enrollments/<enrollment_id>")
def programs_update_enrollment(enrollment_id: str):
    user = _storage_user()
    data = json_body({"action", "goals"})

    def run(s, cfg, uid, eid):
        return service.enrollment_json(cfg, service.update_enrollment(s, cfg, uid, eid, data.get("action"),
                                                                      data.get("goals")))
    out = _with_owned(run, enrollment_id, user)
    audit.record("program.enrollment.update", actor_user_id=user.id, target_type="program_enrollment",
                 target_id=enrollment_id, details={"status": out["status"], "decision": data.get("action")})
    return jsonify({"enrollment": out})


@bp.delete("/programs/enrollments/<enrollment_id>")
def programs_delete_enrollment(enrollment_id: str):
    user = _storage_user()
    n = _with_owned(service.delete_enrollment, enrollment_id, user)
    audit.record("program.enrollment.delete", actor_user_id=user.id, target_type="program_enrollment",
                 target_id=enrollment_id, details={"count": n})
    return jsonify({"deleted": True, "activity_records_deleted": n})


@bp.get("/programs/enrollments/<enrollment_id>/progress")
def programs_progress(enrollment_id: str):
    user = _storage_user()
    return jsonify(_with_owned(service.progress, enrollment_id, user))


@bp.post("/programs/enrollments/<enrollment_id>/activities")
def programs_log_activity(enrollment_id: str):
    user = _storage_user()
    data = json_body({"activity_id", "note", "goal_status"}, {"activity_id"})

    def run(s, cfg, uid, eid):
        rec = service.log_activity(s, cfg, uid, eid, data.get("activity_id"), data.get("note"),
                                   data.get("goal_status"))
        return {"id": rec.id, "activity_id": rec.record["activity_id"], "at": rec.completed_at.isoformat()}
    out = _with_owned(run, enrollment_id, user)
    audit.record("program.activity.record", actor_user_id=user.id, target_type="program_enrollment",
                 target_id=enrollment_id)
    return jsonify({"activity": out}), 201


# ------------------------------------------------------------------ governance
def _kind(kind: str) -> str:
    if kind not in _KINDS:
        raise ApiError(404, "not_found", "Not found.")
    return _KINDS[kind]


def _err(exc: service.ProgramConfigError) -> ApiError:
    return ApiError(exc.status, exc.code, exc.message)


@bp.get("/admin/programs/<kind>")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_list_programs(kind: str):
    k = _kind(kind)
    model = service.REGISTRIES[k].model
    s = get_session()
    q = select(model).order_by(getattr(model, service.REGISTRIES[k].key), model.version)
    if is_production(_cfg()):
        q = q.where(model.synthetic.is_(False))
    out = [service.record_json(r, k) for r in s.scalars(q).all()]
    s.rollback()
    return jsonify({kind: out, "environment": _cfg()["ENV_NAME"],
                    "synthetic_configurations_allowed": not is_production(_cfg())})


@bp.post("/admin/programs/<kind>")
@roles_required(ROLE_ADMIN)
def admin_create_program(kind: str):
    k = _kind(kind)
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Request body must be a JSON object.")
    try:
        with transaction() as s:
            out = service.record_json(service.create_draft(s, _cfg(), k, data, actor_user_id=user.id), k)
    except service.ProgramConfigError as exc:
        audit.record(f"program.{k}.create", "failure", actor_user_id=user.id, details={"error_code": exc.code})
        raise _err(exc) from exc
    key = out["program_id"] if k == "program" else out["policy_id"]
    audit.record(f"program.{k}.create", actor_user_id=user.id, target_type=f"program_{k}", target_id=out["id"],
                 details={"rule_id": key, "version": out["version"], "kind": k})
    return jsonify({"configuration": out}), 201


@bp.post("/admin/programs/<kind>/<key>/versions/<int:version>/review")
@roles_required(ROLE_CLINICIAN)
def admin_review_program(kind: str, key: str, version: int):
    k = _kind(kind)
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"decision", "approver_name", "note", "attestation"}, {"decision", "approver_name"})
    if data.get("decision") == "approved" and data.get("attestation") is not True:
        raise ApiError(400, "attestation_required",
                       "Approving requires confirming that you have reviewed the configuration, its sources, "
                       "activities and follow-up guidance, and are qualified to approve it.")
    note = data.get("note")
    if note is not None and (not isinstance(note, str) or len(note) > 1000):
        raise ApiError(400, "invalid_field", "Note must be text under 1000 characters.", fields=["note"])
    name = data.get("approver_name")
    if not isinstance(name, str) or len(name) > 200:
        raise ApiError(400, "invalid_field", "Enter your name and qualification.", fields=["approver_name"])
    try:
        with transaction() as s:
            out = service.record_json(service.review(s, _cfg(), k, key, version, data.get("decision"),
                                                     approver_user_id=user.id, approver_name=name, note=note), k)
    except service.ProgramConfigError as exc:
        audit.record(f"program.{k}.review", "failure", actor_user_id=user.id,
                     details={"error_code": exc.code, "rule_id": key, "version": version})
        raise _err(exc) from exc
    audit.record(f"program.{k}.review", actor_user_id=user.id, target_type=f"program_{k}", target_id=out["id"],
                 details={"rule_id": key, "version": version, "decision": out["status"]})
    return jsonify({"configuration": out})


@bp.post("/admin/programs/<kind>/<key>/versions/<int:version>/retire")
@roles_required(ROLE_CLINICIAN, ROLE_ADMIN)
def admin_retire_program(kind: str, key: str, version: int):
    k = _kind(kind)
    user = require_user()
    rate_limit("clinical_admin", user.id)
    try:
        with transaction() as s:
            out = service.record_json(service.retire(s, k, key, version, actor_user_id=user.id), k)
    except service.ProgramConfigError as exc:
        raise _err(exc) from exc
    audit.record(f"program.{k}.retire", actor_user_id=user.id, target_type=f"program_{k}", target_id=out["id"],
                 details={"rule_id": key, "version": version})
    return jsonify({"configuration": out})
