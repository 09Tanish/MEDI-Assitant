"""Phase 13 final verification: PostgreSQL backup and restoration with every kind of record.

Disposable PostgreSQL databases and directories only; every user, value and report is SYNTHETIC.
"""
from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from preventvital.config import normalize_database_url
from tests.integration.test_key_rotation import _seed_every_kind_of_record
from tests.interpretation.conftest import SYNTHETIC_BORDERLINE, staff
from tests.knowledge.conftest import QUELLIN, ingest, kconfig

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import backup  # noqa: E402

POSTGRES_URL = os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL")
needs_pg = pytest.mark.skipif(not POSTGRES_URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL")
# Tables whose contents must survive a restore exactly (spec §4): accounts, consents, audit, encrypted labs, VITA
# history, health profile, clinical governance records and safety incidents.
MUST_SURVIVE = ("users", "consent_records", "audit_events", "lab_reports", "lab_observations", "lab_revisions",
                "vita_conversations", "vita_messages", "health_observations", "clinical_rule_configs",
                "incident_reports", "dq_review_items", "dq_review_decisions", "lab_amendments")


@pytest.fixture()
def backup_key(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("PREVENTVITAL_BACKUP_KEY", key)
    return key


@pytest.fixture()
def pg_db():
    """A new, empty PostgreSQL database, dropped afterwards."""
    base = normalize_database_url(POSTGRES_URL)
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    names = []

    def new():
        name = "pv_bk_" + os.urandom(4).hex()
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
        names.append(name)
        return make_url(base).set(database=name).render_as_string(hide_password=False)
    yield new
    with admin.connect() as conn:
        for name in names:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


def _counts(url, tables):
    eng = create_engine(normalize_database_url(url))
    try:
        with eng.connect() as conn:
            return {t: conn.execute(text(f'SELECT COUNT(*) FROM "{t}"')).scalar_one() for t in tables}  # nosec B608
    finally:
        eng.dispose()


# ----------------------------------------------------------------- client selection
def _fake_tool(path: Path, version: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\necho 'pg_dump (PostgreSQL) {version}'\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def test_client_matching_the_server_major_version_is_chosen(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "PG_LIB", tmp_path / "pg")
    monkeypatch.setattr(backup, "_server_major", lambda url: 16)
    _fake_tool(tmp_path / "pg" / "17" / "bin" / "pg_dump", "17.2")
    want = _fake_tool(tmp_path / "pg" / "16" / "bin" / "pg_dump", "16.4")
    monkeypatch.setattr(backup.shutil, "which", lambda name: str(tmp_path / "pg" / "17" / "bin" / name))
    assert backup._pg_tool("pg_dump", "postgresql://x/y") == str(want)


def test_missing_or_mismatched_client_is_refused_clearly(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "PG_LIB", tmp_path / "none")
    monkeypatch.setattr(backup, "_server_major", lambda url: 16)
    monkeypatch.setattr(backup.shutil, "which", lambda name: None)
    with pytest.raises(backup.BackupError, match="not installed: install postgresql-client-16"):
        backup._pg_tool("pg_dump", "postgresql://x/y")
    newer = _fake_tool(tmp_path / "bin" / "pg_dump", "17.2")
    monkeypatch.setattr(backup.shutil, "which", lambda name: str(newer))
    with pytest.raises(backup.BackupError, match="version 17 but the server is version 16"):
        backup._pg_tool("pg_dump", "postgresql://x/y")
    older = _fake_tool(tmp_path / "old" / "pg_dump", "15.8")
    monkeypatch.setattr(backup.shutil, "which", lambda name: str(older))
    with pytest.raises(backup.BackupError, match="version 15 but the server is version 16"):
        backup._pg_tool("pg_dump", "postgresql://x/y")


def test_connection_failure_reports_no_credentials(tmp_path, backup_key):
    url = "postgresql://synthetic_user:Synthetic-Secret-Pw-123@127.0.0.1:1/nowhere"
    with pytest.raises(backup.BackupError) as err:
        backup.create_backup(url, None, str(tmp_path / "b"))
    message = str(err.value)
    assert "cannot connect" in message
    for leak in ("Synthetic-Secret-Pw-123", "synthetic_user", "127.0.0.1", "nowhere"):
        assert leak not in message


def test_rehearsal_requires_data_keys(tmp_path, backup_key, monkeypatch):
    monkeypatch.delenv("PREVENTVITAL_DATA_KEYS", raising=False)
    with pytest.raises(backup.BackupError, match="PREVENTVITAL_DATA_KEYS must be set"):
        backup.rehearse(f"sqlite:///{tmp_path / 'x.db'}", None, str(tmp_path / "b"))


# ----------------------------------------------------------------- full PostgreSQL round trip
@needs_pg
def test_postgresql_round_trip_preserves_every_kind_of_record(make_app, tmp_path, pg_db, backup_key, monkeypatch):
    import preventvital
    from tests.foundation.conftest import Api
    from tests.integration.test_key_rotation import _decrypt_everything
    src = pg_db()
    flask_app = make_app(**kconfig(tmp_path, DATABASE_URL=src, LAB_STORAGE_DIR=str(tmp_path / "files")))
    ingest(flask_app, QUELLIN, "quellin.md", approve=True)
    api = Api(flask_app)
    _seed_every_kind_of_record(api)
    admin = staff(flask_app, lambda: Api(flask_app), "admin", "admin.backup@example.test")
    assert admin.post("/api/v1/admin/clinical/rules", SYNTHETIC_BORDERLINE).status_code == 201  # governance record
    before = _counts(src, MUST_SURVIVE)
    assert all(before.values()), before
    ext = flask_app.extensions["preventvital"]
    bundle = backup.create_backup(src, ext.cfg["LAB_STORAGE_DIR"], str(tmp_path / "bk"))
    assert backup.verify_backup(str(bundle))["status"] == "ok"

    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", ",".join(preventvital._data_keys(ext.cfg)))
    target, files = pg_db(), tmp_path / "restored-files"
    result = backup.restore_backup(str(bundle), target, str(files))
    assert result["status"] == "ok", result
    assert result["data_key_check"]["failed"] == 0 and result["data_key_check"]["decrypted"] >= 20
    assert _counts(target, MUST_SURVIVE) == before
    n_reports = before["lab_reports"]                                # the seed uploads the same file twice
    assert result["report_files"] == n_reports and len([p for p in files.iterdir() if len(p.name) == 32]) == n_reports
    restored = type(ext.db)(normalize_database_url(target))
    assert _decrypt_everything(restored) > 20                        # every encrypted value opens after restore

    # wrong data key: restore still refuses to call it good, and reports counts only (no row data)
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", Fernet.generate_key().decode())
    bad = backup.restore_backup(str(bundle), pg_db(), str(tmp_path / "files-2"))
    assert bad["status"] == "failed" and bad["data_key_check"]["failed"] > 0
    text_out = repr(bad)
    for leak in ("example.test", "glucose", "Synthetic incident", "mg/dL"):
        assert leak not in text_out

    # an unsafe target (the live source database) is refused
    with pytest.raises(backup.BackupError, match="not empty"):
        backup.restore_backup(str(bundle), src, str(tmp_path / "files-3"))


@needs_pg
def test_corrupted_postgresql_bundle_is_rejected_without_data(make_app, tmp_path, pg_db, backup_key):
    src = pg_db()
    from preventvital import migrate
    migrate.upgrade(src)
    bundle = backup.create_backup(src, None, str(tmp_path / "bk"))
    data = bytearray(bundle.read_bytes())
    data[len(data) // 2] ^= 0xFF
    bundle.write_bytes(bytes(data))
    with pytest.raises(backup.BackupError) as err:
        backup.restore_backup(str(bundle), pg_db(), str(tmp_path / "f"))
    assert "Synthetic" not in str(err.value)
