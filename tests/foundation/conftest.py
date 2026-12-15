"""Fixtures for the PreventVital foundation tests. All data is synthetic."""
from __future__ import annotations

import itertools

import pytest
from sqlalchemy import select

from app import create_app

PASSWORD = "Synthetic-Passw0rd-For-Tests"
_counter = itertools.count(1)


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
    def register(self, email=None, password=PASSWORD):
        email = email or f"user{next(_counter)}@example.test"
        resp = self.post("/api/v1/auth/register", {"email": email, "password": password})
        assert resp.status_code == 201, resp.get_json()
        return resp.get_json()["user"]

    def login(self, email, password=PASSWORD):
        return self.post("/api/v1/auth/login", {"email": email, "password": password})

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
