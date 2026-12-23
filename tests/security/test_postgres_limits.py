"""Phase 24 (SEC-12, SEC-13) on PostgreSQL (opt-in: PREVENTVITAL_TEST_POSTGRES_URL): waits are bounded and seals verify."""
from __future__ import annotations

import os
import threading
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from preventvital.core.db import Database

URL = os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL tests")


def _psycopg(url):
    return url.replace("postgresql://", "postgresql+psycopg://", 1)


def test_long_statements_and_lock_waits_end():
    db = Database(_psycopg(URL), statement_timeout_ms=900)
    with db.engine.connect() as c, pytest.raises(DBAPIError, match="statement timeout"):
        c.execute(text("SELECT pg_sleep(5)"))
    key = uuid.uuid4().int % 2**31
    name = f"pv_lock_{key}"
    with db.engine.begin() as c:
        c.execute(text(f"CREATE TABLE {name} (id int)"))
    try:
        with db.engine.connect() as a, db.engine.connect() as b:
            a.execute(text(f"LOCK TABLE {name} IN ACCESS EXCLUSIVE MODE"))
            with pytest.raises(DBAPIError, match="lock timeout"):
                b.execute(text(f"SELECT * FROM {name}"))   # nosec B608
    finally:
        with db.engine.begin() as c:
            c.execute(text(f"DROP TABLE {name}"))
        db.engine.dispose()


def test_audit_seals_on_postgres_with_simultaneous_writers(tmp_path):
    from datetime import timedelta

    from app import create_app
    from preventvital import migrate
    from preventvital.core import audit, audit_seal
    from preventvital.core.db import independent_session
    name = f"pvseal_{uuid.uuid4().hex[:10]}"
    admin = create_engine(_psycopg(URL), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"CREATE DATABASE {name}"))
    url = URL.rsplit("/", 1)[0] + "/" + name
    app = None
    try:
        migrate.upgrade(_psycopg(url))
        app = create_app(db_path=str(tmp_path / "x.db"), env="testing", overrides={"DATABASE_URL": _psycopg(url)})

        def write():
            with app.app_context():
                for i in range(20):
                    audit.record("test.event", details={"count": i})
        threads = [threading.Thread(target=write) for _ in range(4)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        with app.app_context():
            with independent_session() as s:
                assert audit_seal.seal(s, settle=timedelta(0)).event_count == 80
            with independent_session() as s:
                assert audit_seal.verify(s)["status"] == "ok"
    finally:
        if app:
            app.extensions["preventvital"].db.engine.dispose()
        with admin.connect() as c:
            c.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
        admin.dispose()
