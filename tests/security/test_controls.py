"""Phase 24: limits, encrypted chats, audit seals, maintenance, monitoring and decoder restriction."""
from __future__ import annotations

import io
import sqlite3
import time
from datetime import timedelta

import pytest
from cryptography.fernet import Fernet
from PIL import Image
from sqlalchemy import text

from chatbot import storage
from preventvital.core import audit, audit_seal, crypto
from preventvital.core.db import independent_session, utcnow
from preventvital.core.ratelimit import RateLimiter
from preventvital.labs.files import UploadRejected, open_image
from preventvital.models import AuthSession, User
from preventvital.operations import maintenance, security_monitor
from preventvital.privacy import ledger
from tests.foundation.conftest import PASSWORD
from tests.interpretation.conftest import confirm_report, staff
from tests.labs.conftest import consented


# ---------------------------------------------------------------------- limits
def test_rate_limiter_forgets_idle_keys():
    now = [0.0]
    lim = RateLimiter(clock=lambda: now[0])
    for i in range(3000):
        lim.hit(f"login:{i}", 5, 60)
        now[0] += 1
    assert len(lim._hits) < 1200
    assert lim.first_block("x", 60) and not lim.first_block("x", 60)


def test_blocked_requests_still_count_the_same(make_app):
    lim = RateLimiter(clock=lambda: 0.0)
    assert [lim.hit("k", 2, 60)[0] for _ in range(4)] == [True, True, False, False]


def test_anonymous_chat_is_limited_but_emergencies_are_answered(make_app):
    client = make_app(RATE_LIMITS={"medibot_write": (2, 60)}).test_client()
    for _ in range(2):
        assert client.post("/api/chat", json={"message": "hello"}).status_code == 200
    r = client.post("/api/chat", json={"message": "hello"})
    assert r.status_code == 429 and "112" in r.get_json()["error"] and r.headers["Retry-After"]
    r = client.post("/api/chat", json={"message": "I have crushing chest pain and cannot breathe"})
    assert r.status_code == 200 and r.get_json()["response"]["intent"] == "emergency"
    assert client.get("/api/conversations").status_code == 200       # reading is never limited


def test_anonymous_memory_is_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MAX_SESSIONS", 5)
    monkeypatch.setattr(storage, "MAX_CONVERSATIONS", 3)
    monkeypatch.setattr(storage, "MAX_MESSAGES", 4)
    store = storage.SessionStore(storage.Database(tmp_path / "m.db"))
    for i in range(20):
        store.get(f"s{i}", "o")
    assert len(store._sessions) == 5 and "s19" in store._sessions
    sess = store.get("s19", "o")
    for _ in range(10):
        conv = store.new_conversation(sess)
    assert len(sess["conversations"]) == 3 and conv["id"] in sess["conversations"]
    for i in range(10):
        store.add_exchange(sess, conv, f"m{i}", {"text": "r"})
    assert len(conv["messages"]) == 4 and conv["messages"][-2]["text"] == "m9"


# ---------------------------------------------------------------------- saved anonymous chats
def _save_chat(app, words="SYNTHETIC-PRIVATE-WORDS"):
    client = app.test_client()
    assert client.post("/api/settings", json={"persist": True}).status_code == 200
    assert client.post("/api/chat", json={"message": words}).status_code == 200
    return client, app.extensions["medibot_store"].db


def test_saved_chats_are_encrypted_and_old_plain_ones_still_open(app):
    client, db = _save_chat(app)
    raw = sqlite3.connect(db.db.url.removeprefix("sqlite:///"))
    stored = str(raw.execute("SELECT title FROM conversations").fetchall()
                 + raw.execute("SELECT content FROM messages").fetchall())
    assert "SYNTHETIC-PRIVATE-WORDS" not in stored
    owner = raw.execute("SELECT owner FROM conversations").fetchone()[0]
    raw.execute("UPDATE conversations SET title='old plain title'")
    raw.commit()
    loaded = db.load_conversations(owner)[0]
    assert loaded["title"] == "old plain title" and loaded["messages"][0]["text"] == "SYNTHETIC-PRIVATE-WORDS"
    assert db.reseal_all() == 1
    assert "old plain title" not in str(raw.execute("SELECT title FROM conversations").fetchall())


def test_saved_chats_follow_key_rotation(app, monkeypatch):
    _, db = _save_chat(app)
    old, new = "testing-only-key-never-use-for-real-data-0000", Fernet.generate_key().decode()
    owner = sqlite3.connect(db.db.url.removeprefix("sqlite:///")).execute("SELECT owner FROM conversations").fetchone()[0]
    try:
        crypto.set_keyring(crypto.KeyRing([new, old]))
        assert "1 saved anonymous chat" in app.test_cli_runner().invoke(args=["preventvital", "rotate-encryption"]).output
        crypto.set_keyring(crypto.KeyRing([new]))
        assert db.load_conversations(owner)[0]["messages"][0]["text"] == "SYNTHETIC-PRIVATE-WORDS"
    finally:
        crypto.set_keyring(crypto.KeyRing([old]))


# ---------------------------------------------------------------------- audit seals
def _events(app, n=3):
    with app.app_context():
        for i in range(n):
            audit.record("test.event", details={"count": i})


def _seal_and_verify(app, seal=True):
    with app.app_context(), independent_session() as s:
        if seal:
            audit_seal.seal(s, settle=timedelta(0))
        return audit_seal.verify(s)


@pytest.mark.parametrize("change", [
    "UPDATE audit_events SET outcome='failure' WHERE id=2", "DELETE FROM audit_events WHERE id=2",
    "UPDATE audit_events SET details='{\"count\":9}' WHERE id=2", "DELETE FROM audit_seals WHERE id=1"])
def test_audit_seals_show_changes(app, change):
    _events(app)
    assert _seal_and_verify(app)["status"] == "ok"
    _events(app)
    assert _seal_and_verify(app) == {"status": "ok", "seals": 2, "unverifiable": 0, "last_seal": 2}
    with app.app_context(), independent_session() as s:
        # The table refuses changes through triggers. Seals are for somebody who can remove those first.
        for (name,) in s.execute(text("SELECT name FROM sqlite_master WHERE type='trigger'")).all():
            s.execute(text(f'DROP TRIGGER "{name}"'))   # nosec B608
        s.connection().exec_driver_sql(change)
    assert _seal_and_verify(app, seal=False)["status"] == "broken"
    with app.app_context(), independent_session() as s:
        out = security_monitor.status(s, app.extensions["preventvital"])
    assert "audit_log_changed" in {a["code"] for a in out["alerts"]}


def test_new_events_are_not_sealed_until_they_settle(app):
    _events(app)
    with app.app_context(), independent_session() as s:
        assert audit_seal.seal(s) is None


# ---------------------------------------------------------------------- maintenance and monitoring
def test_maintenance_erases_an_account_again_after_a_restore(app, api, db_session):
    user = api.register()
    r = api.post("/api/v1/me/deletion-requests", {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"})
    assert r.status_code in (200, 201, 202), r.get_json()
    with app.app_context():
        assert ledger.ids("account") == [user["id"]]
        assert ledger.path().stat().st_mode & 0o777 == 0o600
        with independent_session() as s:            # what restoring an older backup would bring back
            u = s.get(User, user["id"])
            u.status, u.email, u.password_hash, u.deleted_at = "active", "restored@example.test", "x", None
        out = maintenance.run()
        assert out["counts"]["erased_again_after_restore"] == 1 and out["failed"] == []
        with independent_session() as s:
            u = s.get(User, user["id"])
            assert u.status == "deleted" and u.email is None
        assert maintenance.run()["counts"]["erased_again_after_restore"] == 0


def test_maintenance_removes_old_sign_in_records_only(app, api):
    api.register()
    with app.app_context():
        with independent_session() as s:
            row = s.query(AuthSession).one()
            s.add(AuthSession(user_id=row.user_id, token_hash="a" * 64, created_at=utcnow() - timedelta(days=60),
                              last_seen_at=utcnow() - timedelta(days=60), expires_at=utcnow() - timedelta(days=59)))
        assert maintenance.run()["counts"]["ended_sessions"] == 1
    assert api.get("/api/v1/auth/me").get_json()["signed_in"] is True


def test_one_failing_step_does_not_stop_the_others(app, monkeypatch):
    def boom(s, cfg):
        raise RuntimeError("synthetic")
    monkeypatch.setattr(maintenance, "STEPS", (("vita_conversations", boom),) + maintenance.STEPS[-2:])
    with app.app_context():
        out = maintenance.run()
    assert out["failed"] == ["vita_conversations"] and "audit_events_sealed" in out["counts"]
    assert app.test_cli_runner().invoke(args=["preventvital", "maintenance"]).exit_code == 1


def test_old_saved_chats_are_deleted(app):
    _, db = _save_chat(app)
    assert db.purge_older_than(time.time() - 86400) == 0
    assert db.purge_older_than(time.time() + 1) == 1


def test_security_status_has_counts_and_no_identities(app, api, new_api):
    user = api.register("someone@example.test")
    stranger = new_api()
    for _ in range(3):
        stranger.login("someone@example.test", "wrong-password-123")
    assert api.get("/api/v1/admin/security/status").status_code == 403
    admin = staff(app, new_api, "admin", "admin@example.test")
    r = admin.get("/api/v1/admin/security/status")
    assert r.status_code == 200
    body = r.get_json()
    assert body["counts"]["failed_sign_ins"] == 3 and body["counts"]["refused_missing_role"] >= 1
    raw = r.get_data(as_text=True)
    assert "someone@" not in raw and user["id"] not in raw and "127.0.0.1" not in raw


def test_waiting_reports_and_unlinked_files_raise_alerts(app, api):
    consented(api)
    rid, _ = confirm_report(api)
    ext = app.extensions["preventvital"]
    from pathlib import Path

    from preventvital.labs.models import LabExtractionJob
    with app.app_context(), independent_session() as s:
        s.add(LabExtractionJob(user_id=api.get("/api/v1/auth/me").get_json()["user"]["id"], report_id=rid,
                               status="queued", attempt=1, created_at=utcnow() - timedelta(hours=2)))
    orphan = Path(ext.cfg["LAB_STORAGE_DIR"]) / ("f" * 32)
    orphan.write_bytes(b"synthetic")
    with app.app_context(), independent_session() as s:
        out = security_monitor.status(s, ext)
    assert {"reports_waiting", "unlinked_files"} <= {a["code"] for a in out["alerts"]}
    assert orphan.exists()                       # reported, never removed on its own


# ---------------------------------------------------------------------- uploaded images
@pytest.mark.parametrize("fmt", ["TIFF", "GIF", "BMP", "ICO", "PPM"])
def test_other_image_decoders_are_never_used(app, fmt):
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), "white").save(buf, fmt)
    with pytest.raises(UploadRejected):
        open_image(buf.getvalue(), app.extensions["preventvital"].cfg)
