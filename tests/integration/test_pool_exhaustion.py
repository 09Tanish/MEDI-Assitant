"""Every database connection of a process in use (OPT-01): "try again" with a waiting time, never a broken page, and the
emergency answers go on."""
from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine

from preventvital.core import admission
from preventvital.core.db import CONNECT_TIMEOUT, POOL_RECYCLE, Database
from tests.foundation.conftest import Api, app, make_app  # noqa: F401


@pytest.fixture()
def exhausted(app):  # noqa: F811
    api = Api(app)
    api.register("pool@example.test")
    pool = app.extensions["preventvital"].db.engine.pool
    before, pool._timeout = pool._timeout, 0.05
    held = [app.extensions["preventvital"].db.engine.connect() for _ in range(admission.CONNECTIONS)]
    try:
        yield app, api
    finally:
        for c in held:
            c.close()
        pool._timeout = before


def test_exhaustion_gives_503_with_a_waiting_time_and_emergencies_are_answered(exhausted):
    app, api = exhausted  # noqa: F811
    for path in ("/api/v1/auth/me", "/api/v1/me/home", "/api/v1/me/trends"):
        r = api.get(path)
        assert r.status_code == 503 and r.headers["Retry-After"] == "30", path
        assert r.get_json()["code"] == "service_unavailable" and "112" in r.get_json()["error"]
    r = api.client.post("/api/chat", json={"message": "I have crushing chest pain and cannot breathe"})
    assert r.status_code == 200 and r.get_json()["response"]["type"] == "emergency" and "112" in r.get_data(as_text=True)
    assert api.client.get("/api/health").status_code == 200
    assert "112" in api.client.get("/overview").get_data(as_text=True)          # the page itself needs no connection


def test_the_pool_of_a_server_database_checks_and_renews_its_connections():
    db = Database("postgresql+psycopg://nobody@127.0.0.1:1/none", 30000)
    try:
        pool = db.engine.pool
        assert pool.size() + pool._max_overflow == admission.CONNECTIONS
        assert pool._pre_ping and pool._recycle == POOL_RECYCLE and pool._timeout == 10 and CONNECT_TIMEOUT == 5
    finally:
        db.dispose()


@pytest.mark.skipif(not os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL"), reason="set PREVENTVITAL_TEST_POSTGRES_URL")
def test_a_server_that_takes_no_more_connections_gives_the_same_503(app):  # noqa: F811
    """PostgreSQL itself refuses (too many connections, as with several instances): the same answer."""
    from sqlalchemy.orm import sessionmaker

    api = Api(app)
    url = os.environ["PREVENTVITAL_TEST_POSTGRES_URL"]
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.exec_driver_sql("DROP ROLE IF EXISTS pv_no_room")
        c.exec_driver_sql("CREATE ROLE pv_no_room LOGIN CONNECTION LIMIT 0")
    full = create_engine(admin.url.set(username="pv_no_room"), connect_args={"connect_timeout": 2})
    ext = app.extensions["preventvital"]
    good = ext.db.engine, ext.db.session_factory
    ext.db.engine, ext.db.session_factory = full, sessionmaker(bind=full, expire_on_commit=False)
    try:
        api.client.get("/api/v1/auth/csrf")
        r = api.client.post("/api/v1/auth/login", json={"email": "x@example.test", "password": "x" * 20},
                            headers={"X-CSRF-Token": api.client.get("/api/v1/auth/csrf").get_json()["csrf_token"]})
        assert r.status_code == 503 and r.headers["Retry-After"] == "30" and "psycopg" not in r.get_data(as_text=True)
    finally:
        ext.db.engine, ext.db.session_factory = good
        full.dispose()
        with admin.connect() as c:
            c.exec_driver_sql("DROP ROLE pv_no_room")
        admin.dispose()
