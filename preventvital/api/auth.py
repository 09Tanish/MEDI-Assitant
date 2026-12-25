"""Authentication endpoints: registration, sign-in, sessions and passwords. Second factor: second_factor.py."""
from __future__ import annotations

from flask import current_app, jsonify

from ..accounts import second_factor
from ..accounts import service as accounts
from ..core import audit
from ..core.authz import current_auth_session, current_user, is_staff, login_required, pending_sign_in, require_user
from ..core.db import transaction
from ..core.errors import ApiError, clean_email, json_body, require_str
from ..core.security import csrf_token
from ..core.models import User
from . import bp, client_ip, forget_limits, rate_limit

GENERIC_LOGIN_ERROR = "Invalid email or password."
GENERIC_RESET_MESSAGE = "If an account exists for that email, we have sent password reset instructions."
GENERIC_REGISTER_MESSAGE = "We have sent a message to this address. Open the link in it to continue."
SIGN_IN_BLOCKED = "Too many attempts. Wait and try again, or choose a new password with “Forgot password”."


def user_json(user: User) -> dict:
    return {"id": user.id, "email": user.email, "roles": sorted(user.role_names),
            "created_at": user.created_at.isoformat()}


def signed_in_json(user: User) -> dict:
    return {"signed_in": True, "user": user_json(user), "second_factor": None, "csrf_token": csrf_token()}


def next_step(user: User) -> str:
    return "verify" if second_factor.is_set_up(user.id) else "setup"


@bp.get("/auth/csrf")
def get_csrf():
    return jsonify({"csrf_token": csrf_token()})


@bp.post("/auth/register")
def register():
    """Asks for an account. The answer never says whether the address has one (accounts/service.py)."""
    data = json_body({"email", "invitation_code"}, {"email"})
    email = clean_email(data["email"])
    rate_limit("register_ip", client_ip())
    rate_limit("register_address", email)
    accounts.check_registration(email, data.get("invitation_code"))
    audit.record("auth.register.request")
    current_app.extensions["preventvital"].tasks.submit(accounts.mail_registration, email)
    return jsonify({"message": GENERIC_REGISTER_MESSAGE}), 202


@bp.post("/auth/register/confirm")
def confirm_registration():
    rate_limit("reset_confirm_ip", client_ip())
    data = json_body({"token", "password"}, {"token", "password"})
    token, password = require_str(data, "token", 600), require_str(data, "password", 1024)
    try:
        with transaction():
            user = accounts.create_confirmed_account(token, password)
            accounts.start_session(user)
    except ApiError as err:
        audit.record("auth.register", "failure", details={"reason": err.code})
        raise
    audit.record("auth.register", actor_user_id=user.id, target_type="user", target_id=user.id)
    return jsonify(signed_in_json(user)), 201


@bp.post("/auth/login")
def login():
    data = json_body({"email", "password"}, {"email", "password"})
    email = clean_email(data["email"])
    rate_limit("login_ip", client_ip())
    rate_limit("login_account", email, SIGN_IN_BLOCKED)
    rate_limit("login_account_total", email, SIGN_IN_BLOCKED)
    password = require_str(data, "password", 1024)
    with transaction():
        user = accounts.authenticate(email, password)
        staff = user is not None and is_staff(user)
        if user is not None:
            lifetime = current_app.extensions["preventvital"].cfg["SIGN_IN_PENDING_SECONDS"] if staff else None
            accounts.start_session(user, lifetime=lifetime)
    if user is None:
        audit.record("auth.login", "failure", details={"reason": "invalid_credentials"})
        raise ApiError(401, "invalid_credentials", GENERIC_LOGIN_ERROR)
    forget_limits(email, "login_account", "login_account_total")        # only failures in a row count
    if staff:
        step = next_step(user)
        audit.record("auth.login", actor_user_id=user.id, target_type="user", target_id=user.id,
                     details={"reason": "second_factor_" + step})
        return jsonify({"signed_in": False, "user": None, "second_factor": step, "csrf_token": csrf_token()})
    audit.record("auth.login", actor_user_id=user.id, target_type="user", target_id=user.id)
    return jsonify(signed_in_json(user))


@bp.post("/auth/logout")
def logout():
    user = current_user()
    with transaction():
        auth = accounts.end_session()
    if user is not None:
        audit.record("auth.logout", actor_user_id=user.id, target_type="auth_session",
                     target_id=auth.id if auth else None)
    return jsonify({"signed_in": False, "csrf_token": csrf_token()})


@bp.get("/auth/me")
def me():
    user = current_user()
    pending = pending_sign_in()
    return jsonify({"signed_in": user is not None, "user": user_json(user) if user else None,
                    "second_factor": next_step(pending[0]) if pending else None})


@bp.post("/auth/sessions/revoke-others")
@login_required
def revoke_other_sessions():
    user = require_user()
    with transaction():
        n = accounts.revoke_all_sessions(user.id, keep_session_id=current_auth_session().id)
    audit.record("auth.sessions.revoked", actor_user_id=user.id, details={"count": n})
    return jsonify({"ended": n})


@bp.post("/auth/password/change")
@login_required
def change_password():
    user = require_user()
    rate_limit("reauth_account", user.id)
    data = json_body({"current_password", "new_password"}, {"current_password", "new_password"})
    current = require_str(data, "current_password", 1024)
    new = require_str(data, "new_password", 1024)
    if not current_app.extensions["preventvital"].passwords.verify(user.password_hash, current):
        audit.record("auth.password.change", "failure", actor_user_id=user.id, details={"reason": "bad_password"})
        raise ApiError(403, "reauthentication_failed", "Your current password is not correct.")
    with transaction() as s:
        s.add(user)
        given = current_auth_session().second_factor_at
        accounts.set_password(user, new)
        keep = accounts.start_session(user, second_factor_at=given)     # this browser gets a new token too
        accounts.revoke_all_sessions(user.id, keep_session_id=keep.id)
    audit.record("auth.password.change", actor_user_id=user.id, target_type="user", target_id=user.id)
    accounts.notify(user, "password_changed")
    return jsonify({"changed": True, "csrf_token": csrf_token()})


@bp.post("/auth/password/reset-request")
def reset_request():
    data = json_body({"email"}, {"email"})
    email = clean_email(data["email"])
    rate_limit("reset_request", client_ip())
    rate_limit("reset_request", email)
    current_app.extensions["preventvital"].tasks.submit(accounts.mail_password_reset, email)
    return jsonify({"message": GENERIC_RESET_MESSAGE}), 202


@bp.post("/auth/password/reset")
def reset_password():
    rate_limit("reset_confirm_ip", client_ip())
    data = json_body({"token", "new_password"}, {"token", "new_password"})
    token = require_str(data, "token", 200)
    new = require_str(data, "new_password", 1024)
    try:
        with transaction():
            user = accounts.consume_reset_token(token)
            accounts.set_password(user, new)
            accounts.revoke_all_sessions(user.id)
    except ApiError as err:
        audit.record("auth.password.reset", "failure", details={"reason": err.code})
        raise
    # The mailbox owner may sign in now, also when somebody else's guesses had blocked the account.
    forget_limits(user.email, "login_account", "login_account_total")
    audit.record("auth.password.reset", actor_user_id=user.id, target_type="user", target_id=user.id)
    accounts.notify(user, "password_changed")
    return jsonify({"reset": True, "second_factor_needed": is_staff(user)})
