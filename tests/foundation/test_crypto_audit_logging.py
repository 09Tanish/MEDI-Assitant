"""Field encryption and key rotation, append-only audit log, log redaction."""
from __future__ import annotations

import logging

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DatabaseError

from preventvital.core import crypto
from preventvital.core.audit import _clean
from preventvital.core.logredact import RedactingFilter, redact
from preventvital.models import AuditEvent

# ------------------------------------------------------------------ crypto
def test_roundtrip_and_tamper_detection():
    ring = crypto.KeyRing([crypto.generate_key()])
    token = ring.encrypt("synthetic health note")
    assert token.startswith("pv1:") and "synthetic" not in token
    assert ring.decrypt(token) == "synthetic health note"
    tampered = token[:-4] + ("AAAA" if token[-4:] != "AAAA" else "BBBB")
    with pytest.raises(crypto.EncryptionError):
        ring.decrypt(tampered)


def test_wrong_key_cannot_decrypt():
    token = crypto.KeyRing([crypto.generate_key()]).encrypt("x")
    with pytest.raises(crypto.EncryptionError):
        crypto.KeyRing([crypto.generate_key()]).decrypt(token)


def test_passphrase_keys_are_derived_and_short_ones_rejected():
    ring = crypto.KeyRing(["a-render-generated-secret-of-sufficient-length-1234"])
    assert ring.decrypt(ring.encrypt("ok")) == "ok"
    with pytest.raises(crypto.EncryptionError):
        crypto.KeyRing(["too-short"])
    with pytest.raises(crypto.EncryptionError):
        crypto.KeyRing([])


def test_health_data_is_encrypted_at_rest(api, db_session):
    user = api.register("cipher@example.test")
    api.grant("health_data_storage")
    api.put("/api/v1/me/profile", {"conditions": "synthetic-hypertension", "display_name": "Cipher Name"})
    raw = db_session.execute(text("SELECT display_name, health_data FROM user_profiles WHERE user_id=:u"),
                             {"u": user["id"]}).one()
    assert raw.display_name.startswith("pv1:") and raw.health_data.startswith("pv1:")
    assert "synthetic-hypertension" not in raw.health_data and "Cipher" not in raw.display_name


def test_key_rotation(app, api, db_session):
    from preventvital.cli import rotate_encryption
    user = api.register("rotate.key@example.test")
    api.grant("health_data_storage")
    api.put("/api/v1/me/profile", {"allergies": "synthetic-pollen"})
    old_key = "testing-only-key-never-use-for-real-data-0000"
    new_key = crypto.generate_key()

    crypto.set_keyring(crypto.KeyRing([new_key, old_key]))   # step 1: new key first, old still accepted
    assert api.get("/api/v1/me/profile").get_json()["profile"]["health"]["allergies"] == ["synthetic-pollen"]
    with app.app_context():
        assert rotate_encryption() == 1                     # step 2: re-encrypt
    crypto.set_keyring(crypto.KeyRing([new_key]))             # step 3: retire old key
    assert api.get("/api/v1/me/profile").get_json()["profile"]["health"]["allergies"] == ["synthetic-pollen"]
    raw = db_session.execute(text("SELECT health_data FROM user_profiles WHERE user_id=:u"), {"u": user["id"]}).scalar()
    with pytest.raises(crypto.EncryptionError):
        crypto.KeyRing([old_key]).decrypt(raw)


# ------------------------------------------------------------------- audit
def test_audit_events_for_sensitive_operations(api, db_session):
    api.register("audited@example.test")
    api.grant("health_data_storage")
    api.put("/api/v1/me/profile", {"age": 30})
    api.get("/api/v1/me/profile")
    api.post("/api/v1/me/consents/health_data_storage/withdraw")
    api.post("/api/v1/auth/logout")
    api.login("audited@example.test", "Wrong-Password-123")
    actions = [(e.action, e.outcome) for e in db_session.scalars(select(AuditEvent).order_by(AuditEvent.id))]
    assert actions == [("auth.register.request", "success"), ("auth.register", "success"), ("consent.grant", "success"), ("profile.update", "success"),
                       ("profile.read", "success"), ("consent.withdraw", "success"), ("auth.logout", "success"),
                       ("auth.login", "failure")]


def test_audit_never_stores_personal_values(api, db_session):
    api.register("leak.check@example.test")
    api.grant("health_data_storage")
    api.put("/api/v1/me/profile", {"conditions": "synthetic-secret-condition"})
    api.login("leak.check@example.test", "Wrong-Password-123")
    rows = db_session.execute(text("SELECT * FROM audit_events")).all()
    blob = repr(rows)
    assert "leak.check@example.test" not in blob and "synthetic-secret-condition" not in blob
    assert "Wrong-Password" not in blob
    ip = db_session.scalar(select(AuditEvent.ip_hmac).limit(1))
    assert ip and len(ip) == 64 and "127.0.0.1" not in blob


def test_audit_detail_allowlist():
    assert _clean({"purpose": "x", "email": "a@b.c", "health": {"age": 3}, "password": "p"}) == {"purpose": "x"}


def test_audit_log_is_append_only(api, db_session):
    api.register("append@example.test")
    with pytest.raises(DatabaseError, match="append-only"):
        db_session.execute(text("UPDATE audit_events SET outcome='success'"))
    db_session.rollback()
    with pytest.raises(DatabaseError, match="append-only"):
        db_session.execute(text("DELETE FROM audit_events"))
    db_session.rollback()
    event = db_session.scalar(select(AuditEvent).limit(1))
    event.outcome = "tampered"
    with pytest.raises(PermissionError):
        db_session.flush()
    db_session.rollback()


def test_user_can_see_own_activity_only(new_api):
    a, b = new_api(), new_api()
    a.register("act.a@example.test")
    b.register("act.b@example.test")
    b.post("/api/v1/auth/logout")
    events = a.get("/api/v1/me/audit-events").get_json()["events"]
    assert [e["action"] for e in events] == ["auth.register"]


# ----------------------------------------------------------------- logging
@pytest.mark.parametrize("raw, forbidden", [
    ("login failed for priya.sharma@example.test", "priya.sharma@example.test"),
    ("call +91 9876543210 now", "9876543210"),
    ("aadhaar 1234 5678 9012", "1234 5678 9012"),
    ("password=Hunter2-Secret", "Hunter2-Secret"),
    ("Authorization: Bearer abc.def.ghi", "abc.def.ghi"),
    ("token " + "A" * 43, "A" * 43),
])
def test_redaction(raw, forbidden):
    assert forbidden not in redact(raw)


def test_filter_redacts_formatted_args():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "user %s reset", ("someone@example.test",), None)
    RedactingFilter().filter(record)
    assert record.getMessage() == "user [EMAIL] reset"


@pytest.mark.parametrize("bad", ["blood pressure 126/80", "pv1:blood pressure", '{"value": 126}', None, ""])
def test_the_shared_encryption_check_rejects_anything_but_one_ciphertext_token(app, bad):
    from tests.encrypted_storage import decrypt_all
    with pytest.raises(AssertionError):
        decrypt_all([bad])
    with pytest.raises(AssertionError):
        decrypt_all([])
