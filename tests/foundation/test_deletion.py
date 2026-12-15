"""Account deletion workflows (immediate and scheduled)."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from preventvital.core.db import utcnow
from preventvital.models import (AuditEvent, AuthSession, ConsentRecord, DataDeletionRequest, User,
                                 UserProfile, UserRole)

from .conftest import PASSWORD, Api

CONFIRM = {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"}


def _setup_user(api, email):
    user = api.register(email)
    api.grant("health_data_storage")
    api.put("/api/v1/me/profile", {"age": 41, "conditions": "synthetic-condition", "display_name": "Del"})
    return user


def test_deletion_requires_password_and_confirmation(api):
    _setup_user(api, "careful@example.test")
    r = api.post("/api/v1/me/deletion-requests", {"password": PASSWORD, "confirm": "yes"})
    assert r.status_code == 400 and r.get_json()["code"] == "confirmation_required"
    r = api.post("/api/v1/me/deletion-requests", {"password": "Wrong-Password-123", "confirm": "DELETE MY ACCOUNT"})
    assert r.status_code == 403
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is True


def test_immediate_deletion_erases_account(api, new_api, db_session):
    user = _setup_user(api, "erase.me@example.test")
    r = api.post("/api/v1/me/deletion-requests", CONFIRM)
    assert r.status_code == 202 and r.get_json()["deletion_request"]["status"] == "completed"

    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is False
    assert new_api().login("erase.me@example.test").status_code == 401

    uid = user["id"]
    row = db_session.get(User, uid)
    assert row.status == "deleted" and row.email is None and row.password_hash is None
    assert db_session.get(UserProfile, uid) is None
    assert db_session.scalars(select(AuthSession).where(AuthSession.user_id == uid)).all() == []
    assert db_session.scalars(select(UserRole).where(UserRole.user_id == uid)).all() == []
    consents = db_session.scalars(select(ConsentRecord).where(ConsentRecord.user_id == uid)).all()
    assert consents and all(c.status == "withdrawn" and c.withdrawal_reason == "account_deletion" for c in consents)
    assert db_session.scalar(select(AuditEvent).where(AuditEvent.action == "account.erased")) is not None

    dump = "\n".join(db_session.connection().connection.driver_connection.iterdump())
    assert "erase.me@example.test" not in dump and "synthetic-condition" not in dump


def test_email_can_register_again_after_deletion(api, new_api):
    _setup_user(api, "again@example.test")
    api.post("/api/v1/me/deletion-requests", CONFIRM)
    assert new_api().register("again@example.test")["email"] == "again@example.test"


def test_scheduled_deletion_cancel_and_process(make_app):
    app = make_app(DELETION_GRACE_SECONDS=7 * 24 * 3600)
    api = Api(app)
    user = _setup_user(api, "later@example.test")
    req = api.post("/api/v1/me/deletion-requests", CONFIRM).get_json()["deletion_request"]
    assert req["status"] == "scheduled"
    again = api.post("/api/v1/me/deletion-requests", CONFIRM).get_json()["deletion_request"]
    assert again["id"] == req["id"], "only one scheduled request at a time"
    assert api.post(f"/api/v1/me/deletion-requests/{req['id']}/cancel").get_json()["deletion_request"]["status"] == "cancelled"
    assert api.post(f"/api/v1/me/deletion-requests/{req['id']}/cancel").status_code == 409

    req2 = api.post("/api/v1/me/deletion-requests", CONFIRM).get_json()["deletion_request"]
    runner = app.test_cli_runner()
    assert "Processed 0" in runner.invoke(args=["preventvital", "process-deletions"]).output, "not due yet"

    with app.extensions["preventvital"].db.session_factory() as s:
        s.get(DataDeletionRequest, req2["id"]).scheduled_for = utcnow() - timedelta(seconds=1)
        s.commit()
    out = runner.invoke(args=["preventvital", "process-deletions"]).output
    assert "Processed 1" in out
    with app.extensions["preventvital"].db.session_factory() as s:
        assert s.get(User, user["id"]).status == "deleted"
        assert s.get(DataDeletionRequest, req2["id"]).status == "completed"
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is False


def test_profile_delete_endpoint(api, db_session):
    user = _setup_user(api, "profile.only@example.test")
    assert api.delete("/api/v1/me/profile").status_code == 200
    assert db_session.get(UserProfile, user["id"]) is None
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is True
