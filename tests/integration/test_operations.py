"""Phase 13 operations: readiness, safe failure states, persistent encrypted storage, backup and restore.

Disposable databases and directories only; every user and report is SYNTHETIC.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from preventvital.labs.files import MARKER, EncryptedFileStore, StorageUnavailable
from preventvital.labs.models import LabReport
from tests.interpretation.conftest import confirm_report
from tests.labs.conftest import consented, sample, upload

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import backup  # noqa: E402


def _store_dir(flask_app) -> Path:
    return Path(flask_app.extensions["preventvital"].cfg["LAB_STORAGE_DIR"])


def _ready(client):
    r = client.get("/api/ready")
    return r.status_code, r.get_json()


# ------------------------------------------------------------------ readiness
def test_readiness_reports_components_without_sensitive_details(app, api):
    code, body = _ready(api.client)
    assert code == 200 and body["status"] == "ready"
    assert set(body["checks"]) == {"database", "encryption", "report_storage", "emergency_recognition", "recovery"}
    assert body["version"] == "0.13.0" and body["release"] == "R1-rc.1"
    text = json.dumps(body)
    for leak in (str(_store_dir(app)), "sqlite:", "@", "Traceback"):
        assert leak not in text


def test_readiness_fails_when_stored_files_disappear(app, api):
    consented(api)
    rid, _ = confirm_report(api)
    assert _ready(api.client)[0] == 200
    store = _store_dir(app)
    with app.extensions["preventvital"].db.session_factory() as s:
        key = s.scalar(select(LabReport.storage_key).where(LabReport.id == rid))
    (store / key).unlink()                                         # a file referenced by the database is gone
    code, body = _ready(api.client)
    assert code == 503 and body["checks"]["report_storage"]["code"] == "stored_files_missing"


def test_readiness_detects_a_replaced_or_wiped_storage_volume(app, api):
    consented(api)
    confirm_report(api)
    store = _store_dir(app)
    (store / MARKER).unlink()                                      # what an ephemeral disk looks like after restart
    code, body = _ready(api.client)
    assert code == 503 and body["checks"]["report_storage"]["code"] == "storage_marker_missing"


def test_storage_permissions_are_private(app, api):
    consented(api)
    confirm_report(api)
    store = _store_dir(app)
    assert store.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in store.iterdir())
    os.chmod(store, 0o755)
    code, body = _ready(api.client)
    assert code == 503 and body["checks"]["report_storage"]["code"] == "storage_permissions_too_open"


# ------------------------------------------------------------------ failure states
def test_full_storage_refuses_upload_safely_and_saves_nothing(make_app):
    from tests.foundation.conftest import Api
    flask_app = make_app(LAB_STORAGE_MIN_FREE_BYTES=1 << 62)    # more than any disk: "full"
    client = Api(flask_app)
    consented(client)
    data, ext = sample("report_text_basic")
    r = upload(client, data, "synthetic" + ext)
    assert r.status_code == 503 and r.get_json()["code"] == "storage_unavailable"
    assert "Traceback" not in r.get_data(as_text=True)
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        assert s.scalar(select(func.count()).select_from(LabReport)) == 0
    assert _ready(client.client)[1]["checks"]["report_storage"]["code"] == "storage_low_space"


def test_unwritable_storage_refuses_upload_safely(make_app, tmp_path):
    from tests.foundation.conftest import Api
    blocker = tmp_path / "not-a-directory"
    blocker.write_text("x")
    flask_app = make_app(LAB_STORAGE_DIR=str(blocker / "files"))
    client = Api(flask_app)
    consented(client)
    data, ext = sample("report_text_basic")
    r = upload(client, data, "synthetic" + ext)
    assert r.status_code == 503 and r.get_json()["code"] == "storage_unavailable"


def test_store_raises_storage_unavailable_instead_of_oserror(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(StorageUnavailable):
        EncryptedFileStore(blocker / "sub").put(b"%PDF-synthetic")


def test_database_outage_gives_safe_json_503(app, api):
    api.register("outage@example.test")
    ext = app.extensions["preventvital"]
    dead = create_engine("postgresql+psycopg://nobody@127.0.0.1:1/none", connect_args={"connect_timeout": 1})
    good_engine, good_factory = ext.db.engine, ext.db.session_factory
    ext.db.engine, ext.db.session_factory = dead, sessionmaker(bind=dead, expire_on_commit=False)
    try:
        r = api.get("/api/v1/me/profile")
        assert r.status_code == 503 and r.get_json()["code"] == "service_unavailable"
        assert "112" in r.get_json()["error"] and "psycopg" not in r.get_data(as_text=True)
        code, body = _ready(api.client)
        assert code == 503 and body["checks"]["database"]["code"] == "database_unreachable"
        # the anonymous MediBot chat does not depend on the PreventVital database
        assert api.client.post("/api/chat", json={"message": "hello"}).status_code == 200
    finally:
        ext.db.engine, ext.db.session_factory = good_engine, good_factory
        dead.dispose()


# ------------------------------------------------------------------ backup and restore
@pytest.fixture()
def backup_key(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PREVENTVITAL_BACKUP_KEY", key)
    return key


def test_backup_verify_and_isolated_restore_round_trip(app, api, tmp_path, backup_key, monkeypatch):
    consented(api)
    confirm_report(api)
    confirm_report(api, sample_date="2026-06-10")
    ext = app.extensions["preventvital"]
    url, store = ext.cfg["DATABASE_URL"], str(_store_dir(app))
    bundle = backup.create_backup(url, store, str(tmp_path / "backups"))
    assert bundle.stat().st_mode & 0o777 == 0o600
    raw = bundle.read_bytes()
    assert b"Sunrise" not in raw and b"%PDF" not in raw and b"example.test" not in raw   # encrypted bundle
    v = backup.verify_backup(str(bundle))
    assert v["status"] == "ok" and v["files"] == 3   # two report files and the store marker
    assert v["revision"] == "0024"

    # restore into a NEW database and directory, proving the data keys still decrypt everything
    from preventvital import _data_keys
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", ",".join(_data_keys(ext.cfg)))
    target = f"sqlite:///{tmp_path / 'restored.db'}"
    result = backup.restore_backup(str(bundle), target, str(tmp_path / "restored-files"))
    assert result["status"] == "ok", result
    assert result["report_files"] == 2 and result["data_key_check"]["failed"] == 0
    assert result["data_key_check"]["decrypted"] >= 2


def test_restore_refuses_non_empty_targets(app, api, tmp_path, backup_key):
    consented(api)
    confirm_report(api)
    ext = app.extensions["preventvital"]
    bundle = backup.create_backup(ext.cfg["DATABASE_URL"], str(_store_dir(app)), str(tmp_path / "b"))
    with pytest.raises(backup.BackupError, match="not empty"):
        backup.restore_backup(str(bundle), ext.cfg["DATABASE_URL"], str(tmp_path / "x"))  # the live database
    full = tmp_path / "full"
    full.mkdir()
    (full / "something").write_text("x")
    with pytest.raises(backup.BackupError, match="not empty"):
        backup.restore_backup(str(bundle), f"sqlite:///{tmp_path / 'new.db'}", str(full))


def test_tampered_bundle_or_wrong_key_is_rejected(app, api, tmp_path, backup_key, monkeypatch):
    consented(api)
    confirm_report(api)
    ext = app.extensions["preventvital"]
    bundle = backup.create_backup(ext.cfg["DATABASE_URL"], str(_store_dir(app)), str(tmp_path / "b"))
    data = bytearray(bundle.read_bytes())
    data[len(data) // 2] ^= 0x01
    bundle.write_bytes(bytes(data))
    with pytest.raises(backup.BackupError, match="checksum"):
        backup.verify_backup(str(bundle))
    bundle.with_suffix(".pvbak.sha256").unlink()      # without the side file the frame MAC still catches it
    with pytest.raises(backup.BackupError, match="wrong backup key|modified"):
        backup.verify_backup(str(bundle))
    monkeypatch.setenv("PREVENTVITAL_BACKUP_KEY", Fernet.generate_key().decode())
    with pytest.raises(backup.BackupError):
        backup.verify_backup(str(bundle))


def test_backup_key_must_differ_from_data_keys(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PREVENTVITAL_BACKUP_KEY", key)
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", key)
    with pytest.raises(backup.BackupError, match="must not be one of the data keys"):
        backup._backup_fernet(None)


POSTGRES_URL = os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL")


@pytest.mark.skipif(not POSTGRES_URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run the PostgreSQL rehearsal")
def test_postgresql_backup_rehearsal(tmp_path, backup_key, monkeypatch):
    """pg_dump -> encrypted bundle -> pg_restore into a NEW throw-away database -> validate -> drop."""
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", Fernet.generate_key().decode())   # synthetic; empty database
    from sqlalchemy import text

    from preventvital import migrate
    from preventvital.config import normalize_database_url
    base = normalize_database_url(POSTGRES_URL)
    name = "pv_src_" + os.urandom(4).hex()
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        from sqlalchemy.engine import make_url
        src = make_url(base).set(database=name).render_as_string(hide_password=False)
        migrate.upgrade(src)
        out = backup.rehearse(src, None, str(tmp_path / "b"))
        assert out["verify"]["status"] == "ok" and out["restore"]["status"] == "ok", out
        assert out["restore"]["revision"] == "0024"
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


# ------------------------------------------------------------------ logs
def test_access_log_and_json_format_hold_no_personal_data(make_app, caplog, monkeypatch):
    import logging

    from preventvital.ops import JsonFormatter
    from tests.foundation.conftest import Api
    flask_app = make_app(ACCESS_LOG=True)
    client = Api(flask_app)
    caplog.set_level(logging.INFO)
    consented(client, "log.check@example.test")
    rid, _ = confirm_report(client)
    client.get(f"/api/v1/labs/reports/{rid}?q=secret-query")
    lines = [JsonFormatter().format(r) for r in caplog.records]
    text = "\n".join(lines)
    access = [json.loads(x) for x in lines if '"logger":"preventvital.access"' in x]
    assert access and all({"method", "route", "status", "duration_ms", "request_id"} <= set(a) for a in access)
    assert any(a["route"] == "/api/v1/labs/reports/<report_id>" for a in access)
    for leak in ("log.check@example.test", rid, "secret-query", "Sunrise Diagnostics", "synthetic.pdf"):
        assert leak not in text, leak
    # Phase 18B (controlled fix of an intermittent failure): the report value "138" can occur by chance inside a
    # random request id, timestamp or duration, so numeric leaks are checked in every field except those three.
    random_fields = {"request_id", "ts", "duration_ms", "time", "created"}
    for line in lines:
        rec = json.loads(line)
        for key, value in rec.items():
            if key not in random_fields:
                assert "138" not in json.dumps(value), (key, value)


def test_readiness_detects_data_key_that_cannot_open_stored_files(app, api, monkeypatch):
    from preventvital.core import crypto
    consented(api)
    confirm_report(api)
    assert _ready(api.client)[0] == 200
    original = crypto.get_keyring()
    crypto.set_keyring(crypto.KeyRing(["a-different-synthetic-key-that-opens-nothing-00"]))
    try:
        code, body = _ready(api.client)
        assert code == 503 and body["checks"]["report_storage"]["code"] == "data_key_mismatch"
    finally:
        crypto.set_keyring(original)


def test_store_from_an_earlier_release_is_adopted_but_an_empty_volume_is_not(tmp_path):
    old = tmp_path / "old"
    old.mkdir(mode=0o700)
    (old / ("a" * 32)).write_bytes(b"ciphertext")
    assert EncryptedFileStore(old).adopt_existing() is True and (old / MARKER).exists()
    empty = tmp_path / "empty"
    empty.mkdir(mode=0o700)
    assert EncryptedFileStore(empty).adopt_existing() is False and not (empty / MARKER).exists()
    assert EncryptedFileStore(empty).health(expected_files=3)["code"] == "storage_marker_missing"


def test_key_rotation_reencrypts_files_atomically_and_old_key_can_be_retired(app, api, monkeypatch):
    from preventvital.cli import rotate_lab_encryption
    from preventvital.core import crypto
    consented(api)
    rid, _ = confirm_report(api)
    store = EncryptedFileStore(_store_dir(app))
    with app.extensions["preventvital"].db.session_factory() as s:
        key = s.scalar(select(LabReport.storage_key).where(LabReport.id == rid))
    plain = store.get(key)
    import preventvital
    original = crypto.get_keyring()
    old_keys = preventvital._data_keys(app.extensions["preventvital"].cfg)
    new_key = Fernet.generate_key().decode()
    try:
        crypto.set_keyring(crypto.KeyRing([new_key] + list(old_keys)))
        # An interrupted rotation (rename fails) leaves the original file whole and readable.
        before = (store.dir / key).read_bytes()
        monkeypatch.setattr(os, "replace", lambda *a, **k: (_ for _ in ()).throw(OSError("simulated crash")))
        with pytest.raises(OSError):
            store.rotate(key)
        monkeypatch.undo()
        assert (store.dir / key).read_bytes() == before
        assert not [p for p in store.dir.iterdir() if p.name.startswith(".tmp-")]
        with app.app_context():
            counts = rotate_lab_encryption()
        assert counts["files"] >= 1
        crypto.set_keyring(crypto.KeyRing([new_key]))              # old key retired
        assert store.get(key) == plain
        assert _ready(api.client)[0] == 200
    finally:
        crypto.set_keyring(original)


# ------------------------------------------------- readiness: remaining failure modes (Phase 13 final verification)
def test_readiness_detects_a_database_at_the_wrong_revision(app, api):
    from sqlalchemy import text
    engine = app.extensions["preventvital"].db.engine
    with engine.begin() as conn:
        head = conn.scalar(text("SELECT version_num FROM alembic_version"))
        conn.execute(text("UPDATE alembic_version SET version_num = '0001'"))   # e.g. code deployed, migrate not run
    try:
        code, body = _ready(api.client)
        assert code == 503 and body["checks"]["database"] == {"status": "error", "code": "migrations_pending"}
    finally:
        with engine.begin() as conn:
            conn.execute(text("UPDATE alembic_version SET version_num = :h"), {"h": head})
    assert _ready(api.client)[0] == 200


def test_readiness_detects_missing_or_unusable_encryption_keys(monkeypatch):
    from types import SimpleNamespace

    from preventvital import ops
    from preventvital.core import crypto
    missing = SimpleNamespace(cfg={"ENV_NAME": "production", "DATA_KEYS": ""})
    assert ops._keys_check(missing) == {"status": "error", "code": "data_keys_missing"}

    class Broken:
        def encrypt(self, value):
            raise ValueError("synthetic failure")
    monkeypatch.setattr(crypto, "get_keyring", lambda: Broken())
    present = SimpleNamespace(cfg={"ENV_NAME": "production", "DATA_KEYS": "synthetic"})
    out = ops._keys_check(present)
    assert out == {"status": "error", "code": "encryption_unavailable"} and "synthetic" not in json.dumps(out)


def test_readiness_detects_a_stored_file_that_cannot_be_decrypted(app, api):
    consented(api)
    rid, _ = confirm_report(api)
    with app.extensions["preventvital"].db.session_factory() as s:
        key = s.scalar(select(LabReport.storage_key).where(LabReport.id == rid))
    (_store_dir(app) / key).write_bytes(b"not a valid encrypted file")          # damaged or foreign file
    code, body = _ready(api.client)
    assert code == 503 and body["checks"]["report_storage"]["code"] == "data_key_mismatch"


def test_readiness_reports_unreadable_storage_by_code_only(app, api, monkeypatch):
    def denied(self, *a, **k):
        raise PermissionError(13, "Permission denied", "/secret/path/of/the/volume")
    monkeypatch.setattr(EncryptedFileStore, "health", denied)
    r = api.client.get("/api/ready")
    assert r.status_code == 503 and r.get_json()["checks"]["report_storage"] == {
        "status": "error", "code": "storage_unreadable"}
    assert "/secret/path" not in r.get_data(as_text=True)


def test_an_erased_account_stays_erased_after_restoring_an_older_backup(app, api, tmp_path, backup_key, monkeypatch):
    """Phase 24: the backup still holds the account; the ledger beside the report files lets maintenance erase it."""
    from app import create_app
    from preventvital.operations import maintenance
    from preventvital.core.db import independent_session
    from preventvital.models import User
    from preventvital.privacy.ledger import LEDGER_NAME
    from tests.foundation.conftest import PASSWORD

    uid = consented(api)["id"]
    confirm_report(api)
    ext = app.extensions["preventvital"]
    bundle = backup.create_backup(ext.cfg["DATABASE_URL"], str(_store_dir(app)), str(tmp_path / "b"))
    r = api.post("/api/v1/me/deletion-requests", {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"})
    assert r.status_code in (200, 201, 202)
    ledger = _store_dir(app) / LEDGER_NAME
    assert uid in ledger.read_text() and "@" not in ledger.read_text()

    url, files = f"sqlite:///{tmp_path / 'restored.db'}", tmp_path / "restored-files"
    assert backup.restore_backup(str(bundle), url, str(files), erasure_ledger=str(ledger))["status"] == "ok"
    restored = create_app(db_path=str(tmp_path / "r.db"), env="testing",
                          overrides={"DATABASE_URL": url, "LAB_STORAGE_DIR": str(files)})
    with restored.app_context():
        with independent_session() as s:
            assert s.get(User, uid).status == "active"                 # the backup brought the account back
        assert maintenance.run()["counts"]["erased_again_after_restore"] == 1
        with independent_session() as s:
            assert s.get(User, uid).status == "deleted" and s.query(LabReport).count() == 0
    assert [p.name for p in files.iterdir() if len(p.name) == 32] == []
