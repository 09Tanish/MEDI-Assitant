"""
Authentication state and authorization checks.

* current_user() resolves the server-side AuthSession for this browser.
* @login_required / @roles_required guard endpoints.
* owned_query() / get_owned_or_404() are the ONLY way to load patient-owned
  rows: they always filter by the signed-in user, and report another user's
  row as 404 (never revealing it exists) while auditing the attempt.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta
from functools import wraps

from flask import current_app, g, session
from sqlalchemy import select

from ..models import AuthSession, User
from . import audit
from .db import get_session, utcnow
from .errors import ApiError

AUTH_SESSION_KEY = "pv_auth"
_TOUCH_INTERVAL = timedelta(seconds=60)


def settings() -> dict:
    return current_app.extensions["preventvital"].cfg


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_auth_session() -> AuthSession | None:
    current_user()
    return g.get("_pv_auth")


def current_user() -> User | None:
    if "_pv_user" in g:
        return g._pv_user
    user, auth = None, None
    token = session.get(AUTH_SESSION_KEY)
    if isinstance(token, str) and token:
        s = get_session()
        auth = s.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
        now = utcnow()
        idle = timedelta(seconds=settings()["SESSION_IDLE_TIMEOUT_SECONDS"])
        if auth and auth.revoked_at is None and auth.expires_at > now and auth.last_seen_at + idle > now:
            candidate = s.get(User, auth.user_id)
            if candidate is not None and candidate.status == "active":
                user = candidate
                if now - auth.last_seen_at > _TOUCH_INTERVAL:
                    auth.last_seen_at = now
                    s.commit()
        if user is None:
            auth = None
            session.pop(AUTH_SESSION_KEY, None)
    g._pv_user, g._pv_auth = user, auth
    return user


def require_user() -> User:
    user = current_user()
    if user is None:
        raise ApiError(401, "authentication_required", "Please sign in.")
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        require_user()
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*roles: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = require_user()
            if not user.role_names & set(roles):
                audit.record("authz.denied", "denied", actor_user_id=user.id,
                             details={"required_roles": roles, "reason": "missing_role"})
                raise ApiError(403, "forbidden", "You do not have permission to do this.")
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def owned_query(model):
    user = require_user()
    return select(model).where(model.user_id == user.id)


def get_owned_or_404(model, obj_id: str):
    user = require_user()
    s = get_session()
    obj = s.scalar(owned_query(model).where(model.id == obj_id))
    if obj is None:
        owner = s.scalar(select(model.user_id).where(model.id == obj_id))
        if owner is not None:
            audit.record("authz.cross_user_denied", "denied", actor_user_id=user.id,
                         target_type=model.__tablename__, target_id=obj_id)
        raise ApiError(404, "not_found", "Not found.")
    return obj
