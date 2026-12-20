"""Phase 20B: data correction, concurrency and recovery verification. Synthetic data only.

SQLite (always): an interrupted correction leaves no trace; a backup restored into a new database keeps every
correction and review decision. PostgreSQL (opt-in, PREVENTVITAL_TEST_POSTGRES_URL): many simultaneous writers of the
same correction and two simultaneous first review decisions on the same group."""
from __future__ import annotations

import threading

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import func, select

from tests.dataquality.test_postgres import POSTGRES_URL, pg_app  # noqa: F401
from tests.foundation.conftest import Api, api, app, make_app  # noqa: F401
from tests.interpretation.conftest import confirm_report
from tests.labs.conftest import consented

DQ = "/api/v1/data-quality"


def _uid(client) -> str:
    return client.get("/api/v1/auth/me").get_json()["user"]["id"]


def _conflict(client):
    confirm_report(client)
    confirm_report(client, corrections={"glucose_fasting": {"value": "140", "reason": "synthetic conflict"}})
    return next(g for g in client.get(f"{DQ}/review").get_json()["groups"] if g["kind"] == "conflict")


def test_interrupted_correction_leaves_no_trace_and_can_be_retried(app, api):  # noqa: F811
    from preventvital.dataquality import service
    from preventvital.dataquality.models import LabAmendment
    consented(api)
    _rid, ids = confirm_report(api)
    oid, uid = ids["glucose_fasting"], _uid(api)
    factory = app.extensions["preventvital"].db.session_factory
    with app.test_request_context():
        s = factory()
        try:
            service.amend(s, uid, oid, {"value": "105", "reason": "will be interrupted", "expected_version": 0})
            s.flush()
            s.rollback()                       # simulated crash before commit
        finally:
            s.close()
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(LabAmendment)) == 0
    hist = api.get(f"{DQ}/observations/{oid}/history").get_json()
    assert hist["current"]["value"] == "104" and hist["version"] == 0
    r = api.post(f"{DQ}/observations/{oid}/amendments", {"value": "105", "reason": "retry", "expected_version": 0})
    assert r.status_code == 201


def test_stale_version_after_a_correction_is_refused(api):  # noqa: F811
    consented(api)
    _rid, ids = confirm_report(api)
    oid = ids["glucose_fasting"]
    assert api.post(f"{DQ}/observations/{oid}/amendments",
                    {"value": "105", "reason": "first", "expected_version": 0}).status_code == 201
    r = api.post(f"{DQ}/observations/{oid}/amendments", {"value": "106", "reason": "stale", "expected_version": 0})
    assert r.status_code == 409 and r.get_json()["current_version"] == 1
    assert api.get(f"{DQ}/observations/{oid}/history").get_json()["current"]["value"] == "105"


def test_backup_restore_keeps_corrections_and_review_decisions(app, api, tmp_path, monkeypatch):  # noqa: F811
    import tools.backup as backup
    from preventvital import _data_keys
    from preventvital.dataquality.models import DataQualityDecision, LabAmendment
    monkeypatch.setenv("PREVENTVITAL_BACKUP_KEY", Fernet.generate_key().decode())
    consented(api)
    g = _conflict(api)
    keep = next(o["observation_id"] for o in g["observations"] if o["value"] == "104")
    assert api.post(f"{DQ}/review/{g['group_id']}/decision", {"decision": "conflict_kept_with_exclusion",
                    "kept_observation_id": keep, "reason": "synthetic"}).status_code == 201
    assert api.post(f"{DQ}/observations/{keep}/amendments",
                    {"value": "103", "reason": "synthetic correction", "expected_version": 0}).status_code == 201
    ext = app.extensions["preventvital"]
    bundle = backup.create_backup(ext.cfg["DATABASE_URL"], ext.cfg["LAB_STORAGE_DIR"], str(tmp_path / "b"))
    monkeypatch.setenv("PREVENTVITAL_DATA_KEYS", ",".join(_data_keys(ext.cfg)))
    target = tmp_path / "restored.db"
    res = backup.restore_backup(str(bundle), f"sqlite:///{target}", str(tmp_path / "rf"))
    assert res["status"] == "ok", res
    from app import create_app
    restored = create_app(db_path=str(target), env="testing")
    with restored.extensions["preventvital"].db.session_factory() as s:
        amendments = s.scalars(select(LabAmendment)).all()
        decisions = s.scalars(select(DataQualityDecision)).all()
        assert [(a.observation_id, a.sequence) for a in amendments] == [(keep, 1)]
        assert [(d.sequence, d.decision) for d in decisions] == [(1, "conflict_kept_with_exclusion")]
    with restored.app_context(), restored.test_request_context():
        from preventvital.dataquality import service
        with restored.extensions["preventvital"].db.session_factory() as s:
            hist = service.observation_history(s, _uid(api), keep)
    assert hist["current"]["value"] == "103" and hist["original"]["value"] == "104"


# ----------------------------------------------------------------------------------------- PostgreSQL
pg = pytest.mark.skipif(not POSTGRES_URL, reason="set PREVENTVITAL_TEST_POSTGRES_URL to run PostgreSQL tests")


@pg
def test_many_simultaneous_writers_exactly_one_correction_wins(pg_app):  # noqa: F811
    from preventvital.core.errors import ApiError
    from preventvital.dataquality import service
    from preventvital.dataquality.models import LabAmendment
    client = Api(pg_app)
    consented(client)
    _rid, ids = confirm_report(client)
    oid, uid = ids["glucose_fasting"], _uid(client)
    factory = pg_app.extensions["preventvital"].db.session_factory
    barrier, results, lock = threading.Barrier(6), [], threading.Lock()

    def writer(i: int):
        with pg_app.test_request_context():
            s = factory()
            try:
                barrier.wait(10)
                service.amend(s, uid, oid, {"value": str(110 + i), "reason": f"w{i}", "expected_version": 0})
                s.commit()
                out = "committed"
            except ApiError as exc:
                s.rollback()
                out = exc.status
            finally:
                s.close()
            with lock:
                results.append(out)

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert results.count("committed") == 1 and results.count(409) == 5, results
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(LabAmendment).where(LabAmendment.observation_id == oid)) == 1


@pg
def test_simultaneous_first_review_decisions_one_wins_without_server_error(pg_app):  # noqa: F811
    from preventvital.core.errors import ApiError
    from preventvital.dataquality import service
    from preventvital.dataquality.models import DataQualityDecision, DataQualityReviewItem
    client = Api(pg_app)
    consented(client)
    g = _conflict(client)
    uid = _uid(client)
    keep = g["observations"][0]["observation_id"]
    factory = pg_app.extensions["preventvital"].db.session_factory
    barrier, results, lock = threading.Barrier(2), [], threading.Lock()

    def decider(i: int):
        with pg_app.test_request_context():
            s = factory()
            try:
                barrier.wait(10)
                service.decide(s, uid, g["group_id"], "conflict_kept_with_exclusion", kept_observation_id=keep,
                               reason=f"d{i}")
                s.commit()
                out = "committed"
            except ApiError as exc:
                s.rollback()
                out = exc.status
            except Exception as exc:  # anything else would surface as a 500
                s.rollback()
                out = type(exc).__name__
            finally:
                s.close()
            with lock:
                results.append(out)

    threads = [threading.Thread(target=decider, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert sorted(map(str, results)) == ["409", "committed"], results
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(DataQualityReviewItem)) == 1
        assert s.scalar(select(func.count()).select_from(DataQualityDecision)) == 1
