"""
Administrator endpoints: account and role management, audit review.

Administrators manage accounts; they do NOT get access to users' health
profiles through these endpoints. Clinician access to patient data will need
its own patient-authorised relationship model in a later phase. [SPEC]
"""
from __future__ import annotations

from flask import jsonify, request
from sqlalchemy import func, select

from ..core import audit
from ..accounts import second_factor
from ..accounts import service as accounts
from ..core.authz import is_staff, recent_second_factor, require_user, roles_required
from ..core.db import get_session, transaction, utcnow
from ..core.errors import ApiError
from ..core.models import ALL_ROLES, ROLE_ADMIN, AuditEvent, Role, User
from ..privacy import ledger
from . import bp


def _admin_user_json(u: User) -> dict:
    return {"id": u.id, "email": u.email, "status": u.status, "roles": sorted(u.role_names),
            "second_factor": second_factor.is_set_up(u.id) if is_staff(u) else None,
            "created_at": u.created_at.isoformat(),
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None}


@bp.get("/admin/users")
@roles_required(ROLE_ADMIN)
def list_users():
    admin = require_user()
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    per_page = min(max(request.args.get("per_page", 50, type=int) or 50, 1), 200)
    s = get_session()
    total = s.scalar(select(func.count()).select_from(User))
    users = s.scalars(select(User).order_by(User.created_at).offset((page - 1) * per_page).limit(per_page)).all()
    audit.record("admin.users.list", actor_user_id=admin.id, details={"count": len(users)})
    return jsonify({"users": [_admin_user_json(u) for u in users], "total": total, "page": page})


def _target_and_role(user_id: str, role_name: str):
    if role_name not in ALL_ROLES:
        raise ApiError(400, "unknown_role", "Unknown role.")
    s = get_session()
    target = s.get(User, user_id)
    if target is None or target.status == "deleted":
        raise ApiError(404, "not_found", "User not found.")
    role = s.scalar(select(Role).where(Role.name == role_name))
    return target, role


@bp.put("/admin/users/<user_id>/roles/<role_name>")
@roles_required(ROLE_ADMIN)
@recent_second_factor
def grant_role(user_id, role_name):
    """A new staff member needs a second factor before the role has any effect. The answer then holds a setup code, once,
    for the administrator to hand over in person."""
    admin = require_user()
    code = None
    with transaction():
        target, role = _target_and_role(user_id, role_name)
        if role not in target.roles:
            target.roles.append(role)
        if is_staff(target) and not second_factor.is_set_up(target.id):
            code = second_factor.issue_setup_code(target.id, admin.id)
    audit.record("admin.role.grant", actor_user_id=admin.id, target_type="user", target_id=target.id,
                 details={"role": role_name})
    return jsonify({"user": _admin_user_json(target), "setup_code": code})


@bp.post("/admin/users/<user_id>/second-factor/reset")
@roles_required(ROLE_ADMIN)
@recent_second_factor
def reset_second_factor(user_id):
    """For a staff member who lost the authenticator app and the recovery codes, or whose setup code is too old.
    The administrator must first make sure who is asking [SPEC]; the code is handed over in person."""
    admin = require_user()
    if user_id == admin.id:
        raise ApiError(409, "self_lockout", "Another administrator must do this for you. To change your own app, "
                                            "use “Replace authenticator app” in Settings.")
    with transaction():
        target, _role = _target_and_role(user_id, ROLE_ADMIN)
        if not is_staff(target):
            raise ApiError(409, "not_staff", "Only staff accounts have a second sign-in step.")
        code = accounts.restart_second_factor(target, admin.id)
    audit.record("admin.second_factor.reset", actor_user_id=admin.id, target_type="user", target_id=target.id)
    accounts.notify(target, "second_factor_removed")
    return jsonify({"user": _admin_user_json(target), "setup_code": code})


@bp.delete("/admin/users/<user_id>/roles/<role_name>")
@roles_required(ROLE_ADMIN)
@recent_second_factor
def revoke_role(user_id, role_name):
    admin = require_user()
    if user_id == admin.id and role_name == ROLE_ADMIN:
        raise ApiError(409, "self_lockout", "You cannot remove your own administrator role.")
    with transaction():
        target, role = _target_and_role(user_id, role_name)
        if role in target.roles:
            target.roles.remove(role)
            ledger.record_after_commit(get_session(), "role", [ledger.at_this_moment(
                ledger.role_number(target.id, role_name), utcnow())])
    audit.record("admin.role.revoke", actor_user_id=admin.id, target_type="user", target_id=target.id,
                 details={"role": role_name})
    return jsonify({"user": _admin_user_json(target)})


@bp.get("/admin/audit-events")
@roles_required(ROLE_ADMIN)
def list_audit_events():
    admin = require_user()
    limit = min(max(request.args.get("limit", 100, type=int) or 100, 1), 500)
    stmt = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit)
    if request.args.get("action"):
        stmt = stmt.where(AuditEvent.action == request.args["action"][:64])
    if request.args.get("actor"):
        stmt = stmt.where(AuditEvent.actor_user_id == request.args["actor"][:32])
    rows = get_session().scalars(stmt).all()
    audit.record("admin.audit.read", actor_user_id=admin.id, details={"count": len(rows)})
    return jsonify({"events": [{
        "id": e.id, "occurred_at": e.occurred_at.isoformat(), "actor_user_id": e.actor_user_id,
        "action": e.action, "outcome": e.outcome, "target_type": e.target_type, "target_id": e.target_id,
        "request_id": e.request_id, "details": _audit_details(e)} for e in rows]})


def _audit_details(e: AuditEvent) -> dict | None:
    """An administrator can also be the second reviewer: how the first one decided stays on the review page, which hides it."""
    if e.action == "assurance.review.decision" and e.details and "decision" in e.details:
        return {**e.details, "decision": "see the review item"}
    return e.details
