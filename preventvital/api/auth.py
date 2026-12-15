"""Authentication endpoints."""
from __future__ import annotations

from flask import current_app, jsonify
from sqlalchemy import select

from ..accounts import service as accounts
from ..core import audit
from ..core.authz import current_auth_session, current_user, login_required, require_user
from ..core.db import transaction
from ..core.errors import ApiError, clean_email, json_body, require_str
from ..core.security import csrf_token
from ..models import User
from . import bp, client_ip, rate_limit

GENERIC_LOGIN_ERROR = "Invalid email or password."
GENERIC_RESET_MESSAGE = "If an account exists for that email, we have sent password reset instructions."


def user_json(user: User) -> dict:
    return {"id": user.id, "email": user.email, "roles": sorted(user.role_names),
            "created_at": user.created_at.isoformat()}


@bp.get("/auth/csrf")
def get_csrf():
    return jsonify({"csrf_token": csrf_token()})


@bp.post("/auth/register")
def register():
    rate_limit("register_ip", client_ip())
    data = json_body({"email", "password"}, {"email", "password"})
    email = clean_email(data["email"])
    password = require_str(data, "password", 1024)
    try:
        with transaction():
            user = accounts.register(email, password)
            accounts.start_session(user)
    except ApiError as err:
        if err.code == "account_exists":
            audit.record("auth.register", "failure", details={"reason": "duplicate"})
        raise
    audit.record("auth.register", actor_user_id=user.id, target_type="user", target_id=user.id)
    return jsonify({"user": user_json(user), "csrf_token": csrf_token()}), 201


@bp.post("/auth/login")
def login():
    data = json_body({"email", "password"}, {"email", "password"})
    email = clean_email(data["email"])
    rate_limit("login_ip", client_ip())
    rate_limit("login_account", email)
    password = require_str(data, "password", 1024)
    with transaction():
        user = accounts.authenticate(email, password)
        if user is not None:
            accounts.start_session(user)
    if user is None:
        audit.record("auth.login", "failure", details={"reason": "invalid_credentials"})
        raise ApiError(401, "invalid_credentials", GENERIC_LOGIN_ERROR)
    audit.record("auth.login", actor_user_id=user.id, target_type="user", target_id=user.id)
    return jsonify({"user": user_json(user), "csrf_token": csrf_token()})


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
    return jsonify({"signed_in": user is not None, "user": user_json(user) if user else None})


@bp.post("/auth/password/change")
@login_required
def change_password():
    user = require_user()
    rate_limit("reauth_account", user.id)
    data = json_body({"current_password", "new_password"}, {"current_password", "new_password"})
    current = require_str(data, "current_password", 1024)
    new = require_str(data, "new_password", 1024)
    if not get_ext_passwords().verify(user.password_hash, current):
        audit.record("auth.password.change", "failure", actor_user_id=user.id, details={"reason": "bad_password"})
        raise ApiError(403, "reauthentication_failed", "Your current password is not correct.")
    with transaction() as s:
        s.add(user)
        accounts.set_password(user, new)
        keep = current_auth_session()
        accounts.revoke_all_sessions(user.id, keep_session_id=keep.id if keep else None)
    audit.record("auth.password.change", actor_user_id=user.id, target_type="user", target_id=user.id)
    return jsonify({"changed": True})


@bp.post("/auth/password/reset-request")
def reset_request():
    data = json_body({"email"}, {"email"})
    email = clean_email(data["email"])
    rate_limit("reset_request", client_ip())
    rate_limit("reset_request", email)
    token = None
    with transaction() as s:
        user = s.scalar(select(User).where(User.email == email, User.status == "active"))
        if user is not None:
            token = accounts.issue_reset_token(user)
    if user is not None and token:
        accounts.send_reset_email(email, token)
        audit.record("auth.password.reset_request", actor_user_id=user.id, target_type="user", target_id=user.id)
    else:
        audit.record("auth.password.reset_request", "failure", details={"reason": "unknown_account"})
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
    audit.record("auth.password.reset", actor_user_id=user.id, target_type="user", target_id=user.id)
    return jsonify({"reset": True})


def get_ext_passwords():
    return current_app.extensions["preventvital"].passwords
