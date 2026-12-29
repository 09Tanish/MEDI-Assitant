"""No entry of the list of deletions is lost by a full disk, a stop at the wrong moment or a lost file (E06, HAZ-079). SYNTHETIC."""
from __future__ import annotations

import os

import pytest
from sqlalchemy import select

from preventvital.core.db import independent_session, utcnow
from preventvital.core.models import DataDeletionRequest, DeletionEntry, RecoveryLock
from preventvital.operations import maintenance, security_monitor
from preventvital.privacy import ledger
from tests.foundation.conftest import make_app  # noqa: F401

A, B, C = "a" * 32, "b" * 32, "c" * 32


@pytest.fixture()
def app(make_app, tmp_path):  # noqa: F811
    app = make_app(SAFEKEEPING_DIR=str(tmp_path / "safe"))
    with app.app_context():
        maintenance.run()               # makes the empty list
        yield app


def _delete(kind="report", number=A):
    with independent_session() as s:
        ledger.record_after_commit(s, kind, [number])


def _known():
    with independent_session() as s:
        return sorted(s.scalars(select(DeletionEntry.line)))


def _file():
    return sorted(ledger.path().read_text().split())


def test_an_entry_that_could_not_be_written_is_written_by_the_next_maintenance(app, monkeypatch, caplog):
    def full(*_a, **_k):
        raise OSError("no space left")
    with monkeypatch.context() as m:
        m.setattr(ledger, "_append", full)
        _delete()
    assert _file() == [] and _known() == [f"report:{A}"] and A not in caplog.text
    out = maintenance.run()
    assert out["counts"]["ledger_seen"] == 1 and out["failed"] == [] and _file() == [f"report:{A}"]
    assert maintenance.run()["counts"]["ledger_seen"] == 0 and _file() == _known()
    assert ledger.complete_until(ledger.path()) is not None


def test_a_disk_that_stays_full_is_reported(app, monkeypatch):
    def full(*_a, **_k):
        raise OSError("no space left")
    monkeypatch.setattr(ledger, "_append", full)
    _delete()
    out = maintenance.run()
    assert out["failed"] == ["ledger_seen"] and "maintenance_failed" in {a["code"] for a in out["alerts"]}


def test_a_deletion_that_was_undone_leaves_no_entry(app):
    with pytest.raises(RuntimeError), independent_session() as s:
        ledger.record_after_commit(s, "report", [A])
        raise RuntimeError
    assert _known() == [] == _file()


def test_a_list_from_before_this_change_is_taken_over(app):
    ledger.merge([B, f"chat:{C}", "not a line"])
    maintenance.run()
    assert _known() == [B, f"chat:{C}"]


def test_a_restored_database_adds_nothing_to_the_list(app):
    with independent_session() as s:
        s.add(DeletionEntry(line=f"report:{A}"))
        s.add(RecoveryLock(source="detected", details={}))
    maintenance.run()
    assert _file() == []


def _rebuild(app):
    return app.test_cli_runner().invoke(args=["preventvital", "recovery", "rebuild-list", "--database-was-not-restored"])


def test_a_lost_file_is_never_made_again_without_a_person(app):
    with independent_session() as s:
        s.add(DataDeletionRequest(user_id=B, status="completed", scheduled_for=utcnow()))
        ledger.record_after_commit(s, "account", [B])
    _delete()
    assert _rebuild(app).exit_code == 1, "the list is there"
    os.remove(ledger.path())
    maintenance.run()
    assert not ledger.path().exists()
    assert "ledger_missing" in {a["code"] for a in maintenance.run()["alerts"]}
    refused = app.test_cli_runner().invoke(args=["preventvital", "recovery", "rebuild-list"])
    assert refused.exit_code != 0 and not ledger.path().exists()
    out = _rebuild(app)
    assert out.exit_code == 0 and "2 entries" in out.output
    assert _file() == sorted([B, f"report:{A}"])
    assert "ledger_missing" not in {a["code"] for a in maintenance.run()["alerts"]}


def test_a_list_that_the_database_does_not_know_completely_is_not_made_again(app):
    with independent_session() as s:            # deleted before this change, never taken over
        s.add(DataDeletionRequest(user_id=B, status="completed", scheduled_for=utcnow()))
    os.remove(ledger.path())
    out = _rebuild(app)
    assert out.exit_code == 1 and "1 entries are missing" in out.output and not ledger.path().exists()


def test_a_restored_database_cannot_make_the_list(app):
    os.remove(ledger.path())
    with independent_session() as s:
        s.add(RecoveryLock(source="detected", details={}))
    out = _rebuild(app)
    assert out.exit_code == 1 and "was restored" in out.output and not ledger.path().exists()


@pytest.mark.parametrize("row, address, alarm", [
    (("10.0.0.5", "10.0.0.9", False), "10.0.0.9", True), (("10.0.0.5", "10.0.0.9", True), "10.0.0.9", False),
    (("10.0.0.5", "10.0.0.9", False), "", True),                    # address not known: reported
    (("172.17.0.1", "172.17.0.2", False), "127.0.0.1", False),      # container on this computer with a published port
    (("172.17.0.1", "172.17.0.2", False), "::1", False), (("172.17.0.3", "172.17.0.2", False), "172.17.0.2", True),
    (("127.0.0.1", "127.0.0.1", False), "127.0.0.1", False), ((None, None, False), "", False)])
def test_an_unencrypted_connection_to_a_database_elsewhere_is_noticed(row, address, alarm, monkeypatch):
    monkeypatch.setattr(security_monitor, "_database_address", lambda s: address)

    class Session:
        def get_bind(self):
            return type("B", (), {"dialect": type("D", (), {"name": "postgresql"})})

        def execute(self, _q):
            return type("R", (), {"one": lambda self: row})()
    assert security_monitor._plain_database_connection(Session()) is alarm


def test_the_question_about_encryption_works_on_a_real_postgresql():
    url = os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("no PostgreSQL")
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://"))
    with Session(engine) as s:
        assert security_monitor._plain_database_connection(s) is False
        assert security_monitor._database_address(s) in ("127.0.0.1", "::1", "")
    engine.dispose()
