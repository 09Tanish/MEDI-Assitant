"""Phase 18B (I12): evidence review workflow on the Phase 9B review portal. Every value here is SYNTHETIC."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sqlalchemy import select

from preventvital.assurance import workflow
from preventvital.models import User
from tests.assurance.conftest import ADMIN
from tests.assurance.helpers import credential_body, number_for
from tests.interpretation.conftest import staff

ROOT = Path(__file__).resolve().parents[2]
ITEM = {"item_type": "document", "ref": "synthetic/doc-1", "title": "Synthetic document",
        "content": {"text": "SYNTHETIC passage for review"}}


def _uid(app, email):
    with app.extensions["preventvital"].db.session_factory() as s:
        return s.scalar(select(User.id).where(User.email == email))


def _cred(adm, app, email, scope=("document",), **kw):
    body = credential_body(_uid(app, email), number_for(email), full_name=f"Synthetic {email}", scope=list(scope), **kw)
    return adm.post(f"{ADMIN}/reviewer-credentials", body)


def _assign(adm, app, item, email):
    return adm.post(f"{ADMIN}/review-items/{item['id']}/assignments", {"reviewer_user_id": _uid(app, email)})


def _decide(client, item, decision="approve"):
    body = {"decision": decision, "reviewer_name": "Synthetic Clinician", "qualification": "SYNTHETIC MBBS",
            "coi_declared": False, "content_checksum": item["content_checksum"]}
    if decision != "approve":
        body["comments"] = "SYNTHETIC comment"
    return client.post(f"{ADMIN}/review-items/{item['id']}/decisions", body)


def _state(app, item_id):
    from preventvital.assurance.models import ReviewItem
    with app.extensions["preventvital"].db.session_factory() as s:
        return workflow.workflow_state(s, s.get(ReviewItem, item_id))


def test_credentials_need_another_admin_and_a_clinician(app, new_api):
    adm = staff(app, new_api, "admin", "wf-adm@example.test")
    staff(app, new_api, "clinician", "wf-doc@example.test")
    staff(app, new_api, "admin", "wf-adm2@example.test")
    r = _cred(adm, app, "wf-adm@example.test")
    assert r.status_code == 403 and r.get_json()["code"] == "self_verification_forbidden"
    r = _cred(adm, app, "wf-adm2@example.test")
    assert r.status_code == 400 and r.get_json()["code"] == "not_a_clinician"
    assert _cred(adm, app, "wf-doc@example.test", scope=["not_a_type"]).status_code == 400
    r = _cred(adm, app, "wf-doc@example.test")
    assert r.status_code == 201 and r.get_json()["credential"]["status"] == "verified"
    doc = staff(app, new_api, "clinician", "wf-doc-self@example.test")
    assert doc.post(f"{ADMIN}/reviewer-credentials", credential_body("x", 1)).status_code == 403
    for missing in ("full_name", "registration_number", "expires_on", "scope"):       # an incomplete qualification is none
        body = {k: v for k, v in credential_body(_uid(app, "wf-doc-self@example.test"), 2).items() if k != missing}
        assert adm.post(f"{ADMIN}/reviewer-credentials", body).status_code == 400, missing


def test_assignment_restricts_decisions_and_states_progress(app, new_api):
    adm = staff(app, new_api, "admin", "wf2-adm@example.test")
    staff(app, new_api, "clinician", "wf2-a@example.test")
    staff(app, new_api, "clinician", "wf2-b@example.test")
    a = new_api()
    assert a.login("wf2-a@example.test").status_code == 200
    b = new_api()
    assert b.login("wf2-b@example.test").status_code == 200
    outsider = staff(app, new_api, "clinician", "wf2-out@example.test")
    item = adm.post(f"{ADMIN}/review-items", ITEM).get_json()["item"]
    assert _state(app, item["id"]) == "pending"
    # No credential: assignment refused.
    r = _assign(adm, app, item, "wf2-a@example.test")
    assert r.status_code == 400 and r.get_json()["code"] == "credential_required"
    # The submitter can never be assigned.
    r = _assign(adm, app, item, "wf2-adm@example.test")
    assert r.status_code == 403
    assert _cred(adm, app, "wf2-a@example.test").status_code == 201
    assert _cred(adm, app, "wf2-b@example.test").status_code == 201
    for email in ("wf2-a@example.test", "wf2-b@example.test"):
        r = adm.post(f"{ADMIN}/review-items/{item['id']}/assignments", {"reviewer_user_id": _uid(app, email)})
        assert r.status_code == 201
    assert _state(app, item["id"]) == "assigned"
    r = _decide(outsider, item)
    assert r.status_code == 403 and r.get_json()["code"] == "not_assigned"
    assert _decide(a, item).status_code == 201
    assert _state(app, item["id"]) == "under_review"
    assert _decide(b, item).status_code == 201
    assert _state(app, item["id"]) == "approved"
    with app.extensions["preventvital"].db.session_factory() as s:
        ok = workflow.approved_review(s, "document", "synthetic/doc-1")
    assert ok["approved"] is True and ok["review_ref"] == "document:synthetic/doc-1:v1"
    stats = adm.get(f"{ADMIN}/review-queue").get_json()
    assert stats["by_state"]["approved"] >= 1 and stats["verified_reviewers"] >= 2
    assert "release gates" in stats["note"]


def test_revoked_credential_no_longer_counts_and_retire_closes(app, new_api):
    adm = staff(app, new_api, "admin", "wf3-adm@example.test")
    a = staff(app, new_api, "clinician", "wf3-a@example.test")
    b = staff(app, new_api, "clinician", "wf3-b@example.test")
    cred_a = _cred(adm, app, "wf3-a@example.test").get_json()["credential"]["id"]
    _cred(adm, app, "wf3-b@example.test")
    item = adm.post(f"{ADMIN}/review-items", {**ITEM, "ref": "synthetic/doc-3"}).get_json()["item"]
    assert _decide(a, item).status_code == 201 and _decide(b, item).status_code == 201
    assert adm.post(f"{ADMIN}/reviewer-credentials/{cred_a}/revoke", {"reason": "SYNTHETIC lapse"}).status_code == 200
    with app.extensions["preventvital"].db.session_factory() as s:
        assert workflow.approved_review(s, "document", "synthetic/doc-3")["approved"] is False
    item2 = adm.post(f"{ADMIN}/review-items", {**ITEM, "ref": "synthetic/doc-4"}).get_json()["item"]
    assert adm.post(f"{ADMIN}/review-items/{item2['id']}/retire", {"reason": "SYNTHETIC superseded"}).status_code == 200
    assert _state(app, item2["id"]) == "retired"
    r = _assign(adm, app, item2, "wf3-b@example.test")
    assert r.status_code == 409


def test_rejection_and_revision_states(app, new_api):
    adm = staff(app, new_api, "admin", "wf4-adm@example.test")
    a = staff(app, new_api, "clinician", "wf4-a@example.test")
    b = staff(app, new_api, "clinician", "wf4-b@example.test")
    for email in ("wf4-a@example.test", "wf4-b@example.test"):
        assert _cred(adm, app, email).status_code == 201
    item = adm.post(f"{ADMIN}/review-items", {**ITEM, "ref": "synthetic/doc-5"}).get_json()["item"]
    _decide(a, item, "changes_requested")
    _decide(b, item, "changes_requested")
    assert _state(app, item["id"]) == "revision_required"
    item = adm.post(f"{ADMIN}/review-items", {**ITEM, "ref": "synthetic/doc-6"}).get_json()["item"]
    _decide(a, item, "reject")
    _decide(b, item, "reject")
    assert _state(app, item["id"]) == "rejected"
    with app.extensions["preventvital"].db.session_factory() as s:
        assert workflow.approved_review(s, "document", "synthetic/doc-6")["approved"] is False


def _package_tasks():
    return json.loads((ROOT / "knowledge/review/packages/evidence_governance.json").read_text())["sources"]


def test_package_tasks_enqueue_idempotently_and_staleness_is_detected(app, new_api):
    admin_id = None
    staff(app, new_api, "admin", "wf5-adm@example.test")
    admin_id = _uid(app, "wf5-adm@example.test")
    tasks = _package_tasks()[:6]
    with app.extensions["preventvital"].db.session_factory() as s:
        assert workflow.enqueue_package_tasks(s, admin_id, tasks)["created"] == 6
        s.commit()
        again = workflow.enqueue_package_tasks(s, admin_id, tasks)
        assert again == {"created": 0, "unchanged": 6, "retired_as_stale": 0}
        assert workflow.stale_items(s, tasks) == []
        changed = [dict(tasks[0], reason="SYNTHETIC changed content")] + tasks[1:]
        stale = workflow.stale_items(s, changed)
        assert len(stale) == 1 and stale[0]["ref"] == tasks[0]["task_id"]
        result = workflow.enqueue_package_tasks(s, admin_id, changed)
        assert result == {"created": 1, "unchanged": 5, "retired_as_stale": 1}
        assert workflow.stale_items(s, changed) == []
        s.commit()


def test_evidence_governance_package_counts_and_carries_no_approval():
    pkg = json.loads((ROOT / "knowledge/review/packages/evidence_governance.json").read_text())
    counts = pkg["task_counts"]
    assert counts["source_document"] == 100 and counts["illustration_mapping"] == 95
    conflicts = json.loads((ROOT / "knowledge/evidence/conflict_registry.json").read_text())["conflicts"]
    assert counts["terminology_term"] == 50 and counts["evidence_conflict"] == len(conflicts) >= 5
    assert counts["guideline_version"] >= 1 and counts["regional_form"] >= 1
    assert pkg["reviewer"] is None and pkg["review_status"] == "pending_review"
    assert all(t["review_status"] == "pending_review" for t in pkg["sources"])
    from preventvital.assurance.models import REVIEW_ITEM_TYPES
    assert {t["assurance_item_type"] for t in pkg["sources"]} <= set(REVIEW_ITEM_TYPES)
    # Priority is ordering only: conflicts come first.
    assert pkg["sources"][0]["task_type"] == "evidence_conflict"


def test_review_packages_are_not_stale():
    """Regression for the Phase 18A CI failure: generated review packages must match the corpus they describe."""
    r = subprocess.run([sys.executable, "tools/build_review_packages.py", "--check"], cwd=ROOT, capture_output=True,
                       text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
