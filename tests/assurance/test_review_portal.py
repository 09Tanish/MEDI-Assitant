"""Clinician review portal (Phase 9B): independence, conflict of interest, consensus, no patient data."""

from __future__ import annotations

from tests.assurance.conftest import ADMIN
from tests.assurance.helpers import verified_reviewer
from tests.interpretation.conftest import staff

ITEM = {"item_type": "emergency_guidance", "ref": "emergency/cardiac_arrest_pathway", "title": "Arrest pathway text",
        "content": {"steps": ["SYNTHETIC step one", "SYNTHETIC step two"]}}


def _decide(client, item, decision="approve", coi=False, **kw):
    body = {"decision": decision, "reviewer_name": "Synthetic Clinician", "qualification": "SYNTHETIC MBBS",
            "coi_declared": coi, "content_checksum": item["content_checksum"]}
    if decision != "approve":
        body["comments"] = "SYNTHETIC comment"
    if coi:
        body["coi_details"] = "SYNTHETIC conflict"
    body.update(kw)
    return client.post(f"{ADMIN}/review-items/{item['id']}/decisions", body)


def test_review_workflow_consensus_and_independence(app, new_api):
    adm = staff(app, new_api, "admin", "adm-r@example.test")
    item = adm.post(f"{ADMIN}/review-items", ITEM).get_json()["item"]
    assert item["consensus"]["state"] == "awaiting_reviews"
    d1 = staff(app, new_api, "clinician", "d1@example.test")
    d2 = staff(app, new_api, "clinician", "d2@example.test")
    d3 = staff(app, new_api, "clinician", "d3@example.test")
    assert _decide(d1, item).get_json()["code"] == "credential_required"      # a role alone is no qualification
    for n in (1, 2, 3):
        verified_reviewer(app, f"d{n}@example.test", "emergency_guidance")
    assert _decide(d1, item).status_code == 201
    assert _decide(d1, item).status_code == 409  # one decision per reviewer
    assert _decide(d3, item, coi=True).status_code == 201  # kept, excluded from consensus
    state = adm.get(f"{ADMIN}/review-items/{item['id']}").get_json()["item"]["consensus"]
    assert state["state"] == "awaiting_reviews" and state["conflicted_decisions"] == 1
    assert _decide(d2, item, decision="changes_requested").status_code == 201
    state = adm.get(f"{ADMIN}/review-items/{item['id']}").get_json()["item"]["consensus"]
    assert state["state"] == "disagreement_needs_adjudication" and state["percent_agreement"] == 0.5


def test_creator_cannot_review_admin_cannot_decide_and_coi_is_required(app, new_api):
    doc = staff(app, new_api, "clinician", "creator@example.test")
    item = doc.post(f"{ADMIN}/review-items", ITEM).get_json()["item"]
    assert _decide(doc, item).status_code == 403
    adm = staff(app, new_api, "admin", "adm-x@example.test")
    assert _decide(adm, item).status_code == 403
    other = staff(app, new_api, "clinician", "other@example.test")
    verified_reviewer(app, "other@example.test", "emergency_guidance")
    r = _decide(other, item, coi=None)
    assert r.status_code == 400 and r.get_json()["code"] == "coi_declaration_required"
    assert _decide(other, item, decision="reject", comments=None).status_code == 400  # reasons required
    assert _decide(other, item, content_checksum="0" * 64).status_code == 409


def test_review_items_refuse_patient_data(app, new_api):
    adm = staff(app, new_api, "admin", "adm-p@example.test")
    r = adm.post(f"{ADMIN}/review-items", {**ITEM, "content": {"patient_id": "abc"}})
    assert r.status_code == 400 and r.get_json()["code"] == "patient_data_refused"
    r = adm.post(f"{ADMIN}/review-items", {**ITEM, "content": {"note": "call 9876543210"}})
    assert r.status_code == 400


def test_patients_and_anonymous_users_cannot_use_the_portal(api, new_api):
    assert new_api().get(f"{ADMIN}/review-items").status_code == 401
    api.register()
    assert api.get(f"{ADMIN}/review-items").status_code == 403
    assert api.post(f"{ADMIN}/review-items", ITEM).status_code == 403


def test_new_version_on_content_change_and_agreement_statistics(app, new_api):
    adm = staff(app, new_api, "admin", "adm-v@example.test")
    a = adm.post(f"{ADMIN}/review-items", ITEM).get_json()["item"]
    b = adm.post(f"{ADMIN}/review-items", {**ITEM, "content": {"steps": ["changed"]}}).get_json()["item"]
    assert (a["version"], b["version"]) == (1, 2) and a["content_checksum"] != b["content_checksum"]
    body = adm.get(f"{ADMIN}/reviewer-agreement?min_shared=1").get_json()
    assert body["reviewer_pairs_measured"] == 0
    assert adm.get(f"{ADMIN}/reviewer-agreement?min_shared=x").status_code == 400


def test_cohen_kappa():
    from preventvital.assurance.stats import cohen_kappa
    assert cohen_kappa([("a", "a"), ("b", "b"), ("a", "b"), ("b", "a")]) == 0.0
    assert cohen_kappa([("a", "a"), ("b", "b")]) == 1.0
    assert cohen_kappa([]) is None
