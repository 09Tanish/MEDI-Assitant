"""Endpoints for the signed-in user's own data: profile, consents, deletion, activity."""
from __future__ import annotations

import re

from flask import current_app, jsonify, request, session
from sqlalchemy import select

from ..consent import service as consent
from ..consent.purposes import PURPOSES
from ..core import audit
from ..core.authz import AUTH_SESSION_KEY, get_owned_or_404, login_required, owned_query, require_user
from ..core.db import get_session, transaction, utcnow
from ..core.errors import ApiError, json_body, require_str
from ..accounts import profile_age as age_rules
from ..core.models import AuditEvent, ConsentRecord, DataDeletionRequest, UserProfile
from ..privacy import erasure
from . import bp, rate_limit

HEALTH_FIELDS = ("age", "sex", "allergies", "conditions", "medications")
ACCOUNT_FIELDS = ("display_name", "language")
SEXES = ("female", "male", "intersex", "prefer_not_to_say")
_LANG_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$")
DELETE_CONFIRMATION = "DELETE MY ACCOUNT"


# ------------------------------------------------------------------ profile
def _validate_health(data: dict) -> dict:
    """Same rules as the anonymous MediBot profile (app.py /api/profile)."""
    out: dict = {}
    age = data.get("age")
    if age not in (None, ""):
        if isinstance(age, bool) or not isinstance(age, (int, str)):
            raise ApiError(400, "invalid_field", "Age must be a whole number.", fields=["age"])
        try:
            age = int(age)
        except ValueError as exc:
            raise ApiError(400, "invalid_field", "Age must be a whole number.", fields=["age"]) from exc
        if not 0 <= age <= 120:
            raise ApiError(400, "invalid_field", "Age must be between 0 and 120.", fields=["age"])
        out["age"] = age
    sex = data.get("sex")
    if sex not in (None, ""):
        if sex not in SEXES:
            raise ApiError(400, "invalid_field", "Invalid value for sex.", fields=["sex"])
        out["sex"] = sex
    for key in ("allergies", "conditions", "medications"):
        raw = data.get(key) or []
        if isinstance(raw, str):
            raw = raw.split(",")
        if not isinstance(raw, list) or not all(isinstance(x, (str, int, float)) for x in raw):
            raise ApiError(400, "invalid_field", f"{key} must be a list or comma-separated text.", fields=[key])
        items = [str(x).strip()[:80] for x in raw if str(x).strip()][:20]
        if items:
            out[key] = items
    return out


def _profile_json(p: UserProfile | None) -> dict:
    if p is None:
        return {"display_name": None, "language": None, "health": None}
    state = age_rules.age_state(p.health_data)
    return {"display_name": p.display_name, "language": p.language, "health": p.health_data,
            "age_status": state, "age_status_text": age_rules.AGE_TEXT.get(state),
            "updated_at": p.updated_at.isoformat()}


@bp.get("/me/profile")
@login_required
def get_profile():
    user = require_user()
    profile = get_session().get(UserProfile, user.id)
    audit.record("profile.read", actor_user_id=user.id, target_type="user_profile", target_id=user.id)
    return jsonify({"profile": _profile_json(profile)})


@bp.put("/me/profile")
@login_required
def put_profile():
    user = require_user()
    data = json_body(set(HEALTH_FIELDS) | set(ACCOUNT_FIELDS) | {"age_confirmed"})
    health = _validate_health(data)
    confirmed = data.get("age_confirmed", False)
    if not isinstance(confirmed, bool):
        raise ApiError(400, "invalid_field", "age_confirmed must be true or false.", fields=["age_confirmed"])
    display_name = data.get("display_name")
    if display_name not in (None, ""):
        display_name = require_str(data, "display_name", 80).strip()
    else:
        display_name = None
    language = data.get("language")
    if language not in (None, ""):
        if not isinstance(language, str) or len(language) > 16 or not _LANG_RE.match(language):
            raise ApiError(400, "invalid_field", "Language must be a code such as 'en' or 'hi-IN'.",
                           fields=["language"])
    else:
        language = None
    with transaction() as s:
        if health and not consent.has_consent(s, user.id, "health_data_storage"):
            raise ApiError(403, "consent_required", "Consent to store health information is required.",
                           purpose="health_data_storage", notice_version=PURPOSES["health_data_storage"].version)
        profile = s.get(UserProfile, user.id) or UserProfile(user_id=user.id)
        profile.display_name, profile.language = display_name, language
        age_rules.stamp_age(health, profile.health_data, confirmed)
        profile.health_data = health or None
        profile.updated_at = utcnow()
        s.add(profile)
    audit.record("profile.update", actor_user_id=user.id, target_type="user_profile", target_id=user.id,
                 details={"fields": sorted(k for k in data if data.get(k) not in (None, "", []))})
    return jsonify({"profile": _profile_json(profile)})


@bp.delete("/me/profile")
@login_required
def delete_profile():
    user = require_user()
    with transaction() as s:
        erasure.delete_profile(s, user.id)
    audit.record("profile.delete", actor_user_id=user.id, target_type="user_profile", target_id=user.id)
    return jsonify({"profile": _profile_json(None)})


# ------------------------------------------------------------------ consent
def _purpose_json(p) -> dict:
    return {"purpose": p.key, "title": p.title, "notice": p.notice, "notice_version": p.version,
            "requires": list(p.requires), "available": p.available, "unavailable_reason": p.unavailable_reason}


def _consent_json(r: ConsentRecord) -> dict:
    return {"id": r.id, "purpose": r.purpose, "notice_version": r.notice_version, "status": r.status,
            "granted_at": r.granted_at.isoformat(),
            "withdrawn_at": r.withdrawn_at.isoformat() if r.withdrawn_at else None,
            "withdrawal_reason": r.withdrawal_reason}


@bp.get("/consents/purposes")
def consent_purposes():
    return jsonify({"purposes": [_purpose_json(p) for p in PURPOSES.values()]})


@bp.get("/me/consents")
@login_required
def my_consents():
    user = require_user()
    s = get_session()
    history = s.scalars(owned_query(ConsentRecord).order_by(ConsentRecord.granted_at.desc())).all()
    status = {key: {"granted": consent.has_consent(s, user.id, key), "current_notice_version": p.version}
              for key, p in PURPOSES.items()}
    return jsonify({"status": status, "history": [_consent_json(r) for r in history]})


@bp.get("/me/consents/<consent_id>")
@login_required
def my_consent(consent_id):
    return jsonify({"consent": _consent_json(get_owned_or_404(ConsentRecord, consent_id))})


@bp.post("/me/consents")
@login_required
def grant_consent():
    user = require_user()
    data = json_body({"purpose", "notice_version", "granted"}, {"purpose", "notice_version"})
    with transaction() as s:
        rec, created = consent.grant(s, user.id, data["purpose"], data["notice_version"], data.get("granted"))
    if created:
        audit.record("consent.grant", actor_user_id=user.id, target_type="consent_record", target_id=rec.id,
                     details={"purpose": rec.purpose, "notice_version": rec.notice_version})
    return jsonify({"consent": _consent_json(rec)}), 201 if created else 200


@bp.post("/me/consents/<purpose>/withdraw")
@login_required
def withdraw_consent(purpose):
    user = require_user()
    with transaction() as s:
        summary = consent.withdraw(s, user.id, purpose)
    audit.record("consent.withdraw", actor_user_id=user.id, target_type="consent_purpose", target_id=purpose,
                 details={"withdrawn_purposes": summary["withdrawn_purposes"], "erased": summary["erased"]})
    return jsonify(summary)


# ------------------------------------------------------------------ deletion
def _deletion_json(r: DataDeletionRequest) -> dict:
    return {"id": r.id, "scope": r.scope, "status": r.status, "requested_at": r.requested_at.isoformat(),
            "scheduled_for": r.scheduled_for.isoformat(),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None}


@bp.post("/me/deletion-requests")
@login_required
def request_deletion():
    user = require_user()
    rate_limit("reauth_account", user.id)
    data = json_body({"password", "confirm"}, {"password", "confirm"})
    if data["confirm"] != DELETE_CONFIRMATION:
        raise ApiError(400, "confirmation_required", f"Type \"{DELETE_CONFIRMATION}\" to confirm.")
    password = require_str(data, "password", 1024)
    if not current_app.extensions["preventvital"].passwords.verify(user.password_hash, password):
        audit.record("account.deletion_request", "failure", actor_user_id=user.id, details={"reason": "bad_password"})
        raise ApiError(403, "reauthentication_failed", "Your password is not correct.")
    grace = current_app.extensions["preventvital"].cfg["DELETION_GRACE_SECONDS"]
    user_id = user.id
    with transaction() as s:
        req = erasure.schedule_deletion(s, user, grace)
        summary = erasure.execute_deletion(s, req) if grace <= 0 else None
    audit.record("account.deletion_request", actor_user_id=user_id, target_type="data_deletion_request",
                 target_id=req.id, details={"status": req.status})
    if summary is not None:
        audit.record("account.erased", actor_user_id=user_id, target_type="user", target_id=user_id,
                     details={"erased": req.summary, "withdrawn_purposes": summary.get("withdrawn_purposes", [])})
        session.pop(AUTH_SESSION_KEY, None)
    return jsonify({"deletion_request": _deletion_json(req)}), 202


@bp.get("/me/deletion-requests")
@login_required
def my_deletions():
    """The person's own requests, newest first, so that a waiting one can be seen and cancelled on any device."""
    rows = get_session().scalars(owned_query(DataDeletionRequest).order_by(DataDeletionRequest.requested_at.desc())).all()
    return jsonify({"deletion_requests": [_deletion_json(r) for r in rows]})


@bp.get("/me/deletion-requests/<request_id>")
@login_required
def get_deletion(request_id):
    return jsonify({"deletion_request": _deletion_json(get_owned_or_404(DataDeletionRequest, request_id))})


@bp.post("/me/deletion-requests/<request_id>/cancel")
@login_required
def cancel_deletion(request_id):
    user = require_user()
    with transaction():
        req = get_owned_or_404(DataDeletionRequest, request_id)
        if req.status != "scheduled":
            raise ApiError(409, "not_cancellable", "This request can no longer be cancelled.")
        erasure.cancel_deletion(get_session(), req)
    audit.record("account.deletion_cancel", actor_user_id=user.id, target_type="data_deletion_request",
                 target_id=req.id)
    return jsonify({"deletion_request": _deletion_json(req)})


# ------------------------------------------------------------------ activity
@bp.get("/me/audit-events")
@login_required
def my_audit_events():
    user = require_user()
    limit = min(max(request.args.get("limit", 50, type=int) or 50, 1), 200)
    rows = get_session().scalars(select(AuditEvent).where(AuditEvent.actor_user_id == user.id)
                                 .order_by(AuditEvent.id.desc()).limit(limit)).all()
    return jsonify({"events": [{"action": e.action, "outcome": e.outcome, "occurred_at": e.occurred_at.isoformat(),
                                "target_type": e.target_type} for e in rows]})

