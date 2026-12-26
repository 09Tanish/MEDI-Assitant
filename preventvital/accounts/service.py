"""Account operations: registration, sign-in sessions, password change and reset, security notices."""
from __future__ import annotations

import secrets
from collections.abc import Callable
from datetime import timedelta

from flask import current_app, request, session
from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from ..core import audit
from ..core.authz import AUTH_SESSION_KEY, current_auth_session, forget_resolved_user, hash_token, pending_sign_in, settings
from ..core.db import get_session, transaction, utcnow
from ..core.errors import ApiError, clean_email
from ..core.security import rotate_csrf_token
from ..core.models import PUBLIC_REGISTRATION_ROLE, AuthSession, PasswordResetToken, Role, User
from ..privacy import ledger
from . import second_factor

IF_NOT_YOU = ("If this was not you, choose a new password at once: {base}/account/forgot-password\n"
              "and tell the people who run this service.")
NOTICES = {
    "password_changed": ("Your PreventVital password was changed",
                         "The password of your PreventVital account was changed. Other devices were signed out."),
    "second_factor_set": ("Authenticator app set up", "An authenticator app was set up for your PreventVital staff account."),
    "second_factor_removed": ("Second sign-in step removed", "The authenticator app of your PreventVital staff account was "
                              "removed and every device was signed out. An administrator has the code to set up a new one."),
    "recovery_code_used": ("A recovery code was used", "A recovery code was used to sign in to your PreventVital staff account."),
    "recovery_codes_new": ("New recovery codes", "New recovery codes were made for your PreventVital staff account. "
                           "The earlier ones no longer work."),
    "second_factor_failing": ("Wrong sign-in codes for your account", "Somebody entered your correct password and then several "
                              "wrong codes for the second sign-in step. The step is locked for a short time."),
}


def _ext():
    return current_app.extensions["preventvital"]


def check_password_policy(password, email: str | None = None) -> None:
    errors = _ext().passwords.policy_errors(password, email)
    if errors:
        raise ApiError(400, "weak_password", errors[0], details=errors)


# ----------------------------------------------------------------- registration (AUD-06-006)
# 1. The visitor enters an address. The answer is the same for every address.
# 2. Only the mailbox shows what happens next: a link to finish, or "you already have an account".
# 3. The link is a signed statement "this address asked for an account", so nothing is stored about people who never
#    finish. The password is chosen after the link was opened: nobody can prepare an account for another person's address.
def _registration_signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="preventvital-registration-v1")


def mail_registration(email: str) -> None:
    """Runs as an account task, never while the visitor waits."""
    s, base = get_session(), settings()["PUBLIC_BASE_URL"]
    status = s.scalar(select(User.status).where(User.email == email))
    if status is None:
        hours = settings()["REGISTRATION_TTL_SECONDS"] // 3600
        link = f"{base}/account/confirm#token={_registration_signer().dumps(email)}"
        subject = "Finish creating your PreventVital account"
        body = (f"Open this link to choose a password and finish your account. It works for {hours} hours:\n{link}\n\n"
                f"If you did not ask for an account, ignore this message. No account exists until the link is used.")
    elif status == "active":
        subject = "You already have a PreventVital account"
        body = (f"Somebody asked for a new account with this address. You already have one, and nothing was changed.\n\n"
                f"Sign in: {base}/overview\nForgot your password? {base}/account/forgot-password")
    else:
        return
    _ext().tasks.deliver(email, subject, body)


_registration_rules: list[tuple[Callable, Callable]] = []


def on_registration(check: Callable, claim: Callable) -> None:
    """check(s, cfg, email, code) before the mail; claim(s, cfg, email, user_id) in the transaction that makes the account."""
    if (check, claim) not in _registration_rules:
        _registration_rules.append((check, claim))


def check_registration(email: str, code) -> None:
    for check, _claim in _registration_rules:
        check(get_session(), settings(), email, code)


def create_confirmed_account(token: str, password: str) -> User:
    """Create a patient account for the address in a registration link. Roles can never be chosen by the registrant."""
    refused = ApiError(400, "invalid_token", "This link is invalid, too old or was already used. "
                                             "Sign in, or ask for a new link.")
    try:
        email = clean_email(_registration_signer().loads(token, max_age=settings()["REGISTRATION_TTL_SECONDS"]))
    except BadData as exc:
        raise refused from exc
    s = get_session()
    if s.scalar(select(User.id).where(User.email == email)) is not None:
        raise refused
    check_password_policy(password, email)
    user = User(email=email, password_hash=_ext().passwords.hash(password), password_changed_at=utcnow())
    user.roles.append(s.scalar(select(Role).where(Role.name == PUBLIC_REGISTRATION_ROLE)))
    s.add(user)
    try:
        s.flush()       # assigns the id now; two uses of the link at the same moment end here (unique address)
    except IntegrityError as exc:
        raise refused from exc
    for _check, claim in _registration_rules:       # pilot/service.py: uses the invitation up, or refuses the account
        claim(s, settings(), email, user.id)
    return user


# ----------------------------------------------------------------- sign-in and sessions
def authenticate(email: str, password: str) -> User | None:
    """The same database and hashing work for a known, an unknown and a disabled account."""
    s, pw = get_session(), _ext().passwords
    row = s.execute(select(User.id, User.password_hash, User.status).where(User.email == email)).first()
    ok = pw.verify(row.password_hash if row else None, password)
    if not ok or row is None or row.status != "active":
        return None
    user = s.get(User, row.id)
    if pw.needs_rehash(user.password_hash):
        user.password_hash = pw.hash(password)
    return user


def start_session(user: User, *, second_factor_at=None, lifetime: int | None = None) -> AuthSession:
    """A new session with a new token. The session this browser had before ends, so none stays open unseen."""
    cfg, s, now = settings(), get_session(), utcnow()
    before = session.get(AUTH_SESSION_KEY)
    if isinstance(before, str) and before:
        s.execute(update(AuthSession).where(AuthSession.token_hash == hash_token(before), AuthSession.revoked_at.is_(None))
                  .values(revoked_at=now))
    token = secrets.token_urlsafe(32)
    auth = AuthSession(user_id=user.id, token_hash=hash_token(token), created_at=now, last_seen_at=now,
                       expires_at=now + timedelta(seconds=lifetime or cfg["SESSION_ABSOLUTE_TIMEOUT_SECONDS"]),
                       user_agent=(request.headers.get("User-Agent") or "")[:200] or None,
                       second_factor_at=second_factor_at)
    s.add(auth)
    s.flush()
    user.last_login_at = now
    session[AUTH_SESSION_KEY] = token
    rotate_csrf_token()
    forget_resolved_user()
    return auth


def end_session() -> AuthSession | None:
    pending = pending_sign_in()
    auth = pending[1] if pending else current_auth_session()
    if auth is not None:
        auth.revoked_at = utcnow()
    session.pop(AUTH_SESSION_KEY, None)
    rotate_csrf_token()
    return auth


def revoke_all_sessions(user_id: str, keep_session_id: str | None = None) -> int:
    stmt = update(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
    if keep_session_id:
        stmt = stmt.where(AuthSession.id != keep_session_id)
    return get_session().execute(stmt.values(revoked_at=utcnow())).rowcount


# ----------------------------------------------------------------- passwords (AUD-06-002)
def set_password(user: User, new_password: str) -> None:
    check_password_policy(new_password, user.email)
    user.password_hash = _ext().passwords.hash(new_password)
    user.password_changed_at = utcnow()
    _close_reset_tokens(user.id)
    ledger.record_after_commit(get_session(), "password", [ledger.at_this_moment(user.id, user.password_changed_at)])


def _close_reset_tokens(user_id: str) -> None:
    get_session().execute(update(PasswordResetToken).where(PasswordResetToken.user_id == user_id,
                                                           PasswordResetToken.used_at.is_(None)).values(used_at=utcnow()))


def mail_password_reset(email: str) -> None:
    """Runs as an account task. Issues a link for an active account; for any other address nothing happens."""
    cfg = settings()
    with transaction() as s:
        user = s.scalar(select(User).where(User.email == email, User.status == "active"))
        token = issue_reset_token(user) if user is not None else None
    if user is None:
        audit.record("auth.password.reset_request", "failure", details={"reason": "unknown_account"})
        return
    audit.record("auth.password.reset_request", actor_user_id=user.id, target_type="user", target_id=user.id)
    minutes = cfg["PASSWORD_RESET_TTL_SECONDS"] // 60
    link = f"{cfg['PUBLIC_BASE_URL']}/account/reset-password#token={token}"
    _ext().tasks.deliver(email, "Reset your PreventVital password", (
        f"Someone asked to reset the password for your PreventVital account.\n\n"
        f"Reset link (valid for {minutes} minutes, single use):\n{link}\n\n"
        f"Reset code: {token}\n\nIf you did not ask for this, ignore this email; your password stays the same."))


def issue_reset_token(user: User) -> str:
    s, now = get_session(), utcnow()
    _close_reset_tokens(user.id)        # only the newest link works
    token = secrets.token_urlsafe(32)
    s.add(PasswordResetToken(user_id=user.id, token_hash=hash_token(token), created_at=now,
                             expires_at=now + timedelta(seconds=settings()["PASSWORD_RESET_TTL_SECONDS"])))
    return token


def consume_reset_token(token: str) -> User:
    """Marks the token as used in one conditional statement, so of many simultaneous uses exactly one succeeds."""
    s, digest, now = get_session(), hash_token(token), utcnow()
    taken = s.execute(update(PasswordResetToken).where(
        PasswordResetToken.token_hash == digest, PasswordResetToken.used_at.is_(None),
        PasswordResetToken.expires_at > now).values(used_at=now)).rowcount
    user = s.get(User, s.scalar(select(PasswordResetToken.user_id).where(PasswordResetToken.token_hash == digest))) \
        if taken == 1 else None
    if user is None or user.status != "active":
        raise ApiError(400, "invalid_token", "This reset link is invalid or has expired.")
    return user


def restart_second_factor(user: User, issued_by: str | None) -> str:
    """Account recovery for staff: app and recovery codes are forgotten, every session ends, a new setup code starts."""
    second_factor.remove(user.id)
    revoke_all_sessions(user.id)
    return second_factor.issue_setup_code(user.id, issued_by)


# ----------------------------------------------------------------- notices
def notify(user: User, kind: str) -> None:
    """Tell the owner of the account about a security change, outside the request."""
    if user.email:
        _ext().tasks.submit(_mail_notice, user.email, kind)


def _mail_notice(email: str, kind: str) -> None:
    subject, text = NOTICES[kind]
    _ext().tasks.deliver(email, subject, text + "\n\n" + IF_NOT_YOU.format(base=settings()["PUBLIC_BASE_URL"]))
