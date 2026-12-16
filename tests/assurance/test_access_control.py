"""Role boundaries (Phase 9B): the clinician role is for governance, never broad patient-record access."""

from __future__ import annotations

from tests.assurance.conftest import ADMIN
from tests.interpretation.conftest import staff


def test_clinician_cannot_read_other_users_records_or_admin_lists(app, api, new_api):
    api.register()
    assert api.grant("health_data_storage").status_code in (200, 201)
    assert api.grant("health_tracking").status_code in (200, 201)
    obs = api.post("/api/v1/health/vitals", {"kind": "heart_rate", "values": {"value": 70}, "unit": "/min",
                                             "measured_at": "2026-12-10T08:30:00+05:30"})
    assert obs.status_code == 201, obs.get_json()
    oid = obs.get_json()["observation"]["id"]
    doc = staff(app, new_api, "clinician", "doc-ac@example.test")
    assert doc.get(f"/api/v1/health/vitals/{oid}").status_code in (403, 404)
    assert doc.get("/api/v1/health/vitals").get_json().get("observations", []) == []
    for path in ("/api/v1/admin/users", f"{ADMIN}/incidents", "/api/v1/admin/audit-events"):
        assert doc.get(path).status_code in (403, 404), path


def test_public_registration_cannot_assign_staff_roles(api):
    r = api.post("/api/v1/auth/register", {"email": "x@example.test", "password": "Synthetic-Pass-2026!",
                                           "roles": ["clinician"]})
    assert r.status_code == 400
    api.register()
    assert api.get("/api/v1/auth/me").get_json()["user"]["roles"] == ["patient"]


def test_anonymous_users_keep_the_medibot_chat(api):
    r = api.post("/api/chat", {"message": "what is hypertension"}, csrf=False)
    assert r.status_code == 200
