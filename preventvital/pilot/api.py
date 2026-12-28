"""
Pilot and emergency stop. No pilot is running and none can be started for real people (pilot/service.py).

GET  /api/v1/pilot/status                              for a signed-in person: mode and own state, and with a participation
                                                       what its record holds and the contact the operator set
POST /api/v1/pilot/enrolment                           {"answers", "age", "consent", "consent_version"}
POST /api/v1/pilot/withdrawal                          always possible, at once, without a reason
POST /api/v1/admin/pilot/invitations                   clinician {"email", "screened"}; the code is shown once
POST /api/v1/admin/pilot/invitations/<id>/revoke       clinician or administrator
POST /api/v1/admin/pilot/participants/<number>/exclude clinician or administrator {"reason"}
GET  /api/v1/admin/pilot                               clinician or administrator: settings and counts
GET, POST /api/v1/admin/service/suspension             {"action": "suspend" | "resume", "reason"}
"""
from __future__ import annotations

from flask import current_app, jsonify

from ..api import bp, rate_limit
from ..assurance import suspension
from ..core import audit
from ..core.authz import login_required, require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError, clean_email, json_body, require_str
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN
from . import service
from .models import PilotParticipant

AFTER = ("You left the pilot. Its functions are closed for you from now on. Your account and data are still there: you can see, "
         "export or delete them on the Settings page. " + service.HELP)


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


EXCLUSION_REASONS = ("not_eligible", "safety", "study_ended", "other")      # a code: no health information in the audit log


def _reason(data: dict) -> str:
    text = require_str(data, "reason", 500).strip()
    if len(text) < 3:
        raise ApiError(400, "invalid_field", "Give a reason.", fields=["reason"])
    return text


@bp.get("/pilot/status")
@login_required
def pilot_status():
    s, user = get_session(), require_user()
    row = service.participant(s, user.id)
    out = {"mode": _cfg()["PILOT_MODE"], "participation": row.status if row else None,
           "study_number": row.study_number if row else None,
           "eligibility": service.criteria() if service.enabled(_cfg()) and row is None else None}
    if row is not None:                   # only ever the signed-in person's own row
        at = lambda d: d.isoformat() if d else None  # noqa: E731
        out["record"] = {"enrolled_at": at(row.enrolled_at), "ended_at": at(row.ended_at), "ended_by": row.ended_by,
                         "consent_version": row.consent_version, "criteria_version": row.criteria_version}
        out["contact"] = _cfg()["PILOT_CONTACT"] or None
    s.rollback()
    return jsonify(out)


@bp.post("/pilot/enrolment")
@login_required
def pilot_enrol():
    user = require_user()
    rate_limit("incident_report", user.id)
    data = json_body({"answers", "age", "consent", "consent_version"}, {"answers", "age", "consent", "consent_version"})
    try:
        with transaction() as s:
            number = service.enrol(s, _cfg(), user.id, data).study_number
    except ApiError as exc:
        audit.record("pilot.enrol", "denied", actor_user_id=user.id, details={"error_code": exc.code})
        raise
    audit.record("pilot.enrol", actor_user_id=user.id, target_type="pilot_participant", target_id=number)
    return jsonify({"participation": "enrolled", "study_number": number}), 201


@bp.post("/pilot/withdrawal")
@login_required
def pilot_withdraw():
    user = require_user()
    with transaction() as s:
        row = service.end(s, service.participant(s, user.id), "withdrawn", "participant")
        number, state = row.study_number, row.status
    audit.record("pilot.withdraw", actor_user_id=user.id, target_type="pilot_participant", target_id=number)
    return jsonify({"participation": state, "message": AFTER})


@bp.get("/admin/pilot")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_pilot():
    s = get_session()
    out = service.overview(s, _cfg())
    s.rollback()
    return jsonify(out)


@bp.post("/admin/pilot/invitations")
@roles_required(ROLE_CLINICIAN)
def admin_pilot_invite():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"email", "screened"}, {"email", "screened"})
    with transaction() as s:
        row, code = service.invite(s, _cfg(), user.id, clean_email(data["email"]), data["screened"])
        out = {"id": row.id, "study_number": row.study_number, "expires_at": row.expires_at.isoformat(), "code": code}
    audit.record("pilot.invite", actor_user_id=user.id, target_type="pilot_invitation", target_id=out["id"])
    return jsonify({"invitation": out}), 201


@bp.post("/admin/pilot/invitations/<invitation_id>/revoke")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_pilot_revoke_invitation(invitation_id: str):
    user = require_user()
    with transaction() as s:
        service.revoke_invitation(s, invitation_id[:32])
    audit.record("pilot.invite.revoke", actor_user_id=user.id, target_type="pilot_invitation", target_id=invitation_id[:32])
    return jsonify({"revoked": True})


@bp.post("/admin/pilot/participants/<study_number>/exclude")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_pilot_exclude(study_number: str):
    user = require_user()
    reason = json_body({"reason"}, {"reason"})["reason"]
    if reason not in EXCLUSION_REASONS:
        raise ApiError(400, "invalid_field", "reason must be one of: " + ", ".join(EXCLUSION_REASONS) + ".", fields=["reason"])
    with transaction() as s:
        state = service.end(s, s.get(PilotParticipant, study_number[:20]), "excluded", "staff").status
    audit.record("pilot.exclude", actor_user_id=user.id, target_type="pilot_participant", target_id=study_number[:20],
                 details={"reason": reason})
    return jsonify({"participation": state})


@bp.get("/admin/service/suspension")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def service_suspension():
    s = get_session()
    out = suspension.status(s, _cfg())
    s.rollback()
    return jsonify(out)


@bp.post("/admin/service/suspension")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def change_service_suspension():
    user = require_user()
    data = json_body({"action", "reason", "application"}, {"action", "reason"})
    reason = _reason(data)
    try:
        with transaction() as s:
            suspension.change(s, user, data["action"], reason, data.get("application", "both"))
            out = suspension.status(s, _cfg())
    except ApiError as exc:
        audit.record("service.suspension", "denied", actor_user_id=user.id, details={"error_code": exc.code})
        raise
    audit.record("service.suspension", actor_user_id=user.id, details={"status": out["last"]["action"], "application": out["last"]["application"]})
    return jsonify(out)
