"""Role-based access control, privilege escalation and cross-user isolation."""
from __future__ import annotations

from sqlalchemy import select

from preventvital.models import AuditEvent

from .conftest import PASSWORD, Api, make_admin


def test_unauthenticated_requests_get_401(api):
    for method, path in [("GET", "/api/v1/me/profile"), ("PUT", "/api/v1/me/profile"),
                         ("GET", "/api/v1/me/consents"), ("POST", "/api/v1/me/deletion-requests"),
                         ("GET", "/api/v1/admin/users"), ("GET", "/api/v1/me/audit-events")]:
        r = api._call(method, path, json={})
        assert r.status_code == 401, path


def test_registration_cannot_choose_role(api):
    for extra in ({"roles": ["admin"]}, {"role": "clinician"}, {"is_admin": True}):
        r = api.post("/api/v1/auth/register", {"email": "sneaky@example.test", **extra})
        assert r.status_code == 400 and r.get_json()["code"] == "unknown_fields"


def test_patient_and_clinician_cannot_use_admin_endpoints(app, api, new_api, db_session):
    patient = api.register("patient@example.test")
    admin_id = make_admin(app)
    admin = new_api()
    admin.login("admin@example.test")
    clinician = new_api()
    cid = clinician.register("clinician@example.test")["id"]
    assert admin.put(f"/api/v1/admin/users/{cid}/roles/clinician").status_code == 200
    clinician.second_factor()       # a new staff member is outside until the second factor is set up

    for who in (api, clinician):
        assert who.get("/api/v1/admin/users").status_code == 403
        assert who.get("/api/v1/admin/audit-events").status_code == 403
        assert who.put(f"/api/v1/admin/users/{patient['id']}/roles/admin").status_code == 403
    denied = db_session.scalars(select(AuditEvent).where(AuditEvent.action == "authz.denied")).all()
    assert len(denied) == 6
    assert admin_id


def test_patient_cannot_escalate_own_role(api):
    me = api.register("climber@example.test")
    r = api.put(f"/api/v1/admin/users/{me['id']}/roles/admin")
    assert r.status_code == 403
    assert api.get("/api/v1/auth/me").get_json()["user"]["roles"] == ["patient"]


def test_admin_manages_roles_and_cannot_lock_self_out(app, new_api):
    admin_id = make_admin(app)
    admin = new_api()
    admin.login("admin@example.test")
    target = new_api().register("promote@example.test")
    r = admin.put(f"/api/v1/admin/users/{target['id']}/roles/clinician")
    assert sorted(r.get_json()["user"]["roles"]) == ["clinician", "patient"]
    assert admin.put(f"/api/v1/admin/users/{target['id']}/roles/superuser").status_code == 400
    r = admin.delete(f"/api/v1/admin/users/{target['id']}/roles/clinician")
    assert r.get_json()["user"]["roles"] == ["patient"]
    assert admin.delete(f"/api/v1/admin/users/{admin_id}/roles/admin").status_code == 409
    users = admin.get("/api/v1/admin/users").get_json()
    assert users["total"] == 2


def test_admin_endpoints_do_not_expose_health_profiles(app, new_api):
    make_admin(app)
    admin = new_api()
    admin.login("admin@example.test")
    user = new_api()
    user.register("private@example.test")
    user.grant("health_data_storage")
    user.put("/api/v1/me/profile", {"conditions": "synthetic-condition-xyz"})
    listing = admin.get("/api/v1/admin/users").get_data(as_text=True)
    events = admin.get("/api/v1/admin/audit-events").get_data(as_text=True)
    assert "synthetic-condition-xyz" not in listing and "synthetic-condition-xyz" not in events


def test_profiles_are_isolated_between_users(new_api):
    alice, bob = new_api(), new_api()
    alice.register("alice@example.test")
    bob.register("bob@example.test")
    alice.grant("health_data_storage")
    alice.put("/api/v1/me/profile", {"allergies": "synthetic-allergen"})
    assert "synthetic-allergen" not in bob.get("/api/v1/me/profile").get_data(as_text=True)


def test_cross_user_record_access_is_404_and_audited(app, new_api, db_session):
    alice, bob = new_api(), new_api()
    alice.register("alice2@example.test")
    bob_user = bob.register("bob2@example.test")
    consent_id = alice.grant("health_data_storage").get_json()["consent"]["id"]
    assert alice.get(f"/api/v1/me/consents/{consent_id}").status_code == 200
    r = bob.get(f"/api/v1/me/consents/{consent_id}")
    assert r.status_code == 404
    assert bob.get("/api/v1/me/consents/does-not-exist").status_code == 404, "same answer as a missing id"
    events = db_session.scalars(select(AuditEvent).where(AuditEvent.action == "authz.cross_user_denied")).all()
    assert len(events) == 1 and events[0].actor_user_id == bob_user["id"] and events[0].target_id == consent_id


def test_cross_user_deletion_request_access(make_app):
    app = make_app(DELETION_GRACE_SECONDS=3600)
    alice, bob = Api(app), Api(app)
    alice.register("alice3@example.test")
    bob.register("bob3@example.test")
    req = alice.post("/api/v1/me/deletion-requests", {"password": PASSWORD, "confirm": "DELETE MY ACCOUNT"})
    req_id = req.get_json()["deletion_request"]["id"]
    assert bob.get(f"/api/v1/me/deletion-requests/{req_id}").status_code == 404
    assert bob.post(f"/api/v1/me/deletion-requests/{req_id}/cancel").status_code == 404
    assert alice.get(f"/api/v1/me/deletion-requests/{req_id}").get_json()["deletion_request"]["status"] == "scheduled"
