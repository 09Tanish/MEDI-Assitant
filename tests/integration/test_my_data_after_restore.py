"""UX-02: what the page "My Data" does works for a person on a restored service as well. SYNTHETIC people and values."""
from __future__ import annotations

from preventvital.operations import maintenance
from tests.foundation.conftest import Api, PASSWORD, make_app  # noqa: F401
from tests.integration.test_backup_postgres import backup_key, pg_db  # noqa: F401
from tests.integration.test_recovery_lock import Site, backup, finish

LIST = "/api/v1/me/deletion-requests"
CONFIRM = {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"}


def _used(app, email):
    api = Api(app)
    api.register(email)
    for purpose in ("health_data_storage", "health_tracking"):
        assert api.grant(purpose).status_code == 201
    return api


def test_a_person_sees_their_own_deletion_requests(make_app):  # noqa: F811
    app = make_app(DELETION_GRACE_SECONDS=7 * 24 * 3600)
    api, other = _used(app, "waits@example.test"), _used(app, "other@example.test")
    assert Api(app).get(LIST).status_code == 401
    assert api.get(LIST).get_json() == {"deletion_requests": []}
    req = api.post(LIST, CONFIRM).get_json()["deletion_request"]
    assert api.get(LIST).get_json()["deletion_requests"] == [req] and req["status"] == "scheduled"
    assert other.get(LIST).get_json()["deletion_requests"] == []
    assert api.post(f"{LIST}/{req['id']}/cancel").status_code == 200
    assert api.get(LIST).get_json()["deletion_requests"][0]["status"] == "cancelled"


def test_download_withdrawal_and_deletion_work_after_a_restore(make_app, tmp_path, backup_key, request):  # noqa: F811
    site = Site(make_app, tmp_path, "sqlite", request)
    _used(site.app, "after.restore@example.test")
    gone = _used(site.app, "leaves.before@example.test")
    bundle = backup.create_backup(site.url, str(site.files), str(site.tmp / "b"))
    assert gone.post(LIST, CONFIRM).status_code == 202                  # after the backup: the restore must not bring it back
    with site.app.app_context():
        assert maintenance.run()["failed"] == []                        # writes until when the list of deletions is complete
    app, _ = site.restore(bundle)
    finish(app)
    assert Api(app).login("leaves.before@example.test").status_code == 401
    api = Api(app)
    assert api.login("after.restore@example.test").status_code == 200
    out = api.post("/api/v1/me/export", {"password": PASSWORD})
    assert out.status_code == 200 and out.get_json()["records"]["consent_records"]
    assert api.post("/api/v1/me/consents/health_tracking/withdraw", {}).status_code == 200
    assert api.get("/api/v1/me/consents").get_json()["status"]["health_tracking"]["granted"] is False
    assert api.get(LIST).get_json() == {"deletion_requests": []}
    assert api.post(LIST, CONFIRM).get_json()["deletion_request"]["status"] == "completed"
    assert Api(app).login("after.restore@example.test").status_code == 401


def test_a_deletion_that_was_taken_back_does_not_run_after_a_restore(make_app, tmp_path, backup_key, request):  # noqa: F811
    from datetime import timedelta

    from preventvital.core.db import independent_session, utcnow
    from preventvital.core.models import DataDeletionRequest
    from preventvital.privacy import erasure
    site = Site(make_app, tmp_path, "sqlite", request)
    stays, _leaves = _used(site.app, "stays@example.test"), _used(site.app, "leaves@example.test")
    with site.app.app_context(), independent_session() as s:
        from preventvital.core.models import User
        for email in ("stays@example.test", "leaves@example.test"):
            user = next(u for u in s.query(User) if u.email == email)
            erasure.schedule_deletion(s, user, 24 * 3600)
    bundle = backup.create_backup(site.url, str(site.files), str(site.tmp / "b"))
    waiting = stays.get(LIST).get_json()["deletion_requests"][0]
    assert waiting["status"] == "scheduled" and stays.post(f"{LIST}/{waiting['id']}/cancel").status_code == 200
    with site.app.app_context():
        assert maintenance.run()["failed"] == []
    app, _ = site.restore(bundle)
    with app.app_context(), independent_session() as s:                 # the restored copy: both wait, and the time is over
        for row in s.query(DataDeletionRequest):
            assert row.status == "scheduled"
            row.scheduled_for = utcnow() - timedelta(hours=1)
        s.flush()
        assert waiting["id"] not in [r.id for r in erasure.due_requests(s)] and len(erasure.due_requests(s)) == 1
    finish(app)
    with app.app_context():
        maintenance.run()
    api = Api(app)
    assert api.login("stays@example.test").status_code == 200
    assert api.get(LIST).get_json()["deletion_requests"][0]["status"] == "cancelled"
    assert Api(app).login("leaves@example.test").status_code == 401
