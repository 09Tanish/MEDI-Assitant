"""A restored database stays closed until its recovery is finished (Phase 17, DR-02).

Every person and value is SYNTHETIC, and so are the names that confirm. Backup and restore are real, on SQLite and PostgreSQL.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, delete, select, text

from preventvital import migrate
from preventvital.assurance import access, suspension
from preventvital.core import audit_seal, recovery
from preventvital.accounts import second_factor
from preventvital.core.db import independent_session, transaction, utcnow
from preventvital.core.models import AuthSession, RecoveryLock, StaffSecondFactor, User
from preventvital.operations import maintenance, security_monitor
from preventvital.operations import recovery as steps
from preventvital.privacy import ledger, ledger_copy
from tests.foundation.conftest import Api, PASSWORD, make_admin, make_app  # noqa: F401
from tests.integration.test_backup_postgres import backup_key, needs_pg, pg_db  # noqa: F401
from tests.integration.test_deletions_after_restore import _one_of_each, _person

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import backup  # noqa: E402

BOTH = pytest.mark.parametrize("kind", ["sqlite", pytest.param("postgresql", marks=needs_pg)])
NEW_PASSWORD = "Another long synthetic passphrase 9"


def finish(app, given=None):
    """The whole recovery as an operator does it, with two invented names."""
    with app.app_context():
        counts = steps.reconcile(given)
        with independent_session() as s:
            shown = steps.lists(s, steps._current(s))
        for item, value in shown.items():
            steps.confirm(item, "Synthetic Reviewer", steps._code(value))
        steps.open_again("Synthetic Operator")
    return counts


class Site:
    """A service with people, a backup of it, changes after that backup, and the loss."""

    def __init__(self, make_app, tmp_path, kind, request):  # noqa: F811
        self.make_app, self.tmp = make_app, tmp_path
        self.new_db = request.getfixturevalue("pg_db") if kind == "postgresql" else None
        self.n = 0
        self.url, self.files = self.target(), tmp_path / "files"
        self.app = make_app(DATABASE_URL=self.url, LAB_STORAGE_DIR=str(self.files))

    def target(self):
        self.n += 1
        return self.new_db() if self.new_db else f"sqlite:///{self.tmp / f'db{self.n}.sqlite'}"

    def restore(self, bundle, given="live"):
        url, files = self.target(), self.tmp / f"restored{self.n}"
        path = str(self.files / ledger.LEDGER_NAME) if given == "live" else given
        out = backup.restore_backup(str(bundle), url, str(files), erasure_ledger=path)
        return self.make_app(DATABASE_URL=url, LAB_STORAGE_DIR=str(files)), out


@pytest.fixture()
def site(make_app, tmp_path, backup_key, kind, request):  # noqa: F811
    return Site(make_app, tmp_path, kind, request)


def _open_points(app) -> set[str]:
    with app.app_context(), independent_session() as s:
        return {k for k, v in steps.conditions(s, app).items() if v}


@BOTH
def test_a_restored_service_is_closed_until_every_condition_holds(site):
    with site.app.app_context():
        one, uid = _person(site.app, "deletes.after@example.test")
        number = _one_of_each(one, uid)["/api/v1/health/goals"]
        two, uid2 = _person(site.app, "changes.password@example.test")
    bundle = backup.create_backup(site.url, str(site.files), str(site.tmp / "b"))
    assert one.delete(f"/api/v1/health/goals/{number}").status_code == 200
    assert two.post("/api/v1/me/consents/health_tracking/withdraw", {}).status_code == 200
    with site.app.app_context():
        assert maintenance.run()["failed"] == []                    # writes until when the list is complete
    app, out = site.restore(bundle)
    assert out["status"] == "ok" and out["locked"]

    api = Api(app)
    ready = api.get("/api/ready")
    assert ready.status_code == 503 and ready.get_json()["checks"]["recovery"]["code"] == recovery.CODE
    for method, path in (("GET", "/api/v1/auth/me"), ("POST", "/api/v1/auth/login"), ("GET", "/api/v1/me/profile"),
                         ("GET", "/api/v1/health/goals"), ("GET", "/api/symptoms"), ("POST", "/api/v1/auth/register")):
        r = getattr(api, method.lower())(path, *([{"email": "a@example.test"}] if method == "POST" else []))
        body = r.get_json()
        assert r.status_code == 503 and body["code"] == recovery.CODE, (path, r.status_code, body)
        assert "112" in body["error"] and "14416" in body["error"]
    # help in an emergency works all the time
    r = api.client.post("/api/chat", json={"message": "I have crushing chest pain and cannot breathe"})
    assert r.status_code == 200 and r.get_json()["response"]["type"] == "emergency"
    assert api.client.post("/api/chat", json={"message": "hello"}).status_code == 503
    assert api.client.get("/api/health").status_code == 200

    assert _open_points(app) == {"deletions", "consents", "staff", "sessions", "release"}
    with app.app_context():
        with pytest.raises(steps.RecoveryError, match="stays closed"):
            steps.open_again("Synthetic Operator")
        counts = steps.reconcile()
        assert counts["items_deleted_again_after_restore"] == 1 and counts["consents_withdrawn_again_after_restore"] == 1
    assert _open_points(app) == {"deletions", "staff", "release"}   # what only a person can judge
    with app.app_context():
        with independent_session() as s:
            assert s.scalar(select(AuthSession.id).where(AuthSession.revoked_at.is_(None))) is None
            shown = steps.lists(s, steps._current(s))
        with pytest.raises(steps.RecoveryError, match="does not belong"):
            steps.confirm("staff", "Synthetic Reviewer", "0" * 12)
        for item in ("deletions", "staff", "release"):
            steps.confirm(item, "Synthetic  Reviewer", steps._code(shown[item]))
        with pytest.raises(steps.RecoveryError, match="somebody else"):
            steps.open_again("synthetic reviewer")
        steps.open_again("Synthetic Operator")
        with independent_session() as s:
            assert recovery.open_lock(s) is None and suspension.suspended(s, {})
            assert access.capability_problem(s, app.extensions["preventvital"].cfg, access.LABS) == "service_suspended"
    assert api.get("/api/ready").status_code == 200
    assert api.get("/api/v1/auth/me").get_json()["user"] is None     # signed out, not refused
    assert api.login("deletes.after@example.test").status_code == 200
    assert api.get("/api/v1/health/goals").get_json()["goals"] == []


@BOTH
@pytest.mark.parametrize("which", ["none", "older", "shortened"])
def test_without_a_complete_list_of_deletions_nothing_opens(site, which, monkeypatch):
    key = Fernet.generate_key()
    monkeypatch.setenv("PREVENTVITAL_LEDGER_KEY", key.decode())
    with site.app.app_context():
        one, uid = _person(site.app, "ledger@example.test")
        numbers = [_one_of_each(one, uid)["/api/v1/health/goals"] for _ in range(2)]
        assert one.delete(f"/api/v1/health/goals/{numbers[0]}").status_code == 200
        maintenance.run()
    bundle = backup.create_backup(site.url, str(site.files), str(site.tmp / "b"))
    assert one.delete(f"/api/v1/health/goals/{numbers[1]}").status_code == 200
    file, given = site.files / ledger.LEDGER_NAME, None
    if which == "older":
        old = {"complete_until": (utcnow() - timedelta(days=1)).isoformat(), "ledger": file.read_text().split(), "seals": []}
        given = site.tmp / "old.pvledger"
        given.write_bytes(ledger_copy.MAGIC + Fernet(key).encrypt(json.dumps(old).encode()))
    elif which == "shortened":
        file.write_text("".join(file.read_text().splitlines(True)[1:]))
        given = file
    app, _ = site.restore(bundle, str(given) if given else None)
    why = {"none": "no list of deletions was given", "older": "older than the backup", "shortened": "lines are missing"}[which]
    with app.app_context():
        for _ in range(2):                                          # the second time must not find a list made by the first
            steps.reconcile()
            with independent_session() as s:
                missing = steps.conditions(s, app)["deletions"]
            assert any(why in m for m in missing), missing
        with pytest.raises(steps.RecoveryError, match="stays closed"):
            steps.open_again("Synthetic Operator")
        if which == "none":                                         # the encrypted copy from the other place repairs it
            copy = ledger_copy.copy_ledger(site.files, site.tmp / "elsewhere")
            assert b"goal" not in copy.read_bytes() and copy.stat().st_mode & 0o777 == 0o600
            assert steps.reconcile(ledger_copy.read_ledger(copy))["items_deleted_again_after_restore"] == 1
    if which == "none":
        finish(app)


@BOTH
def test_old_passwords_apps_and_roles_do_not_come_back(site):
    with site.app.app_context():
        one, uid = _person(site.app, "new.password@example.test")
        chief, other = Api(site.app), Api(site.app)
        make_admin(site.app, "chief@example.test")
        chief.login("chief@example.test")
        gone = other.register("former.staff@example.test")
        assert chief.put(f"/api/v1/admin/users/{gone['id']}/roles/clinician").status_code == 200
        kept = other.register("still.staff@example.test")
        assert chief.put(f"/api/v1/admin/users/{kept['id']}/roles/clinician").status_code == 200
        with independent_session() as s:                            # they did all this some time ago
            for table, column in (("users", "password_changed_at"), ("user_roles", "granted_at"),
                                  ("staff_second_factors", "confirmed_at")):
                s.execute(text(f"UPDATE {table} SET {column} = :t WHERE {column} IS NOT NULL"),  # noqa: S608 - fixed names
                          {"t": utcnow() - timedelta(hours=1)})
    bundle = backup.create_backup(site.url, str(site.files), str(site.tmp / "b"))
    with site.app.app_context():
        assert one.post("/api/v1/auth/password/change", {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
                        ).status_code == 200
        assert chief.delete(f"/api/v1/admin/users/{gone['id']}/roles/clinician").status_code == 200
        with transaction():
            second_factor.remove(chief_id(site.app))
        maintenance.run()
    app, _ = site.restore(bundle)
    counts = finish(app)
    assert counts["old_sign_in_data_removed_after_restore"] == 3
    with app.app_context(), independent_session() as s:
        assert s.get(User, uid).password_hash is None
        assert s.get(User, gone["id"]).role_names == {"patient"} and "clinician" in s.get(User, kept["id"]).role_names
        assert s.get(StaffSecondFactor, chief_id(app)).confirmed_at is None
    assert Api(app).login_password_only("new.password@example.test").status_code == 401


@BOTH
def test_a_wrong_staff_right_can_be_taken_away_while_nobody_can_sign_in(site):
    with site.app.app_context():
        make_admin(site.app, "chief@example.test")
        chief, other = Api(site.app), Api(site.app)
        chief.login("chief@example.test")
        left = other.register("left.after.the.backup@example.test")
        assert chief.put(f"/api/v1/admin/users/{left['id']}/roles/clinician").status_code == 200
    app, _ = site.restore(backup.create_backup(site.url, str(site.files), str(site.tmp / "b")), given=None)
    run = app.test_cli_runner().invoke
    with app.app_context(), independent_session() as s:
        code = steps._code(steps.staff_list(s))
        steps.confirm("staff", "Synthetic Reviewer", code)
    assert "staff" not in _open_points(app)
    r = run(args=["preventvital", "recovery", "remove-staff", "Left.After.the.Backup@example.test", "--by", "Synthetic Reviewer"])
    assert r.exit_code == 0 and "removed: 1" in r.output
    assert "staff" in _open_points(app)                              # the list changed: somebody has to look again
    assert run(args=["preventvital", "recovery", "remove-staff", "left.after.the.backup@example.test", "--by", "Synthetic Reviewer"]).exit_code == 1
    with app.app_context(), independent_session() as s:
        assert s.get(User, left["id"]).role_names == {"patient"}
        assert [x["account"] for x in steps.staff_list(s)] == ["chief@example.test"]


def chief_id(app):
    with app.app_context(), independent_session() as s:
        return s.scalar(select(User.id).where(User.email == "chief@example.test"))


def test_a_new_password_is_not_taken_away_by_the_hourly_maintenance(app, api):  # noqa: F811
    api.register("keeps@example.test")
    assert api.post("/api/v1/auth/password/change", {"current_password": PASSWORD, "new_password": NEW_PASSWORD}).status_code == 200
    with app.app_context():
        for _ in range(2):
            out = maintenance.run()
            assert out["failed"] == [] and out["counts"]["old_sign_in_data_removed_after_restore"] == 0
    assert Api(app).login("keeps@example.test", NEW_PASSWORD).status_code == 200


@BOTH
def test_a_restore_that_stopped_half_way_can_never_be_opened(site, monkeypatch):
    with site.app.app_context():
        _person(site.app, "half@example.test")
        maintenance.run()
    bundle = backup.create_backup(site.url, str(site.files), str(site.tmp / "b"))
    monkeypatch.setattr(backup, "validate_restore", lambda *a: (_ for _ in ()).throw(RuntimeError("power cut")))
    url, files = site.target(), site.tmp / "half"
    with pytest.raises(RuntimeError, match="power cut"):
        backup.restore_backup(str(bundle), url, str(files), erasure_ledger=str(site.files / ledger.LEDGER_NAME))
    app = site.make_app(DATABASE_URL=url, LAB_STORAGE_DIR=str(files))
    assert Api(app).get("/api/ready").status_code == 503
    with pytest.raises(steps.RecoveryError, match="did not end"):
        finish(app)


@needs_pg
def test_on_postgresql_the_lock_is_there_before_the_data(pg_db, make_app, tmp_path, backup_key, monkeypatch):  # noqa: F811
    source = pg_db()
    migrate.upgrade(source)
    bundle, target = backup.create_backup(source, None, str(tmp_path / "b")), pg_db()
    real = backup._run_pg

    def stop(cmd, env, what):
        if what == "pg_restore":
            raise backup.BackupError("lost")
        real(cmd, env, what)
    monkeypatch.setattr(backup, "_run_pg", stop)
    with pytest.raises(backup.BackupError, match="lost"):
        backup.restore_backup(str(bundle), target, str(tmp_path / "f"))
    engine = create_engine(target)
    with engine.connect() as conn:
        assert conn.execute(select(RecoveryLock.details)).scalar_one()["restored"] is False
    engine.dispose()
    assert Api(make_app(DATABASE_URL=target)).get("/api/v1/auth/me").status_code == 503      # migrated by hand: still closed


def test_a_database_put_back_without_the_tool_is_recognised(make_app, tmp_path):  # noqa: F811
    """A copy of the disk or a snapshot of the host has no lock. The seals outside the database are newer."""
    safe = tmp_path / "safe"
    app = make_app(DATABASE_URL=f"sqlite:///{tmp_path / 'live.db'}", LAB_STORAGE_DIR=str(tmp_path / "f"), SAFEKEEPING_DIR=str(safe))
    with app.app_context():
        _person(app, "snapshot@example.test")
        for _ in range(2):
            with independent_session() as s:
                audit_seal.seal(s, settle=timedelta(seconds=-60))
            maintenance.run()
            if not (tmp_path / "old.db").exists():
                src, dst = sqlite3.connect(tmp_path / "live.db"), sqlite3.connect(tmp_path / "old.db")
                src.backup(dst)
                src.close()
                dst.close()
    old = make_app(DATABASE_URL=f"sqlite:///{tmp_path / 'old.db'}", LAB_STORAGE_DIR=str(tmp_path / "f"), SAFEKEEPING_DIR=str(safe))
    api = Api(old)
    assert api.get("/api/v1/auth/me").status_code == 503 and api.get("/api/ready").status_code == 503
    with old.app_context(), independent_session() as s:
        lock = recovery.open_lock(s)
        assert lock.source == "detected" and "database" in steps.lists(s, lock)
        assert "recovery_open" in {a["code"] for a in security_monitor.status(s, old.extensions["preventvital"])["alerts"]}
    finish(old)
    assert api.get("/api/v1/auth/me").status_code == 200
    assert len(list(safe.glob("audit-seals-before-recovery-*.jsonl"))) == 1        # kept as evidence
    with old.app_context():
        assert maintenance.run()["failed"] == []
        with independent_session() as s:
            assert audit_seal.compare_copies(s, old.extensions["preventvital"].cfg)["status"] == "ok"
            assert not recovery.detect(s, old.extensions["preventvital"].cfg)
    # the same database without its records outside is an ordinary one, and is not locked
    assert Api(app).get("/api/ready").status_code == 200


def test_the_state_of_the_lock_cannot_be_read(app, api):  # noqa: F811
    with app.app_context(), independent_session() as s:
        s.execute(text("ALTER TABLE recovery_locks RENAME TO gone"))
    r = api.get("/api/v1/auth/me")
    assert r.status_code == 503 and r.get_json()["code"] == recovery.CODE
    assert api.get("/api/ready").status_code == 503
    r = api.client.post("/api/chat", json={"message": "I have crushing chest pain and cannot breathe"})
    assert r.status_code == 200 and r.get_json()["response"]["type"] == "emergency"


def test_a_locked_database_cannot_go_back_to_a_program_without_the_lock(tmp_path):
    url = f"sqlite:///{tmp_path / 'x.db'}"
    migrate.upgrade(url)
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(RecoveryLock.__table__.insert().values(source="restore", opened_at=utcnow(), details={}))
    with pytest.raises(RuntimeError, match="locked"):
        migrate.downgrade(url, "0023")
    with engine.begin() as conn:
        conn.execute(delete(RecoveryLock))
    engine.dispose()
    migrate.downgrade(url, "0023")
    migrate.upgrade(url)


def test_the_commands(app, monkeypatch, tmp_path):  # noqa: F811
    run = app.test_cli_runner().invoke
    out = run(args=["preventvital", "recovery", "status"])
    assert out.exit_code == 0 and "not locked" in out.output
    with app.app_context():
        maintenance.run()
        with independent_session() as s:
            s.add(RecoveryLock(source="restore", details={"restored": True, "backup_created_at": "2026-01-01T00:00:00+00:00"}))
    out = run(args=["preventvital", "recovery", "open", "--by", "Synthetic Operator"])
    assert out.exit_code == 1 and "stays closed" in out.output
    out = run(args=["preventvital", "recovery", "reconcile"])
    assert out.exit_code == 0, out.output
    out = run(args=["preventvital", "recovery", "status"])
    assert out.exit_code == 1 and out.output.count("[OPEN]") == 3 and out.output.count("[ok]") == 4, out.output
    for item, code in re.findall(r"To look at: (\w+)   code: (\w+)", out.output):
        assert run(args=["preventvital", "recovery", "confirm", item, "--by", "Synthetic Reviewer", "--code", code]).exit_code == 0
    out = run(args=["preventvital", "recovery", "open", "--by", "Synthetic Operator"])
    assert out.exit_code == 0 and "still stopped" in out.output, out.output


def test_the_ledger_copy_on_the_command_line(app, api, tmp_path, monkeypatch, capsys, backup_key):  # noqa: F811
    api.register("copy@example.test")
    directory = app.extensions["preventvital"].cfg["LAB_STORAGE_DIR"]
    monkeypatch.setenv("PREVENTVITAL_LAB_STORAGE_DIR", directory)
    monkeypatch.setenv("PREVENTVITAL_LEDGER_KEY", backup_key)
    assert backup.main(["ledger-copy", "--out", str(tmp_path / "o")]) == 1 and "must differ" in capsys.readouterr().out
    monkeypatch.setenv("PREVENTVITAL_LEDGER_KEY", Fernet.generate_key().decode())
    with app.app_context():
        maintenance.run()
    assert backup.main(["ledger-copy", "--out", str(tmp_path / "o")]) == 0
    copy = json.loads(capsys.readouterr().out)["copy"]
    assert backup.main(["ledger-verify", copy]) == 0
    raw = bytearray(Path(copy).read_bytes())
    raw[-5] ^= 1
    Path(copy).write_bytes(raw)
    assert backup.main(["ledger-verify", copy]) == 1
    cfg = dict(app.extensions["preventvital"].cfg)
    assert set(security_monitor.backup_state(cfg)) == {"ledger_copy"}


def test_alerts_for_backups_and_a_lost_list(app, api):  # noqa: F811
    ext = app.extensions["preventvital"]
    with app.app_context():
        _person_and_withdrawal(app)
        (Path(ext.cfg["LAB_STORAGE_DIR"]) / ledger.LEDGER_NAME).unlink()
        maintenance.run()
        assert not ledger.path().exists()                           # not replaced by an empty one
        with independent_session() as s:
            codes = {a["code"] for a in security_monitor.status(s, ext)["alerts"]}
        assert "ledger_missing" in codes and "backup_overdue" not in codes
        ext.cfg["ENV_NAME"] = "production"
        try:
            with independent_session() as s:
                codes = {a["code"] for a in security_monitor.status(s, ext)["alerts"]}
        finally:
            ext.cfg["ENV_NAME"] = "testing"
        assert {"backup_overdue", "backup_not_verified", "ledger_copy_overdue", "restore_not_rehearsed"} <= codes


def _person_and_withdrawal(app):
    one, _ = _person(app, "lost.ledger@example.test")
    assert one.post("/api/v1/me/consents/health_tracking/withdraw", {}).status_code == 200


def test_the_backup_keys_may_come_from_files_and_must_differ(tmp_path, monkeypatch):
    from preventvital.config import ProductionConfig, _account_security_problems
    from preventvital.core.keystore import secret
    key, where = Fernet.generate_key().decode(), tmp_path / "ledger.key"
    where.write_text(key)
    where.chmod(0o600)
    monkeypatch.setenv("PREVENTVITAL_LEDGER_KEY_FILE", str(where))
    assert secret("PREVENTVITAL_LEDGER_KEY") == key
    monkeypatch.setenv("PREVENTVITAL_BACKUP_KEY", key)
    problems = _account_security_problems({**{k: getattr(ProductionConfig, k) for k in dir(ProductionConfig) if k.isupper()},
                                            "DATA_KEYS": [Fernet.generate_key().decode()], "MAIL_TRANSPORT": "log", "PUBLIC_BASE_URL": ""})
    assert any("LEDGER_KEY" in p and "BACKUP_KEY" in p and "different" in p for p in problems) and key not in " ".join(problems)
