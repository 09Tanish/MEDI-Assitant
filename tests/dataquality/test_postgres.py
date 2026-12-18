"""Phase 20 on PostgreSQL (opt-in: PREVENTVITAL_TEST_POSTGRES_URL, disposable schema, synthetic data only).

Covers what SQLite cannot show: two transactions that BOTH read version 0 and BOTH try to write version 1 of the
same observation. The unique (observation_id, sequence) constraint makes the second writer wait for the first and
then fail; the service turns that into a 409 and the first correction is the only one recorded."""
from __future__ import annotations

import os
import threading
import time
import uuid

import pytest
from sqlalchemy import create_engine, func, select, text

from tests.foundation.conftest import Api
from tests.interpretation.conftest import confirm_report
from tests.labs.conftest import consented

POSTGRES_URL = os.environ.get("PREVENTVITAL_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL tests")
DQ = "/api/v1/data-quality"


@pytest.fixture()
def pg_app(tmp_path, monkeypatch):
    from app import create_app
    from preventvital.config import normalize_database_url

    base = normalize_database_url(POSTGRES_URL)
    schema = "pv_dqtest_" + uuid.uuid4().hex[:8]
    admin = create_engine(base)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    sep = "&" if "?" in base else "?"
    monkeypatch.setenv("PREVENTVITAL_DATABASE_URL", f"{base}{sep}options=-csearch_path%3D{schema}")
    app = create_app(db_path=str(tmp_path / "medibot.db"), env="testing")
    yield app
    app.extensions["preventvital"].db.dispose()
    with admin.begin() as conn:
        conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    admin.dispose()


def test_concurrent_corrections_on_postgres_exactly_one_wins(pg_app):
    from preventvital.core.errors import ApiError
    from preventvital.dataquality import service
    from preventvital.dataquality.models import LabAmendment

    assert pg_app.extensions["preventvital"].db.engine.dialect.name == "postgresql"
    api = Api(pg_app)
    consented(api)
    _rid, ids = confirm_report(api)
    oid = ids["glucose_fasting"]
    uid = api.get("/api/v1/auth/me").get_json()["user"]["id"]
    factory = pg_app.extensions["preventvital"].db.session_factory
    outcome: dict = {}

    def second_writer():
        with pg_app.test_request_context():
            s2 = factory()
            try:
                service.amend(s2, uid, oid, {"value": "107", "reason": "second", "expected_version": 0})
                s2.commit()
                outcome["result"] = "committed"
            except ApiError as exc:
                s2.rollback()
                outcome["result"] = exc.status
            finally:
                s2.close()

    with pg_app.test_request_context():
        s1 = factory()
        try:
            service.amend(s1, uid, oid, {"value": "105", "reason": "first", "expected_version": 0})  # flushed, open
            t = threading.Thread(target=second_writer)
            t.start()
            time.sleep(0.5)            # the second writer has read version 0 and now waits on the unique index
            assert t.is_alive()
            s1.commit()
            t.join(10)
        finally:
            s1.close()
    assert outcome["result"] == 409
    with pg_app.test_request_context():
        s = factory()
        try:
            assert s.scalar(select(func.count()).select_from(LabAmendment)
                            .where(LabAmendment.observation_id == oid)) == 1
        finally:
            s.close()
    hist = api.get(f"{DQ}/observations/{oid}/history").get_json()
    assert hist["current"]["value"] == "105" and hist["original"]["value"] == "104"
