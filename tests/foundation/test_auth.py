"""Registration, login, logout, sessions, passwords, reset, rate limiting and CSRF."""
from __future__ import annotations

import re
from datetime import timedelta

from sqlalchemy import select, text

from preventvital.core.db import utcnow
from preventvital.models import AuthSession, PasswordResetToken, User

from tests.production import production_app, set_env

from .conftest import PASSWORD, Api


# ------------------------------------------------------------ registration
def test_register_creates_patient_and_signs_in(api):
    user = api.register("new.user@example.test")
    assert user["roles"] == ["patient"]
    me = api.get("/api/v1/auth/me").get_json()
    assert me["signed_in"] and me["user"]["email"] == "new.user@example.test"


def test_email_is_normalised_and_validated(api):
    user = api.register("  Mixed.Case@Example.TEST ")
    assert user["email"] == "mixed.case@example.test"
    r = api.post("/api/v1/auth/register", {"email": "not-an-email"})
    assert r.status_code == 400 and r.get_json()["code"] == "invalid_email"


def test_duplicate_registration_changes_nothing_and_is_told_only_to_the_mailbox(app, api, new_api, db_session):
    api.register("dup@example.test")
    other = new_api()
    r = other.post("/api/v1/auth/register", {"email": "DUP@example.test"})
    assert r.status_code == 202 and r.get_json() == new_api().post("/api/v1/auth/register", {"email": "new@example.test"}).get_json()
    mail = app.extensions["preventvital"].mailer.outbox[-2]
    assert mail["to"] == "dup@example.test" and "already have" in mail["subject"] and "token" not in mail["body"]
    assert len(db_session.scalars(select(User.id).where(User.email == "dup@example.test")).all()) == 1


def test_weak_passwords_rejected(api):
    api.post("/api/v1/auth/register", {"email": "weak.user@example.test"})
    token = api.mailed_token("weak.user@example.test")
    for pw in ("short", "passwordpassword", "aaaaaaaaaaaaaaaa", "weak.user@example.test"):
        r = api.post("/api/v1/auth/register/confirm", {"token": token, "password": pw})
        assert r.status_code == 400 and r.get_json()["code"] == "weak_password", pw


def test_password_is_hashed_with_argon2id(api, db_session):
    api.register("hash@example.test")
    stored = db_session.scalar(select(User.password_hash).where(User.email == "hash@example.test"))
    assert stored.startswith("$argon2id$") and PASSWORD not in stored


# ------------------------------------------------------------------ login
def test_login_logout_cycle(api, new_api):
    api.register("cycle@example.test")
    assert api.post("/api/v1/auth/logout").status_code == 200
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is False
    r = api.login("cycle@example.test")
    assert r.status_code == 200 and r.get_json()["user"]["email"] == "cycle@example.test"


def test_invalid_credentials_are_generic(api, new_api):
    api.register("victim@example.test")
    other = new_api()
    wrong_pw = other.login("victim@example.test", "Wrong-Password-123")
    no_user = other.login("nobody@example.test", "Wrong-Password-123")
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.get_json() == no_user.get_json()


def test_disabled_account_cannot_log_in(api, new_api, db_session):
    api.register("disabled@example.test")
    db_session.execute(text("UPDATE users SET status='disabled' WHERE email='disabled@example.test'"))
    db_session.commit()
    assert new_api().login("disabled@example.test").status_code == 401
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is False, "existing session stops working"


# ---------------------------------------------------------------- sessions
def test_session_token_stored_only_as_hash(api, db_session):
    api.register("tokens@example.test")
    rows = db_session.scalars(select(AuthSession)).all()
    assert len(rows) == 1 and re.fullmatch(r"[0-9a-f]{64}", rows[0].token_hash)


def test_logout_revokes_server_side_session(app, api):
    api.register("replay@example.test")
    stolen_cookie = api.client.get_cookie("session").value
    api.post("/api/v1/auth/logout")
    attacker = app.test_client()
    attacker.set_cookie("session", stolen_cookie)
    assert attacker.get("/api/v1/auth/me").get_json()["signed_in"] is False


def test_idle_and_absolute_timeouts(api, db_session):
    api.register("timeout@example.test")
    db_session.execute(AuthSession.__table__.update().values(last_seen_at=utcnow() - timedelta(hours=2)))
    db_session.commit()
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is False

    api.login("timeout@example.test")
    db_session.execute(AuthSession.__table__.update().where(AuthSession.revoked_at.is_(None))
                       .values(expires_at=utcnow() - timedelta(seconds=1)))
    db_session.commit()
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is False


def test_session_cookie_flags(tmp_path, monkeypatch):
    set_env(monkeypatch)
    prod = production_app(tmp_path / "p.db", FORCE_HTTPS=False)
    assert prod.config["SESSION_COOKIE_SECURE"] is True
    assert prod.config["SESSION_COOKIE_HTTPONLY"] is True
    assert prod.config["SESSION_COOKIE_SAMESITE"] == "Lax"


# --------------------------------------------------------------- passwords
def test_password_change_requires_current_and_revokes_other_sessions(api, new_api):
    api.register("change@example.test")
    laptop = new_api()
    assert laptop.login("change@example.test").status_code == 200
    bad = api.post("/api/v1/auth/password/change", {"current_password": "nope-nope-nope", "new_password": "Another-Synth3tic-Pass"})
    assert bad.status_code == 403
    ok = api.post("/api/v1/auth/password/change", {"current_password": PASSWORD, "new_password": "Another-Synth3tic-Pass"})
    assert ok.status_code == 200
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is True, "current session kept"
    assert laptop.get("/api/v1/auth/me").get_json()["signed_in"] is False, "other sessions revoked"
    assert new_api().login("change@example.test", "Another-Synth3tic-Pass").status_code == 200


def _reset_token(app):
    body = app.extensions["preventvital"].mailer.outbox[-1]["body"]
    return re.search(r"Reset code: (\S+)", body).group(1)


def test_password_reset_flow(app, api, new_api, db_session):
    api.register("forgot@example.test")
    anon = new_api()
    r = anon.post("/api/v1/auth/password/reset-request", {"email": "forgot@example.test"})
    assert r.status_code == 202
    token = _reset_token(app)
    stored = db_session.scalar(select(PasswordResetToken.token_hash))
    assert stored != token, "only the hash is stored"
    assert anon.post("/api/v1/auth/password/reset", {"token": token, "new_password": "Brand-New-Synth3tic"}).status_code == 200
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is False, "all sessions revoked after reset"
    assert anon.login("forgot@example.test", "Brand-New-Synth3tic").status_code == 200
    reuse = anon.post("/api/v1/auth/password/reset", {"token": token, "new_password": "Yet-Another-Synth3tic"})
    assert reuse.status_code == 400 and reuse.get_json()["code"] == "invalid_token"


def test_password_reset_does_not_reveal_accounts(app, new_api):
    anon = new_api()
    r = anon.post("/api/v1/auth/password/reset-request", {"email": "ghost@example.test"})
    assert r.status_code == 202
    assert app.extensions["preventvital"].mailer.outbox == []


def test_expired_and_weak_reset_rejected(app, api, new_api, db_session):
    api.register("expire@example.test")
    anon = new_api()
    anon.post("/api/v1/auth/password/reset-request", {"email": "expire@example.test"})
    token = _reset_token(app)
    weak = anon.post("/api/v1/auth/password/reset", {"token": token, "new_password": "short"})
    assert weak.status_code == 400 and weak.get_json()["code"] == "weak_password"
    db_session.execute(PasswordResetToken.__table__.update().values(expires_at=utcnow() - timedelta(seconds=1)))
    db_session.commit()
    expired = anon.post("/api/v1/auth/password/reset", {"token": token, "new_password": "Brand-New-Synth3tic"})
    assert expired.status_code == 400


# ------------------------------------------------------------ rate limits
def test_login_rate_limited_per_account(make_app):
    app = make_app(RATE_LIMITS={"login_account": (3, 900), "login_ip": (100, 900), "register_ip": (10, 3600),
                                "reset_request": (5, 3600), "reset_confirm_ip": (20, 3600),
                                "reauth_account": (10, 900)})
    api = Api(app)
    api.register("limited@example.test")
    codes = [api.login("limited@example.test", "Wrong-Password-123").status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]
    blocked = api.login("limited@example.test")
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0


def test_registration_rate_limited(make_app):
    app = make_app(RATE_LIMITS={"login_account": (10, 900), "login_ip": (100, 900), "register_ip": (2, 3600),
                                "reset_request": (5, 3600), "reset_confirm_ip": (20, 3600),
                                "reauth_account": (10, 900)})
    api = Api(app)
    codes = [api.post("/api/v1/auth/register", {"email": f"r{i}@example.test"}).status_code
             for i in range(3)]
    assert codes[-1] == 429


# -------------------------------------------------------------------- CSRF
def test_csrf_required_for_state_changes(api):
    r = api.post("/api/v1/auth/register", {"email": "csrf@example.test"}, csrf=False)
    assert r.status_code == 403 and r.get_json()["code"] == "csrf_failed"
    r = api.post("/api/v1/auth/register", {"email": "csrf@example.test"}, csrf=False,
                 headers={"X-CSRF-Token": "forged"})
    assert r.status_code == 403


def test_cross_origin_rejected(api):
    r = api.post("/api/v1/auth/register", {"email": "origin@example.test"},
                 headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.get_json()["code"] == "bad_origin"


def test_csrf_token_rotates_on_login(api):
    api.refresh_csrf()
    before = api.csrf
    api.register("rotate@example.test")
    assert api.csrf != before
