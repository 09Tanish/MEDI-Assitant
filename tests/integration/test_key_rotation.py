"""Phase 13: key rotation re-encrypts every encrypted column and every stored report file.

Every user, value and report here is SYNTHETIC. Keys are generated per test and never stored.
"""
from __future__ import annotations

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import func, select, text

import preventvital
from preventvital.core import crypto
from preventvital.labs.files import EncryptedFileStore
from preventvital.labs.models import LabReport
from tests.health.conftest import bp
from tests.interpretation.conftest import confirm_report
from tests.labs.conftest import consented

INCIDENT = {"category": "incorrect_information", "reported_severity": "no_harm",
            "description": "Synthetic incident text for a key rotation test."}


def _encrypted_columns():
    from preventvital.models import Base
    return [(t.name, c) for t in Base.metadata.sorted_tables for c in t.columns
            if type(c.type).__name__.startswith("Encrypted")]


def test_rotation_targets_cover_every_encrypted_column(app):
    from preventvital.cli import rotation_targets
    covered = {(m.__table__.name, a) for m, attrs in rotation_targets().items() for a in attrs}
    in_schema = {(t, c.name) for t, c in _encrypted_columns()}
    assert in_schema, "no encrypted columns found"
    assert in_schema - covered == set(), "encrypted columns that key rotation would leave on the old key"


def _seed_every_kind_of_record(api):
    consented(api)                                               # account, consents, audit
    for purpose in ("health_tracking", "medical_history_storage", "personalized_ai", "conversation_memory"):
        assert api.grant(purpose).status_code in (200, 201), purpose
    rid, ids = confirm_report(api)                               # lab report, observations, revisions, file
    assert api.get(f"/api/v1/labs/observations/{ids['glucose_fasting']}/interpretation").status_code in (200, 409)
    assert api.post("/api/v1/health/vitals", bp()).status_code == 201
    assert api.post("/api/v1/vita/messages", {"message": "Explain my latest lab report"}).status_code == 200
    assert api.post("/api/v1/assurance/incidents", INCIDENT).status_code == 201
    # Phase 20: a second upload of the same file (review item + decision) and a post-confirmation correction
    confirm_report(api)
    group = api.get("/api/v1/data-quality/review").get_json()["groups"][0]
    assert api.post(f"/api/v1/data-quality/review/{group['group_id']}/decision",
                    {"decision": "distinct_measurements", "reason": "synthetic"}).status_code == 201
    assert api.post(f"/api/v1/data-quality/observations/{ids['hba1c']}/amendments",
                    {"value": "6.2", "reason": "synthetic typo", "expected_version": 0}).status_code == 201
    return rid


def _decrypt_everything(db) -> int:
    n = 0
    with db.engine.connect() as conn:
        for table, col in _encrypted_columns():
            for (raw,) in conn.execute(text(f'SELECT "{col.name}" FROM "{table}" WHERE "{col.name}" IS NOT NULL')):  # nosec B608
                col.type.process_result_value(raw, conn.dialect)  # raises EncryptionError with a wrong key
                n += 1
    return n


def test_rotation_reencrypts_every_value_and_file_so_the_old_key_can_be_retired(app, api, monkeypatch):
    from preventvital.cli import rotate_encryption, rotate_lab_encryption
    ext = app.extensions["preventvital"]
    rid = _seed_every_kind_of_record(api)
    store = EncryptedFileStore(ext.cfg["LAB_STORAGE_DIR"])
    with ext.db.session_factory() as s:
        key = s.scalar(select(LabReport.storage_key).where(LabReport.id == rid))
    original_file = store.get(key)
    original = crypto.get_keyring()
    old_keys = preventvital._data_keys(ext.cfg)
    new_key = Fernet.generate_key().decode()
    try:
        crypto.set_keyring(crypto.KeyRing([new_key, *old_keys]))
        with app.app_context():
            rotate_encryption()
            counts = rotate_lab_encryption()
        with ext.db.session_factory() as s:
            n_reports = s.scalar(select(func.count()).select_from(LabReport))   # the seed uploads one file twice
        assert counts["files"] == n_reports == 2 and counts["rows"] > 10
        crypto.set_keyring(crypto.KeyRing([new_key]))              # old keys retired
        assert _decrypt_everything(ext.db) > 20                     # every encrypted value opens with the new key
        assert store.get(key) == original_file                     # the report file too, unchanged in content
        assert api.get("/api/ready").status_code == 200
        r = api.get(f"/api/v1/labs/reports/{rid}/summary")
        assert r.status_code == 200
        # and new records are written with the new key
        assert api.post("/api/v1/health/vitals", bp(sys=131)).status_code == 201
        assert _decrypt_everything(ext.db) > 20
        crypto.set_keyring(crypto.KeyRing(list(old_keys)))          # the old key alone can no longer read them
        with pytest.raises(crypto.EncryptionError):
            _decrypt_everything(ext.db)
    finally:
        crypto.set_keyring(original)


def test_interrupted_database_rotation_leaves_every_value_readable_with_both_keys(app, api, monkeypatch):
    """Files are re-encrypted before the database transaction commits. If the commit fails, files are on the new
    key and rows on the old one: both stay readable while both keys are configured, and rerunning completes it."""
    from preventvital.cli import rotate_lab_encryption
    from preventvital.core import db as core_db
    ext = app.extensions["preventvital"]
    rid = _seed_every_kind_of_record(api)
    original = crypto.get_keyring()
    old_keys = preventvital._data_keys(ext.cfg)
    new_key = Fernet.generate_key().decode()
    real = core_db.independent_session
    try:
        crypto.set_keyring(crypto.KeyRing([new_key, *old_keys]))

        class Boom(RuntimeError):
            pass

        from contextlib import contextmanager

        @contextmanager
        def failing_session():
            with real() as s:
                yield s
                raise Boom("simulated failure before commit")

        monkeypatch.setattr("preventvital.operations.keys.independent_session", failing_session)
        with app.app_context(), pytest.raises(Boom):
            rotate_lab_encryption()
        monkeypatch.setattr("preventvital.operations.keys.independent_session", real)
        assert _decrypt_everything(ext.db) > 20                     # mixed state, both keys: all readable
        store = EncryptedFileStore(ext.cfg["LAB_STORAGE_DIR"])
        with ext.db.session_factory() as s:
            key = s.scalar(select(LabReport.storage_key).where(LabReport.id == rid))
        assert store.get(key)
        assert not [p for p in store.dir.iterdir() if p.name.startswith(".tmp-")]
        with app.app_context():
            rotate_lab_encryption()                                 # rerun completes the rotation
        crypto.set_keyring(crypto.KeyRing([new_key]))
        assert _decrypt_everything(ext.db) > 20 and store.get(key)
    finally:
        crypto.set_keyring(original)


def test_rotation_refuses_invalid_or_missing_keys():
    with pytest.raises(crypto.EncryptionError):
        crypto.KeyRing([])
    with pytest.raises(crypto.EncryptionError):  # a different key cannot open existing ciphertext
        token = "pv1:" + Fernet(Fernet.generate_key()).encrypt(b"x").decode()
        crypto.KeyRing(["a-different-synthetic-key-that-opens-nothing-00"]).decrypt(token)
