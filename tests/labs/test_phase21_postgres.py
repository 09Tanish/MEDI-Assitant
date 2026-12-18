"""Phase 21 on PostgreSQL (opt-in: PREVENTVITAL_TEST_POSTGRES_URL, disposable schema, synthetic data only).

Covers provenance storage, interrupted extraction and concurrent edits of one report, which SQLite cannot show
because it serialises writers."""
from __future__ import annotations

import threading
import time

import pytest
from sqlalchemy import select, text

from preventvital.labs import service
from preventvital.labs.models import LabObservation, LabReport, LabRevision
from tests.dataquality.test_postgres import POSTGRES_URL, pg_app  # noqa: F401 - pytest fixture
from tests.foundation.conftest import Api

from .conftest import cfg, consented, sample, upload

pytestmark = pytest.mark.skipif(not POSTGRES_URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL tests")
BASE = "/api/v1/labs"


def _upload(app):
    api = Api(app)
    consented(api)
    data, ext = sample("report_text_basic")
    resp = upload(api, data, "synthetic" + ext)
    assert resp.status_code == 201, resp.get_json()
    return api, resp.get_json()["report"]["id"]


def test_provenance_is_stored_encrypted_on_postgres(pg_app):  # noqa: F811
    assert pg_app.extensions["preventvital"].db.engine.dialect.name == "postgresql"
    api, rid = _upload(pg_app)
    obs = api.get(f"{BASE}/reports/{rid}/observations").get_json()["observations"]
    assert obs and all(o["provenance"]["bbox"] for o in obs)
    with pg_app.extensions["preventvital"].db.engine.connect() as conn:
        stored = conn.execute(text("SELECT evidence FROM lab_observations WHERE report_id = :r"), {"r": rid}).all()
        analysis = conn.execute(text("SELECT analysis FROM lab_reports WHERE id = :r"), {"r": rid}).scalar_one()
    assert all(str(v).startswith("pv1:") for (v,) in stored) and str(analysis).startswith("pv1:")
    assert all("Cholesterol" not in str(v) for (v,) in stored)


def test_interrupted_extraction_leaves_nothing_half_written_on_postgres(pg_app, monkeypatch):  # noqa: F811
    def boom(*a, **k):
        raise RuntimeError("simulated worker crash")
    monkeypatch.setattr(service, "run_extraction", boom)
    api = Api(pg_app)
    consented(api)
    data, ext = sample("report_text_basic")
    report = upload(api, data, "synthetic" + ext).get_json()["report"]
    assert report["status"] == "failed"
    monkeypatch.undo()
    factory = pg_app.extensions["preventvital"].db.session_factory
    with factory() as s:
        r = s.get(LabReport, report["id"])
        assert not r.observations and r.analysis is None
        r.status, r.error_code = "uploaded", None
        with pg_app.test_request_context():
            service.process_report(s, r, cfg(pg_app))
        s.commit()
    assert len(api.get(f"{BASE}/reports/{report['id']}/observations").get_json()["observations"]) == 6


def test_concurrent_edits_of_one_observation_both_survive_on_postgres(pg_app):  # noqa: F811
    """Two requests verifying different fields of the same observation at the same moment: neither is lost and
    each revision gets its own sequence number (the report row lock serialises them)."""
    _api, rid = _upload(pg_app)
    factory = pg_app.extensions["preventvital"].db.session_factory
    with factory() as s:
        oid = s.scalars(select(LabObservation.id).where(LabObservation.report_id == rid)
                        .order_by(LabObservation.position)).first()
    errors: list = []

    def edit(payload, hold=0.0):
        with pg_app.test_request_context():
            s = factory()
            try:
                report, obs = s.get(LabReport, rid), s.get(LabObservation, oid)
                service.correct_observation(s, report, obs, payload)
                time.sleep(hold)          # keep the transaction (and its lock) open
                s.commit()
            except Exception as exc:      # noqa: BLE001 - reported to the main thread
                errors.append(exc)
                s.rollback()
            finally:
                s.close()

    first = threading.Thread(target=edit, args=({"verified_fields": ["value"]}, 0.8))
    first.start()
    time.sleep(0.3)                       # the first edit holds the lock; the second must wait, then re-read
    second = threading.Thread(target=edit, args=({"verified_fields": ["unit"]},))
    second.start()
    first.join(10)
    second.join(10)
    assert not errors, errors
    with factory() as s:
        o = s.get(LabObservation, oid)
        assert set(o.user_values["verified_fields"]) == {"value", "unit"}
        seqs = s.scalars(select(LabRevision.sequence).where(LabRevision.report_id == rid)).all()
    assert len(seqs) == 2 and len(set(seqs)) == 2
