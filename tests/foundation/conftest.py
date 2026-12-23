"""Fixtures for the PreventVital foundation tests. All data is synthetic."""
from __future__ import annotations

import itertools
import re
import time

import pytest
from sqlalchemy import select

from app import create_app

PASSWORD = "Synthetic-Passw0rd-For-Tests"
_counter = itertools.count(1)


def code_now(secret, steps=0):
    from preventvital.accounts.second_factor import totp
    return totp(secret, int(time.time()) // 30 + steps)


class Api:
    """Test client that fetches and sends the CSRF token like the real frontend will."""

    def __init__(self, app):
        self.app = app
        self.client = app.test_client()
        self.csrf = None

    def refresh_csrf(self):
        self.csrf = self.client.get("/api/v1/auth/csrf").get_json()["csrf_token"]

    def _call(self, method, path, json=None, csrf=True, headers=None):
        headers = dict(headers or {})
        if csrf and method != "GET":
            if self.csrf is None:
                self.refresh_csrf()
            headers["X-CSRF-Token"] = self.csrf
        resp = self.client.open(path, method=method, json=json, headers=headers)
        body = resp.get_json(silent=True) or {}
        if isinstance(body, dict) and "csrf_token" in body:
            self.csrf = body["csrf_token"]
        return resp

    def get(self, path, **kw):
        return self._call("GET", path, **kw)

    def post(self, path, json=None, **kw):
        return self._call("POST", path, json=json, **kw)

    def put(self, path, json=None, **kw):
        return self._call("PUT", path, json=json, **kw)

    def patch(self, path, json=None, **kw):
        return self._call("PATCH", path, json=json, **kw)

    def delete(self, path, json=None, **kw):
        return self._call("DELETE", path, json=json, **kw)

    # helpers
    def mailed_token(self, email):
        """The token in the newest message to this address (memory mail transport)."""
        box = self.app.extensions["preventvital"].mailer.outbox
        body = next(m["body"] for m in reversed(box) if m["to"] == email.strip().lower())
        return re.search(r"#token=(\S+)", body).group(1)

    def register(self, email=None, password=PASSWORD):
        """The whole way: ask for an account, open the mailed link, choose a password."""
        email = email or f"user{next(_counter)}@example.test"
        resp = self.post("/api/v1/auth/register", {"email": email})
        assert resp.status_code == 202, resp.get_json()
        resp = self.post("/api/v1/auth/register/confirm", {"token": self.mailed_token(email), "password": password})
        assert resp.status_code == 201, resp.get_json()
        return resp.get_json()["user"]

    def login(self, email, password=PASSWORD):
        """Signs in; a staff account also gives its second factor, as the pages do."""
        resp = self.login_password_only(email, password)
        if resp.status_code == 200 and resp.get_json()["second_factor"]:
            return self.second_factor()
        return resp

    def login_password_only(self, email, password=PASSWORD):
        return self.post("/api/v1/auth/login", {"email": email, "password": password})

    def second_factor(self):
        """Completes the staff sign-in that waits in this browser, setting the app up first when needed."""
        from preventvital.accounts import second_factor as sf
        from preventvital.core.authz import hash_token
        from preventvital.core.db import transaction
        from preventvital.models import AuthSession, StaffSecondFactor
        state = self.get("/api/v1/auth/me").get_json()["second_factor"]
        with self.client.session_transaction() as cookie:
            token = cookie["pv_auth"]
        with self.app.app_context(), transaction() as s:
            user_id = s.scalar(select(AuthSession.user_id).where(AuthSession.token_hash == hash_token(token)))
            row = s.get(StaffSecondFactor, user_id)
            if state == "verify":
                row.last_step = 0       # tests sign in more often than once in 30 seconds
                secret = row.secret
            else:
                setup_code = sf.issue_setup_code(user_id, None)
        if state == "verify":
            resp = self.post("/api/v1/auth/second-factor/verify", {"code": code_now(secret)})
        else:
            secret = self.post("/api/v1/auth/second-factor/setup", {"setup_code": setup_code}).get_json()["secret"]
            resp = self.post("/api/v1/auth/second-factor/setup/confirm", {"setup_code": setup_code, "code": code_now(secret)})
        assert resp.status_code == 200, resp.get_json()
        return resp

    def grant(self, purpose):
        version = next(p["notice_version"] for p in self.get("/api/v1/consents/purposes").get_json()["purposes"]
                       if p["purpose"] == purpose)
        return self.post("/api/v1/me/consents", {"purpose": purpose, "notice_version": version, "granted": True})


@pytest.fixture()
def make_app(tmp_path):
    def factory(**overrides):
        return create_app(db_path=str(tmp_path / "pv.db"), env="testing", overrides=overrides or None)
    return factory


@pytest.fixture()
def app(make_app):
    return make_app()


@pytest.fixture()
def api(app):
    return Api(app)


@pytest.fixture()
def new_api(app):
    """A second, independent browser against the same app."""
    return lambda: Api(app)


@pytest.fixture()
def db_session(app):
    s = app.extensions["preventvital"].db.session_factory()
    yield s
    s.close()


def make_admin(app, email="admin@example.test"):
    """Create an admin directly in the database (as the CLI does)."""
    from preventvital.models import ROLE_ADMIN, Role, User
    ext = app.extensions["preventvital"]
    with ext.db.session_factory() as s:
        user = User(email=email, password_hash=ext.passwords.hash(PASSWORD))
        user.roles.append(s.scalar(select(Role).where(Role.name == ROLE_ADMIN)))
        s.add(user)
        s.commit()
        return user.id
