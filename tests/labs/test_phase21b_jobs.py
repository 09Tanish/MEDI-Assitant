"""Phase 21B asynchronous extraction (preventvital/labs/jobs.py). Synthetic reports only (tools/lab_samples.py)."""
from __future__ import annotations

import tempfile
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from preventvital.core.db import independent_session, utcnow
from preventvital.labs import jobs
from preventvital.labs.models import LabExtractionJob, LabObservation, LabReport
from tests.labs.conftest import cfg, consented, sample, upload

BASE = "/api/v1/labs/reports"


@pytest.fixture()
def qapp(make_app):
    return make_app(LAB_PROCESS_INLINE=False)


@pytest.fixture()
def qapi(qapp):
    from tests.foundation.conftest import Api
    api = Api(qapp)
    consented(api)
    return api


def _session(app):
    def factory():
        return independent_session(app.extensions["preventvital"].db)
    return factory


def _upload(api, name="report_text_basic", headers=None):
    if api.csrf is None:
        api.refresh_csrf()
    import io
    data, ext = sample(name)
    return api.client.post(BASE, data={"file": (io.BytesIO(data), "synthetic" + ext)},
                           headers={"X-CSRF-Token": api.csrf, **(headers or {})}, content_type="multipart/form-data")


def _jobs(app, rid):
    with app.extensions["preventvital"].db.session_factory() as s:
        return [(j.status, j.attempt, j.error_code) for j in
                s.scalars(select(LabExtractionJob).where(LabExtractionJob.report_id == rid)
                          .order_by(LabExtractionJob.attempt, LabExtractionJob.created_at))]


def _intercept_first_read(monkeypatch, app, rid, action):
    """The worker's first file_store() call reads the original, then `action` runs (the user acts while the
    document is being read). Later calls (deletion, erasure) reach the real store."""
    real = jobs.service.file_store
    state = {"done": False}

    def patched(c=None):
        store = real(c) if c is not None else real()
        if state["done"]:
            return store
        state["done"] = True
        data = store.get(_storage_key(app, rid))
        action()
        return type("Mem", (), {"get": lambda self, k: data})()
    monkeypatch.setattr(jobs.service, "file_store", patched)


def _run(app, worker="w1"):
    with app.app_context():
        return jobs.run_one(_session(app), worker, cfg(app))


def test_upload_is_queued_and_the_worker_produces_the_same_review(qapp, qapi, app, api):
    resp = _upload(qapi)
    assert resp.status_code == 202
    rid = resp.get_json()["report"]["id"]
    st = qapi.get(f"{BASE}/{rid}/status").get_json()
    assert st["status"] == "uploaded" and st["processing"]["job_status"] == "queued"
    assert st["processing"]["can_cancel"] and not st["processing"]["can_retry"]
    assert _run(qapp) == "succeeded"
    assert _run(qapp) is None                                      # queue empty
    assert qapi.get(f"{BASE}/{rid}").get_json()["report"]["status"] == "review_required"
    # the same document processed inline gives the same observations and warnings (one result writer)
    consented(api)
    iid = upload(api, sample("report_text_basic")[0]).get_json()["report"]["id"]

    def strip(client, r):
        obs = client.get(f"{BASE}/{r}/observations").get_json()["observations"]
        return [{k: v for k, v in o.items() if k not in ("id", "report_id", "created_at", "updated_at")} for o in obs]
    assert strip(qapi, rid) == strip(api, iid) and strip(qapi, rid)


def test_two_workers_never_run_the_same_job(qapp, qapi):
    rid = _upload(qapi).get_json()["report"]["id"]
    with qapp.app_context():
        with independent_session(qapp.extensions["preventvital"].db) as s:
            first = jobs.claim(s, "w1", cfg(qapp))
        with independent_session(qapp.extensions["preventvital"].db) as s:
            second = jobs.claim(s, "w2", cfg(qapp))
    assert first is not None and second is None
    assert _jobs(qapp, rid) == [("running", 1, None)]


def test_cancel_while_queued_stores_nothing_and_allows_retry(qapp, qapi):
    rid = _upload(qapi).get_json()["report"]["id"]
    resp = qapi.post(f"{BASE}/{rid}/cancel", {})
    assert resp.status_code == 200 and resp.get_json()["state"] == "cancelled"
    assert _run(qapp) is None                                      # nothing left to claim
    st = qapi.get(f"{BASE}/{rid}/status").get_json()
    assert st["status"] == "failed" and st["error_code"] == "cancelled" and st["processing"]["can_retry"]
    assert qapi.post(f"{BASE}/{rid}/cancel", {}).status_code == 409
    assert qapi.post(f"{BASE}/{rid}/retry", {}).status_code == 202
    assert _run(qapp) == "succeeded"
    assert _jobs(qapp, rid) == [("cancelled", 1, "cancelled"), ("succeeded", 2, None)]


def test_cancel_during_extraction_discards_the_result(qapp, qapi, monkeypatch):
    rid = _upload(qapi).get_json()["report"]["id"]

    def cancel():   # the owner cancels after the worker has claimed the job and is reading the document
        assert qapi.post(f"{BASE}/{rid}/cancel", {}).get_json()["state"] == "cancelling"
    _intercept_first_read(monkeypatch, qapp, rid, cancel)
    assert _run(qapp) == "cancelled"
    with qapp.extensions["preventvital"].db.session_factory() as s:
        assert s.scalars(select(LabObservation).where(LabObservation.report_id == rid)).all() == []
        assert s.get(LabReport, rid).status == "failed"


def test_cancellation_stops_a_long_extraction_at_the_next_checkpoint():
    from preventvital.labs.docintel.pipeline import _Deadline
    from preventvital.labs.textract import ExtractionFailed
    flag = {"stop": False}
    d = _Deadline(60, stop=lambda: flag["stop"], interval=0)
    d.check()
    flag["stop"] = True
    with pytest.raises(ExtractionFailed) as exc:
        d.check()
    assert exc.value.code == "cancelled"


def test_deleting_a_report_during_extraction_discards_the_result(qapp, qapi, monkeypatch):
    rid = _upload(qapi).get_json()["report"]["id"]
    _intercept_first_read(monkeypatch, qapp, rid,
                          lambda: qapi.delete(f"{BASE}/{rid}").status_code == 200 or pytest.fail("delete"))
    assert _run(qapp) == "cancelled"
    with qapp.extensions["preventvital"].db.session_factory() as s:
        r = s.get(LabReport, rid)
        assert r.status == "deleted" and r.observations == [] and r.analysis is None


def _storage_key(app, rid):
    with app.extensions["preventvital"].db.session_factory() as s:
        return s.get(LabReport, rid).storage_key


def test_consent_withdrawal_during_extraction_discards_everything(qapp, qapi, monkeypatch):
    rid = _upload(qapi).get_json()["report"]["id"]

    def withdraw():
        assert qapi.post("/api/v1/me/consents/lab_report_processing/withdraw", {}).status_code == 200
    _intercept_first_read(monkeypatch, qapp, rid, withdraw)
    assert _run(qapp) == "discarded"
    with qapp.extensions["preventvital"].db.session_factory() as s:
        assert s.scalars(select(LabReport)).all() == []
        assert s.scalars(select(LabObservation)).all() == []
        assert s.scalars(select(LabExtractionJob)).all() == []


def test_account_erasure_during_extraction_discards_everything(qapp, qapi, monkeypatch):
    from preventvital.models import User
    from preventvital.privacy.erasure import erase_account
    rid = _upload(qapi).get_json()["report"]["id"]

    def erase():
        with qapp.app_context(), independent_session(qapp.extensions["preventvital"].db) as s:
            erase_account(s, s.get(User, s.get(LabReport, rid).user_id))
    _intercept_first_read(monkeypatch, qapp, rid, erase)
    assert _run(qapp) == "discarded"
    with qapp.extensions["preventvital"].db.session_factory() as s:
        assert s.scalars(select(LabReport)).all() == [] and s.scalars(select(LabObservation)).all() == []


def test_consent_missing_at_claim_extracts_nothing(qapp, qapi, monkeypatch):
    rid = _upload(qapi).get_json()["report"]["id"]
    monkeypatch.setattr(jobs.service, "missing_consents", lambda s, uid: ["lab_report_processing"])
    called = []
    monkeypatch.setattr("preventvital.labs.pipeline.run_extraction", lambda *a: called.append(1))
    assert _run(qapp) == "cancelled" and called == []
    assert _jobs(qapp, rid) == [("cancelled", 1, "consent_missing")]


def test_a_crashed_worker_is_recovered_and_retried_up_to_the_limit(qapp, qapi):
    rid = _upload(qapi).get_json()["report"]["id"]
    db = qapp.extensions["preventvital"].db
    with qapp.app_context():
        for attempt in range(1, 4):
            with independent_session(db) as s:
                assert jobs.claim(s, f"dead-{attempt}", cfg(qapp))
            with independent_session(db) as s:           # the worker dies: its lease expires
                for j in s.scalars(select(LabExtractionJob).where(LabExtractionJob.status == "running")):
                    j.lease_expires_at = utcnow() - timedelta(seconds=1)
            with independent_session(db) as s:
                assert jobs.recover_expired(s, cfg(qapp)) == 1
    assert _jobs(qapp, rid) == [("failed", 1, "worker_lost"), ("failed", 2, "worker_lost"),
                                ("failed", 3, "worker_lost")]
    st = qapi.get(f"{BASE}/{rid}/status").get_json()
    assert st["status"] == "failed" and st["error_code"] == "worker_lost" and not st["processing"]["can_retry"]
    assert qapi.post(f"{BASE}/{rid}/retry", {}).get_json()["code"] == "attempts_exhausted"


def test_a_late_result_from_a_worker_that_lost_its_lease_is_discarded(qapp, qapi, monkeypatch):
    rid = _upload(qapi).get_json()["report"]["id"]
    db = qapp.extensions["preventvital"].db
    from preventvital.labs import pipeline
    real_run = pipeline.run_extraction

    def slow(data, kind, c):
        out = real_run(data, kind, c)
        with qapp.app_context(), independent_session(db) as s:    # meanwhile the lease expired and was recovered
            j = s.scalar(select(LabExtractionJob).where(LabExtractionJob.status == "running"))
            j.lease_expires_at = utcnow() - timedelta(seconds=1)
        with qapp.app_context(), independent_session(db) as s:
            jobs.recover_expired(s, cfg(qapp))
        return out
    monkeypatch.setattr(pipeline, "run_extraction", slow)
    assert _run(qapp, "slow") == "discarded"
    monkeypatch.setattr(pipeline, "run_extraction", real_run)
    assert _run(qapp, "w2") == "succeeded"                        # the recovered attempt writes once
    with db.session_factory() as s:
        positions = [o.position for o in s.scalars(select(LabObservation).where(LabObservation.report_id == rid))]
    assert len(positions) == len(set(positions)) > 0


def test_deterministic_refusals_are_not_retried(qapp, qapi, monkeypatch):
    from preventvital.labs import pipeline
    from preventvital.labs.textract import ExtractionFailed
    rid = _upload(qapi).get_json()["report"]["id"]

    def refuse(*a):
        raise ExtractionFailed("not_a_lab_report")
    monkeypatch.setattr(pipeline, "run_extraction", refuse)
    assert _run(qapp) == "failed"
    st = qapi.get(f"{BASE}/{rid}/status").get_json()
    assert st["error_code"] == "not_a_lab_report" and not st["processing"]["can_retry"]
    assert qapi.post(f"{BASE}/{rid}/retry", {}).get_json()["code"] == "not_retryable"


def test_transient_failure_can_be_retried(qapp, qapi, monkeypatch):
    from preventvital.labs import pipeline
    from preventvital.labs.textract import ExtractionFailed
    rid = _upload(qapi).get_json()["report"]["id"]
    real_run = pipeline.run_extraction

    def timeout(*a):
        raise ExtractionFailed("processing_timeout")
    monkeypatch.setattr(pipeline, "run_extraction", timeout)
    assert _run(qapp) == "failed"
    assert qapi.get(f"{BASE}/{rid}/status").get_json()["processing"]["can_retry"]
    monkeypatch.setattr(pipeline, "run_extraction", real_run)
    assert qapi.post(f"{BASE}/{rid}/retry", {}).status_code == 202
    assert _run(qapp) == "succeeded"
    assert qapi.get(f"{BASE}/{rid}").get_json()["report"]["status"] == "review_required"


def test_idempotency_key_returns_the_same_report(qapp, qapi):
    key = {"Idempotency-Key": "synthetic-upload-0001-abcdef"}
    first = _upload(qapi, headers=key)
    again = _upload(qapi, headers=key)
    assert first.status_code == 202 and again.status_code == 200
    assert again.get_json()["report"]["id"] == first.get_json()["report"]["id"]
    assert "idempotent_replay" in again.get_json()["notices"]
    with qapp.extensions["preventvital"].db.session_factory() as s:
        assert len(s.scalars(select(LabReport)).all()) == 1 and len(s.scalars(select(LabExtractionJob)).all()) == 1
        stored = s.scalar(select(LabReport.upload_key_hmac))
    assert stored and "synthetic-upload" not in stored               # only a keyed hash is stored
    assert _upload(qapi, headers={"Idempotency-Key": "bad key!"}).status_code == 400


def test_idempotency_keys_are_scoped_to_the_user(qapp, qapi):
    from tests.foundation.conftest import Api
    other = Api(qapp)
    consented(other, "second.user@example.test")
    key = {"Idempotency-Key": "shared-client-key-000000001"}
    a = _upload(qapi, headers=key).get_json()["report"]["id"]
    b = _upload(other, headers=key).get_json()["report"]["id"]
    assert a != b
    assert other.get(f"{BASE}/{a}/status").status_code == 404     # ownership unchanged
    assert other.post(f"{BASE}/{a}/cancel", {}).status_code == 404


def test_queue_is_bounded_per_user_before_anything_is_stored(make_app):
    from tests.foundation.conftest import Api
    app = make_app(LAB_PROCESS_INLINE=False, LAB_QUEUE_MAX_PER_USER=2)
    api = Api(app)
    consented(api)
    assert _upload(api).status_code == 202 and _upload(api, "report_text_basic").status_code == 202
    resp = _upload(api)
    assert resp.status_code == 429 and resp.get_json()["code"] == "processing_queue_full"
    with app.extensions["preventvital"].db.session_factory() as s:
        assert len(s.scalars(select(LabReport)).all()) == 2


def test_queue_is_bounded_overall(make_app):
    from tests.foundation.conftest import Api
    app = make_app(LAB_PROCESS_INLINE=False, LAB_QUEUE_MAX_TOTAL=1)
    a, b = Api(app), Api(app)
    consented(a)
    consented(b, "another.user@example.test")
    assert _upload(a).status_code == 202
    assert _upload(b).status_code == 503


def test_worker_temp_files_are_private_and_removed(qapp, qapi, tmp_path, monkeypatch):
    work = tmp_path / "work"
    qapp.extensions["preventvital"].cfg["LAB_WORK_DIR"] = str(work)
    _upload(qapi)
    seen = {}
    from preventvital.labs import pipeline
    real_run = pipeline.run_extraction

    def spy(data, kind, c):
        seen["tempdir"] = tempfile.gettempdir()
        with tempfile.NamedTemporaryFile(delete=False) as fh:      # e.g. what pytesseract writes
            fh.write(b"synthetic")
        seen["mode"] = Path(seen["tempdir"]).stat().st_mode & 0o777
        return real_run(data, kind, c)
    monkeypatch.setattr(pipeline, "run_extraction", spy)
    assert _run(qapp) == "succeeded"
    assert Path(seen["tempdir"]).parent == work and seen["mode"] == 0o700
    assert list(work.iterdir()) == [] and tempfile.gettempdir() != seen["tempdir"]
    (work / "job-left-by-a-killed-worker").mkdir()
    assert jobs.clean_work_dir(work) == 1 and list(work.iterdir()) == []


def test_worker_loop_and_cli(qapp, qapi):
    rid = _upload(qapi).get_json()["report"]["id"]
    out = qapp.test_cli_runner().invoke(args=["preventvital", "lab-worker", "--idle-exit"]).output
    assert "finished 1 job" in out
    assert qapi.get(f"{BASE}/{rid}/status").get_json()["status"] == "review_required"


def test_job_rows_and_audit_carry_no_report_content(qapp, qapi):
    _upload(qapi)
    assert _run(qapp) == "succeeded"
    from preventvital.models import AuditEvent
    with qapp.extensions["preventvital"].db.session_factory() as s:
        job = s.scalar(select(LabExtractionJob))
        blob = repr({c.name: getattr(job, c.name) for c in LabExtractionJob.__table__.columns})
        events = [repr(e.details) for e in s.scalars(select(AuditEvent))]
    for text in [blob, *events]:
        assert "HbA1c" not in text and "6.1" not in text


def test_production_queues_uploads_by_default():
    from preventvital.config import ProductionConfig
    assert ProductionConfig.LAB_PROCESS_INLINE is False


def test_queue_settings_are_validated(make_app):
    from preventvital.config import ConfigError
    with pytest.raises(ConfigError):
        make_app(LAB_MAX_ATTEMPTS=0)
    with pytest.raises(ConfigError):
        make_app(LAB_QUEUE_MAX_PER_USER=0)


def test_memory_limit_is_optional():
    assert jobs.set_memory_limit(0) is False


def test_retry_needs_ownership_and_a_failed_report(qapp, qapi):
    rid = _upload(qapi).get_json()["report"]["id"]
    assert qapi.post(f"{BASE}/{rid}/retry", {}).get_json()["code"] == "not_retryable"   # still queued
    assert _run(qapp) == "succeeded"
    assert qapi.post(f"{BASE}/{rid}/retry", {}).status_code == 409                               # already read
    assert qapi.post(f"{BASE}/{rid}/cancel", {}).status_code == 409


def test_inline_mode_is_unchanged(lab_api):
    resp = upload(lab_api, sample("report_text_basic")[0])
    assert resp.status_code == 201 and resp.get_json()["report"]["status"] == "review_required"
    rid = resp.get_json()["report"]["id"]
    assert lab_api.get(f"{BASE}/{rid}/status").get_json()["processing"]["job_status"] == "succeeded"


def test_queued_upload_never_runs_ocr_in_the_request(make_app, monkeypatch):
    """W22 acceptance: the upload request returns without reading the document (a worker does that later)."""
    import time

    from tests.foundation.conftest import Api

    def boom(*a, **k):
        raise AssertionError("OCR ran inside the upload request")
    monkeypatch.setattr("preventvital.labs.docintel.pipeline.analyse_document", boom)
    app = make_app(LAB_PROCESS_INLINE=False, LAB_QUEUE_MAX_PER_USER=50)
    api = Api(app)
    consented(api)
    times = []
    for _ in range(20):
        t = time.perf_counter()
        resp = _upload(api, "report_scanned_vitamins")
        times.append(time.perf_counter() - t)
        assert resp.status_code == 202
    times.sort()
    print(f"queued upload latency p50={times[len(times) // 2] * 1000:.1f} ms p95={times[18] * 1000:.1f} ms")


def test_job_temp_dir_is_restored_when_workers_share_a_process(tmp_path):
    """Regression (Phase 21B gate): worker threads in one process must not leave tempfile pointing at another
    job's deleted directory."""
    import threading

    original = tempfile.tempdir
    seen, errors = [], []

    def job():
        try:
            with jobs._JobTempDir(tmp_path / "work") as d:
                seen.append(tempfile.gettempdir() == str(d))
                tempfile.mkstemp()            # the private directory is usable while the job runs
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)
    threads = [threading.Thread(target=job) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and seen == [True] * 8
    assert tempfile.tempdir == original
    assert not any((tmp_path / "work").iterdir())
