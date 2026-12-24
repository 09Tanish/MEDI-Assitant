"""Cardiovascular methodology API (Phase 23).

GET  /api/v1/cardio/models                                         registry summary (any visitor; no personal data)
GET  /api/v1/cardio/assessment                                     signed in: which models apply, which inputs are
                                                                   recorded or missing; estimate is null unless an
                                                                   approved, release-gated model applies
GET  /api/v1/admin/cardio/approvals                                admin or clinician
POST /api/v1/admin/cardio/approvals                                admin: submit a DRAFT approval request
POST /api/v1/admin/cardio/approvals/<model_id>/versions/<v>/review clinician only, never the submitter

There is deliberately no endpoint that calculates a model from caller-supplied numbers: a public calculator would
be an unapproved clinical capability. Reference reproduction runs in tests and `flask cardio reference`.
"""
from __future__ import annotations

from flask import current_app, jsonify, request

from ..api import bp, rate_limit
from ..core import audit
from ..core.authz import require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN
from . import assessment, registry, service


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


@bp.get("/cardio/models")
def cardio_models():
    reg = registry.load()
    return jsonify({"registry_version": reg["registry_version"], "date": reg["date"],
                    "models": [registry.public_summary(m) for m in reg["models"]],
                    "prohibited_outcomes": reg["prohibited_outcomes"],
                    "note": "No model in this list is approved for personal estimates. International models are not "
                            "assumed to be calibrated for people in India."})


@bp.get("/cardio/assessment")
def cardio_assessment():
    user = require_user()
    rate_limit("risk", user.id)
    s = get_session()
    try:
        out = assessment.assess_user(s, _cfg(), user.id)
    finally:
        s.rollback()
    audit.record("cardio.assessment.view", actor_user_id=user.id, target_type="user", target_id=user.id,
                 details={"estimates": sum(1 for m in out["models"] if m["estimate"] is not None)})
    return jsonify(out)


def _err(exc: service.CardioConfigError) -> ApiError:
    return ApiError(exc.status, exc.code, exc.message)


@bp.get("/admin/cardio/approvals")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_cardio_approvals():
    s = get_session()
    try:
        return jsonify({"approvals": service.list_records(s),
                        "entry_hashes": {mid: registry.entry_sha256(mid) for mid in registry.models()}})
    finally:
        s.rollback()


@bp.post("/admin/cardio/approvals")
@roles_required(ROLE_ADMIN)
def admin_cardio_approval_create():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Request body must be a JSON object.")
    try:
        with transaction() as s:
            out = service.record_json(service.create_draft(s, _cfg(), data, actor_user_id=user.id))
    except service.CardioConfigError as exc:
        audit.record("cardio.approval.create", "failure", actor_user_id=user.id, details={"error_code": exc.code})
        raise _err(exc) from exc
    audit.record("cardio.approval.create", actor_user_id=user.id, target_type="cardio_model_approval",
                 target_id=out["id"], details={"model_id": out["model_id"], "version": out["version"]})
    return jsonify({"approval": out}), 201


@bp.post("/admin/cardio/approvals/<model_id>/versions/<int:version>/review")
@roles_required(ROLE_CLINICIAN)
def admin_cardio_approval_review(model_id: str, version: int):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"decision", "approver_name", "note", "attestation"}, {"decision", "approver_name"})
    if data.get("decision") == "approved" and data.get("attestation") is not True:
        raise ApiError(400, "attestation_required",
                       "Approving requires confirming that you have reviewed the model's evidence, population "
                       "applicability and limitations, and are qualified to approve it.")
    name, note = data.get("approver_name"), data.get("note")
    if not isinstance(name, str) or len(name) > 200:
        raise ApiError(400, "invalid_field", "Enter your name and qualification.", fields=["approver_name"])
    if note is not None and (not isinstance(note, str) or len(note) > 1000):
        raise ApiError(400, "invalid_field", "Note must be text under 1000 characters.", fields=["note"])
    try:
        with transaction() as s:
            out = service.record_json(service.review(s, _cfg(), model_id, version, data.get("decision"),
                                                     approver_user_id=user.id, approver_name=name, note=note))
    except service.CardioConfigError as exc:
        audit.record("cardio.approval.review", "failure", actor_user_id=user.id,
                     details={"error_code": exc.code, "model_id": model_id, "version": version})
        raise _err(exc) from exc
    audit.record("cardio.approval.review", actor_user_id=user.id, target_type="cardio_model_approval",
                 target_id=out["id"], details={"model_id": model_id, "version": version, "decision": out["status"]})
    return jsonify({"approval": out})
