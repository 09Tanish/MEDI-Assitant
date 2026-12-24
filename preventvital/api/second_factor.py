"""
Second factor of staff accounts: set-up, sign-in step, renewed confirmation, replacement and recovery codes.

These are the only endpoints that accept a session in which a staff member has given just the password. Everything else
treats such a session as not signed in (core/authz.py).
"""
from __future__ import annotations

from flask import current_app, jsonify

from ..accounts import second_factor
from ..accounts import service as accounts
from ..core import audit
from ..core.authz import (current_auth_session, current_user, is_staff, login_required, pending_sign_in,
                          recent_second_factor, require_user)
from ..core.db import transaction, utcnow
from ..core.errors import ApiError, json_body, require_str
from ..core.models import User
from . import bp, client_ip, forget_limits, rate_limit
from .auth import next_step, signed_in_json

LIMITS = ("second_factor", "second_factor_total")


def _person() -> tuple[User, bool]:
    """(staff member, still waiting for the second factor)"""
    pending = pending_sign_in()
    user = pending[0] if pending else current_user()
    if user is None:
        raise ApiError(401, "authentication_required", "Please sign in.")
    if not is_staff(user):
        raise ApiError(403, "forbidden", "The second sign-in step is for staff accounts.")
    return user, pending is not None


def _limited(user: User) -> None:
    rate_limit("second_factor_ip", client_ip())
    try:
        for name in LIMITS:
            rate_limit(name, user.id)
    except ApiError as err:
        if err.first_in_window:
            accounts.notify(user, "second_factor_failing")
        raise


def _failed(user: User, kind: str) -> ApiError:
    audit.record("auth.second_factor", "failure", actor_user_id=user.id, details={"kind": kind, "reason": "wrong_code"})
    return ApiError(400, "invalid_code", "This code is not right or was already used. Wait for the next code.")


@bp.get("/auth/second-factor")
def second_factor_state():
    user, waiting = _person()
    given = None if waiting else current_auth_session().second_factor_at
    fresh = given is not None and (utcnow() - given).total_seconds() < current_app.extensions["preventvital"].cfg["STEP_UP_SECONDS"]
    return jsonify({"next": next_step(user) if waiting else None, "confirmed_recently": fresh,
                    "recovery_codes_left": None if waiting else second_factor.recovery_codes_left(user.id)})


@bp.post("/auth/second-factor/verify")
def second_factor_verify():
    """Finishes a staff sign-in, or confirms again inside a session. Both give the browser a new session token."""
    user, waiting = _person()
    data = json_body({"code", "recovery_code"})
    kind = "recovery_code" if data.get("recovery_code") else "app_code"
    code = require_str(data, "recovery_code" if kind == "recovery_code" else "code", 64)
    _limited(user)
    with transaction():
        check = second_factor.use_recovery_code if kind == "recovery_code" else second_factor.check_code
        ok = check(user.id, code)
        if ok:
            accounts.start_session(user, second_factor_at=utcnow())
    if not ok:
        raise _failed(user, kind)
    forget_limits(user.id, *LIMITS)
    audit.record("auth.second_factor", actor_user_id=user.id, target_type="user", target_id=user.id,
                 details={"kind": kind, "reason": "sign_in" if waiting else "confirm_again"})
    if kind == "recovery_code":
        accounts.notify(user, "recovery_code_used")
    return jsonify({**signed_in_json(user), "recovery_codes_left": second_factor.recovery_codes_left(user.id)})


def _setup_permission(data: dict) -> tuple[User, str | None]:
    """During sign-in: with the setup code. Inside a session: to replace the app, after a recent confirmation."""
    user, waiting = _person()
    if not waiting:
        recent_second_factor(lambda: None)()
        return user, None
    if next_step(user) != "setup":
        raise ApiError(403, "second_factor_required", "Enter a code from your authenticator app first.")
    return user, require_str(data, "setup_code", 64)


@bp.post("/auth/second-factor/setup")
def second_factor_setup():
    _person()
    data = json_body({"setup_code"})
    user, setup_code = _setup_permission(data)
    _limited(user)
    try:
        with transaction():
            out = second_factor.begin_setup(user, setup_code)
    except ApiError as err:
        audit.record("auth.second_factor.setup", "failure", actor_user_id=user.id, details={"reason": err.code})
        raise
    return jsonify(out)


@bp.post("/auth/second-factor/setup/confirm")
def second_factor_setup_confirm():
    _person()       # first, so that nobody without a password learns anything about the fields
    data = json_body({"setup_code", "code"}, {"code"})
    user, setup_code = _setup_permission(data)
    code = require_str(data, "code", 64)
    _limited(user)
    try:
        with transaction():
            codes = second_factor.finish_setup(user, setup_code, code)
            keep = accounts.start_session(user, second_factor_at=utcnow())
            accounts.revoke_all_sessions(user.id, keep_session_id=keep.id)
    except ApiError as err:
        audit.record("auth.second_factor.setup", "failure", actor_user_id=user.id, details={"reason": err.code})
        raise
    forget_limits(user.id, *LIMITS)
    audit.record("auth.second_factor.setup", actor_user_id=user.id, target_type="user", target_id=user.id)
    accounts.notify(user, "second_factor_set")
    return jsonify({**signed_in_json(user), "recovery_codes": codes})


@bp.post("/auth/second-factor/recovery-codes")
@login_required
@recent_second_factor
def second_factor_recovery_codes():
    user = require_user()
    with transaction():
        codes = second_factor.new_recovery_codes(user.id)
    audit.record("auth.second_factor.recovery_codes", actor_user_id=user.id, target_type="user", target_id=user.id)
    accounts.notify(user, "recovery_codes_new")
    return jsonify({"recovery_codes": codes})
