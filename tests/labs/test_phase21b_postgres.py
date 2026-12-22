"""Phase 21B asynchronous extraction on PostgreSQL (opt-in: PREVENTVITAL_TEST_POSTGRES_URL; synthetic data only).

SQLite serialises writers, so only PostgreSQL shows that concurrent workers claim distinct jobs (FOR UPDATE SKIP
LOCKED) and that a cancellation racing the result write is never lost."""
from __future__ import annotations

import io
import threading

import pytest
from sqlalchemy import select

from preventvital.core.db import independent_session
from preventvital.labs import jobs
from preventvital.labs.models import LabExtractionJob, LabObservation, LabReport
from tests.dataquality.test_postgres import POSTGRES_URL, pg_app  # noqa: F401 - pytest fixture
from tests.foundation.conftest import Api

from .conftest import cfg, consented, sample

pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL tests")
BASE = "/api/v1/labs/reports"


def _queue(app, n):
    app.extensions["preventvital"].cfg.update(LAB_PROCESS_INLINE=False, LAB_QUEUE_MAX_PER_USER=50)
    ids = []
    for i in range(n):
        api = Api(app)
        consented(api, f"pg.worker.{i}@example.test")
        api.refresh_csrf()
        data, ext = sample("report_text_basic")
        resp = api.client.post(BASE, data={"file": (io.BytesIO(data), "synthetic" + ext)},
                               headers={"X-CSRF-Token": api.csrf}, content_type="multipart/form-data")
        assert resp.status_code == 202, resp.get_json()
        ids.append((api, resp.get_json()["report"]["id"]))
    return ids


def test_concurrent_workers_claim_distinct_jobs_on_postgres(pg_app):  # noqa: F811
    assert pg_app.extensions["preventvital"].db.engine.dialect.name == "postgresql"
    _queue(pg_app, 6)
    db, claimed, barrier = pg_app.extensions["preventvital"].db, [], threading.Barrier(6)

    def worker(i):
        with pg_app.app_context():
            barrier.wait()
            with independent_session(db) as s:
                claimed.append(jobs.claim(s, f"w{i}", cfg(pg_app)))
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    got = [c for c in claimed if c]
    assert len(got) == len(set(got)) == 6                   # every job claimed once, none twice
    with db.session_factory() as s:
        assert {j.worker_id for j in s.scalars(select(LabExtractionJob))} == {f"w{i}" for i in range(6)}


def test_parallel_workers_drain_the_queue_once_each_on_postgres(pg_app):  # noqa: F811
    queued = _queue(pg_app, 4)
    db = pg_app.extensions["preventvital"].db
    results = []

    def worker(i):
        with pg_app.app_context():
            while (st := jobs.run_one(lambda: independent_session(db), f"w{i}", cfg(pg_app))) is not None:
                results.append(st)
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["succeeded"] * 4
    with db.session_factory() as s:
        for _, rid in queued:
            obs = s.scalars(select(LabObservation).where(LabObservation.report_id == rid)).all()
            assert obs and len({o.position for o in obs}) == len(obs)
            assert s.get(LabReport, rid).status == "review_required"


def test_cancel_racing_the_result_write_is_never_lost_on_postgres(pg_app, monkeypatch):  # noqa: F811
    (api, rid), = _queue(pg_app, 1)
    db = pg_app.extensions["preventvital"].db
    from preventvital.labs import pipeline
    real = pipeline.run_extraction

    def run_then_cancel(data, kind, c):
        out = real(data, kind, c)
        assert api.post(f"{BASE}/{rid}/cancel", {}).get_json()["state"] == "cancelling"
        return out
    monkeypatch.setattr(pipeline, "run_extraction", run_then_cancel)
    with pg_app.app_context():
        assert jobs.run_one(lambda: independent_session(db), "w1", cfg(pg_app)) == "cancelled"
    with db.session_factory() as s:
        assert s.scalars(select(LabObservation).where(LabObservation.report_id == rid)).all() == []
        assert s.get(LabReport, rid).error_code == "cancelled"
