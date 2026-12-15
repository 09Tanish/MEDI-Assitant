"""Account operations: registration, login sessions, password change and reset."""
from __future__ import annotations

import secrets
from datetime import timedelta

from flask import current_app, request, session
from sqlalchemy import select, update

from ..core.authz import AUTH_SESSION_KEY, current_auth_session, hash_token, settings
from ..core.db import get_session, utcnow
from ..core.errors import ApiError
from ..core.security import rotate_csrf_token
from ..models import PUBLIC_REGISTRATION_ROLE, AuthSession, PasswordResetToken, Role, User


def _ext():
    return current_app.extensions["preventvital"]


def check_password_policy(password, email: str | None = None) -> None:
    errors = _ext().passwords.policy_errors(password, email)
    if errors:
        raise ApiError(400, "weak_password", errors[0], details=errors)


def register(email: str, password: str) -> User:
    """Create a patient account. Roles can never be chosen by the registrant."""
    check_password_policy(password, email)
    s = get_session()
    if s.scalar(select(User.id).where(User.email == email)) is not None:
        raise ApiError(409, "account_exists", "An account with this email already exists.")
    role = s.scalar(select(Role).where(Role.name == PUBLIC_REGISTRATION_ROLE))
    user = User(email=email, password_hash=_ext().passwords.hash(password), password_changed_at=utcnow())
    user.roles.append(role)
    s.add(user)
    s.flush()  # assign the id now; the login session row references it
    return user


def authenticate(email: str, password: str) -> User | None:
    s = get_session()
    user = s.scalar(select(User).where(User.email == email))
    pw = _ext().passwords
    ok = pw.verify(user.password_hash if user else None, password)
    if not ok or user is None or user.status != "active":
        return None
    if pw.needs_rehash(user.password_hash):
        user.password_hash = pw.hash(password)
    return user


def start_session(user: User) -> AuthSession:
    cfg = settings()
    token = secrets.token_urlsafe(32)
    now = utcnow()
    auth = AuthSession(user_id=user.id, token_hash=hash_token(token), created_at=now, last_seen_at=now,
                       expires_at=now + timedelta(seconds=cfg["SESSION_ABSOLUTE_TIMEOUT_SECONDS"]),
                       user_agent=(request.headers.get("User-Agent") or "")[:200] or None)
    get_session().add(auth)
    user.last_login_at = now
    session[AUTH_SESSION_KEY] = token
    rotate_csrf_token()
    return auth


def end_session() -> AuthSession | None:
    auth = current_auth_session()
    if auth is not None:
        auth.revoked_at = utcnow()
    session.pop(AUTH_SESSION_KEY, None)
    rotate_csrf_token()
    return auth


def revoke_all_sessions(user_id: str, keep_session_id: str | None = None) -> None:
    stmt = update(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
    if keep_session_id:
        stmt = stmt.where(AuthSession.id != keep_session_id)
    get_session().execute(stmt.values(revoked_at=utcnow()))


def set_password(user: User, new_password: str) -> None:
    check_password_policy(new_password, user.email)
    user.password_hash = _ext().passwords.hash(new_password)
    user.password_changed_at = utcnow()


def issue_reset_token(user: User) -> str:
    s = get_session()
    now = utcnow()
    s.execute(update(PasswordResetToken)
              .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
              .values(used_at=now))  # only the newest link works
    token = secrets.token_urlsafe(32)
    s.add(PasswordResetToken(user_id=user.id, token_hash=hash_token(token), created_at=now,
                             expires_at=now + timedelta(seconds=settings()["PASSWORD_RESET_TTL_SECONDS"])))
    return token


def send_reset_email(email: str, token: str) -> None:
    cfg = settings()
    minutes = cfg["PASSWORD_RESET_TTL_SECONDS"] // 60
    link = f"{cfg['PUBLIC_BASE_URL']}/account/reset-password#token={token}"
    body = (f"Someone asked to reset the password for your PreventVital account.\n\n"
            f"Reset link (valid for {minutes} minutes, single use):\n{link}\n\n"
            f"Reset code: {token}\n\nIf you did not ask for this, ignore this email; your password stays the same.")
    _ext().mailer.send(email, "Reset your PreventVital password", body)


def consume_reset_token(token: str) -> User:
    s = get_session()
    row = s.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(token)))
    now = utcnow()
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise ApiError(400, "invalid_token", "This reset link is invalid or has expired.")
    user = s.get(User, row.user_id)
    if user is None or user.status != "active":
        raise ApiError(400, "invalid_token", "This reset link is invalid or has expired.")
    row.used_at = now
    return user
