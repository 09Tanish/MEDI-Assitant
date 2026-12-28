"""UX-10: what the staff pages rely on. Every person, item and decision here is SYNTHETIC."""
from __future__ import annotations

import time

from preventvital.assurance import display, dual_review
from preventvital.core.db import transaction
from preventvital.knowledge.models import KnowledgeSource
from preventvital.models import User
from tests.assurance.conftest import ADMIN, Api, api, app, make_app, new_api, staff  # noqa: F401
from tests.assurance.helpers import credential_body
from tools import build_review_packages

STOP = "/api/v1/admin/service/suspension"
PILOT = "/api/v1/admin/pilot/invitations"
SOURCE_TASK = {"task_type": "source_document", "task_id": "source_document:syn-1", "ref": "syn-1", "title": "Synthetic Journal",
               "steps": ["SYNTHETIC"]}
TERM_TASK = {"task_type": "terminology_term", "task_id": "terminology_term:syn", "ref": "syn", "title": "Synthetic term",
             "emergency_term": True, "steps": ["SYNTHETIC"]}


def _item(admin, content, ref, item_type="document"):
    made = admin.post(f"{ADMIN}/review-items", {"item_type": item_type, "ref": ref, "title": content.get("title", ref),
                                                "content": content})
    assert made.status_code == 201, made.get_json()
    return made.get_json()["item"]["id"]


def _doctors(app, new_api, admin, count=2):  # noqa: F811
    out = []
    for n in range(1, count + 1):
        email = f"ux10-doc{n}@example.test"
        doctor = staff(app, new_api, "clinician", email)
        with app.extensions["preventvital"].db.session_factory() as s:
            uid = s.query(User).filter_by(email=email).one().id
        assert admin.post(f"{ADMIN}/reviewer-credentials", credential_body(uid, n)).status_code == 201
        out.append(doctor)
    return out


def _decide(doctor, item_id, decision="approve"):
    checksum = doctor.get(f"{ADMIN}/review-items/{item_id}").get_json()["item"]["content_checksum"]
    return doctor.post(f"{ADMIN}/review-items/{item_id}/decisions", {
        "decision": decision, "comments": "SYNTHETIC private reason", "coi_declared": False, "content_checksum": checksum})


def test_the_urgent_topics_keep_those_of_the_review_packages():
    assert build_review_packages.EMERGENCY_TOPICS <= display.URGENT_TOPICS


def test_the_list_names_the_source_and_marks_urgent_content(app, new_api):  # noqa: F811
    with app.app_context(), transaction() as s:
        s.add(KnowledgeSource(source_id="syn-1", method="synthetic", title="Synthetic chest pain guide",
                              organization="Synthetic Journal", category="cardiovascular", topics=["heart_attack"],
                              licensing_status="public_domain", url="javascript:alert(1)"))
    admin = staff(app, new_api, "admin", "ux10-admin@example.test")
    source_id, term_id, plain_id = (_item(admin, SOURCE_TASK, "a"), _item(admin, TERM_TASK, "b"),
                                    _item(admin, {"steps": ["SYNTHETIC"]}, "c"))
    shown = {i["id"]: i for i in admin.get(f"{ADMIN}/review-items").get_json()["items"]}
    assert shown[source_id]["heading"] == "Synthetic chest pain guide (Synthetic Journal)"
    assert shown[source_id]["urgent"] and shown[source_id]["topics"] == ["heart_attack"]
    assert shown[term_id]["urgent"] and shown[term_id]["heading"] == "Term: Synthetic term"
    assert shown[plain_id]["urgent"] is False
    assert shown[plain_id]["mine"] == {"decided": False, "assigned": False}
    one = admin.get(f"{ADMIN}/review-items/{source_id}").get_json()["item"]
    assert one["source"]["title"] == "Synthetic chest pain guide" and one["source"]["url"] is None     # no script links


def test_one_person_never_approves_and_the_first_decision_stays_hidden(app, new_api):  # noqa: F811
    admin = staff(app, new_api, "admin", "ux10-admin@example.test")
    first, second = _doctors(app, new_api, admin)
    item = _item(admin, {"steps": ["SYNTHETIC"]}, "d")
    assert _decide(first, item).status_code == 201
    assert _decide(first, item).get_json()["code"] == "already_reviewed"
    mine = first.get(f"{ADMIN}/review-items?page=1").get_json()["items"][0]
    assert mine["mine"]["decided"] and mine["consensus"]["state"] == "awaiting_reviews"

    def hidden(who):
        page = who.get(f"{ADMIN}/review-items/{item}")
        listed = who.get(f"{ADMIN}/review-items").get_json()["items"][0]["consensus"]
        with app.extensions["preventvital"].db.session_factory() as s:
            history = str(dual_review.history(s, item))
        assert "private reason" not in page.get_data(as_text=True) + history and "approve" not in history
        assert page.get_json()["item"]["decisions_hidden"] is True and page.get_json()["item"]["decisions"] == []
        assert sum(listed["counts"].values()) == 0 and listed["percent_agreement"] is None

    hidden(second)
    hidden(admin)
    events = admin.get("/api/v1/admin/audit-events?action=assurance.review.decision").get_json()["events"]
    assert {e["details"].get("decision") for e in events if e["outcome"] == "success"} == {"see the review item"}      # nor in the audit list
    # Retired before the second review: the same content may come back, so the first decision stays hidden (UX-10).
    assert admin.post(f"{ADMIN}/review-items/{item}/retire", {"reason": "SYNTHETIC"}).status_code == 200
    hidden(second)


def test_a_stop_reaches_a_second_instance_within_ten_seconds(make_app):  # noqa: F811
    one, two = make_app(), make_app()
    admin = staff(one, lambda: Api(one), "admin", "ux10-stop@example.test")
    other = Api(two)
    assert other.login("ux10-stop@example.test").status_code == 200
    assert other.get(STOP).get_json()["suspended"] is False
    started = time.monotonic()
    assert admin.post(STOP, {"action": "suspend", "reason": "SYNTHETIC drill", "application": "preventvital"}).status_code == 200
    seen = other.get(STOP).get_json()
    assert seen["applications"] == {"preventvital": True, "medibot": False}
    assert Api(two).client.get("/api/v1/vita/status").status_code in (401, 503)
    assert time.monotonic() - started < 10
    assert seen["names"]["preventvital"] == "PreventVital" and seen["history"][0]["actor_email"] == "ux10-stop@example.test" and seen["history"][0]["reason"] == "SYNTHETIC drill"


def test_the_staff_pages_data_is_refused_to_others(app, api, new_api):  # noqa: F811
    for path in (STOP, PILOT, f"{ADMIN}/review-items"):
        assert new_api().get(path).status_code == 401
    patient = staff(app, new_api, "patient", "ux10-patient@example.test")
    for path in (STOP, PILOT, f"{ADMIN}/review-items"):
        assert patient.get(path).status_code == 403
    assert patient.post(STOP, {"action": "suspend", "reason": "SYNTHETIC"}).status_code == 403
    admin = staff(app, new_api, "admin", "ux10-admin@example.test")
    assert admin.post(PILOT, {"email": "a@pilot.test", "screened": True}).status_code == 403      # a clinician makes codes


def test_the_invitation_list_has_states_and_no_person(make_app):  # noqa: F811
    app = make_app(PILOT_MODE="synthetic")  # noqa: F811
    doctor = staff(app, lambda: Api(app), "clinician", "ux10-study@example.test")
    made = doctor.post(PILOT, {"email": "invented@pilot.test", "screened": True}).get_json()["invitation"]
    listed = doctor.get(f"{PILOT}?page=1&per_page=1")
    assert listed.get_json()["total"] == 1 and listed.get_json()["invitations"][0]["state"] == "open"
    assert set(listed.get_json()["invitations"][0]) == {"id", "study_number", "state", "created_at", "expires_at"}
    assert "invented@pilot.test" not in listed.get_data(as_text=True) and made["code"] not in listed.get_data(as_text=True)
    assert doctor.post(f"{PILOT}/{made['id']}/revoke").status_code == 200
    assert doctor.get(PILOT).get_json()["invitations"][0]["state"] == "revoked"
