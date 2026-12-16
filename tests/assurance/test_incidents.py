"""Incident reporting and triage (Phase 9B). SYNTHETIC reports only."""

from __future__ import annotations

from sqlalchemy import text

from tests.assurance.conftest import ADMIN, A
from tests.interpretation.conftest import staff

REPORT = {"category": "incorrect_information", "reported_severity": "no_harm",
          "description": "SYNTHETIC: an answer quoted an outdated source."}


def test_signed_in_user_reports_and_sees_only_their_own(api, new_api):
    assert new_api().post(f"{A}/incidents", REPORT).status_code == 401
    api.register()
    r = api.post(f"{A}/incidents", REPORT)
    assert r.status_code == 201 and r.get_json()["incident"]["status"] == "new"
    other = new_api()
    other.register()
    assert other.get(f"{A}/incidents").get_json()["incidents"] == []
    assert len(api.get(f"{A}/incidents").get_json()["incidents"]) == 1


def test_invalid_reports_are_rejected(api):
    api.register()
    assert api.post(f"{A}/incidents", {**REPORT, "category": "bogus"}).status_code == 400
    assert api.post(f"{A}/incidents", {**REPORT, "description": ""}).status_code == 400
    assert api.post(f"{A}/incidents", {**REPORT, "capability_id": "ghost"}).status_code == 400
    assert api.post(f"{A}/incidents", {**REPORT, "user_id": "x"}).status_code == 400  # mass assignment


def test_emergency_wording_in_a_report_gets_112_guidance(api):
    api.register()
    r = api.post(f"{A}/incidents", {**REPORT, "category": "missed_emergency",
                                    "description": "my father collapsed and is not breathing right now"})
    assert r.status_code == 201 and "emergency" in r.get_json()


def test_admin_triages_with_hazard_links_and_clinician_cannot_list(app, api, new_api):
    api.register()
    iid = api.post(f"{A}/incidents", REPORT).get_json()["incident"]["id"]
    adm = staff(app, new_api, "admin", "adm-inc@example.test")
    doc = staff(app, new_api, "clinician", "doc-inc@example.test")
    assert doc.get(f"{ADMIN}/incidents").status_code == 403
    assert api.get(f"{ADMIN}/incidents").status_code == 403
    assert adm.patch(f"{ADMIN}/incidents/{iid}", {"status": "triaged", "note": "n", "linked_hazards": ["HAZ-999"]}
                     ).status_code == 400
    r = adm.patch(f"{ADMIN}/incidents/{iid}", {"status": "investigating", "note": "SYNTHETIC triage",
                                               "linked_hazards": ["HAZ-004"]})
    assert r.status_code == 200
    inc = r.get_json()["incident"]
    assert inc["status"] == "investigating" and inc["triage"]["linked_hazards"] == ["HAZ-004"]
    assert adm.get(f"{ADMIN}/incidents?status=investigating").get_json()["incidents"][0]["id"] == iid


def test_description_is_encrypted_at_rest(app, api):
    api.register()
    api.post(f"{A}/incidents", REPORT)
    with app.extensions["preventvital"].db.session_factory() as s:
        raw = s.execute(text("SELECT description FROM incident_reports")).scalar()
    assert raw.startswith("pv1:") and "outdated" not in raw


def test_account_erasure_anonymises_reports(app, api):
    from preventvital.assurance.models import IncidentReport
    from preventvital.assurance.service import ERASED_TEXT
    api.register()
    api.post(f"{A}/incidents", REPORT)
    from tests.health.test_api import CONFIRM_DELETE
    assert api.post("/api/v1/me/deletion-requests", CONFIRM_DELETE).status_code == 202
    with app.extensions["preventvital"].db.session_factory() as s:
        row = s.query(IncidentReport).one()
        assert row.reporter_user_id is None and row.description == ERASED_TEXT
        assert row.category == "incorrect_information"
