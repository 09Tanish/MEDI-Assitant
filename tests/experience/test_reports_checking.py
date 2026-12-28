"""UX-03 / UX-04 rules on the server: unsure values cannot be confirmed unseen, the same file counts once, and only the
owner sees any of it. Every report here is SYNTHETIC."""
from __future__ import annotations

from tests.experience.conftest import E, confirm_report, consented
from tests.interpretation.conftest import LABS, by_test, observations
from tests.labs.conftest import sample, upload, verify_unsure


def _uploaded(api, name: str = "report_text_basic") -> str:
    data, ext = sample(name)
    resp = upload(api, data, "synthetic" + ext)
    assert resp.status_code == 201, resp.get_json()
    rid = resp.get_json()["report"]["id"]
    assert api.patch(f"{LABS}/reports/{rid}/metadata", {"sample_date": "2026-03-12"}).status_code == 200
    return rid


def test_a_highlighted_value_cannot_be_confirmed_unseen(patient):
    rid = _uploaded(patient)
    ldl = by_test(patient, rid)["ldl_cholesterol"]
    # highlighted, but not one of the extraction's mandatory checks: before UX-03 this could be saved unseen
    assert ldl["unsure_fields"] == ["test"] and ldl["provenance"]["open_required_fields"] == []
    resp = patient.post(f"{LABS}/reports/{rid}/confirm", {"exclude": []})
    assert resp.status_code == 409 and resp.get_json()["code"] == "unresolved_warnings"
    assert resp.get_json()["observations"] == {ldl["id"]: ["needs_verification"]}
    assert all(o["status"] == "pending" for o in observations(patient, rid))
    assert patient.get(f"{LABS}/observations").get_json()["observations"] == []
    # comparing it with the report is recorded and keeps the value as it was read
    url = f"{LABS}/reports/{rid}/observations/{ldl['id']}"
    seen = patient.patch(url, {"verified_fields": ["test"]}).get_json()["observation"]
    assert seen["unsure_fields"] == [] and seen["raw"] == ldl["raw"]
    assert patient.post(f"{LABS}/reports/{rid}/confirm", {"exclude": []}).status_code == 200


def test_an_unsure_value_may_be_set_aside_or_corrected(patient):
    rid = _uploaded(patient, "report_edge_cases")
    assert patient.post(f"{LABS}/reports/{rid}/unread-lines", {"all": True}).status_code == 200
    obs = observations(patient, rid)
    unsure = [o for o in obs if o["unsure_fields"]]
    assert unsure
    tsh = next(o for o in unsure if o["effective"]["test_id"] == "tsh")
    fixed = patient.patch(f"{LABS}/reports/{rid}/observations/{tsh['id']}", {"value": "1.85"}).get_json()["observation"]
    assert fixed["unsure_fields"] == [] and fixed["raw"]["value_text"] == tsh["raw"]["value_text"]
    rest = [o["id"] for o in unsure if o["id"] != tsh["id"]]
    assert patient.post(f"{LABS}/reports/{rid}/confirm", {"exclude": []}).status_code == 409
    done = patient.post(f"{LABS}/reports/{rid}/confirm", {"exclude": rest})
    assert done.status_code == 200, done.get_json()


def test_the_same_file_is_counted_once_and_nothing_is_deleted(patient):
    first, _ = confirm_report(patient)
    second = _uploaded(patient)
    verify_unsure(patient, second)
    assert patient.post(f"{LABS}/reports/{second}/confirm", {"exclude": []}).status_code == 200
    reports = {r["id"]: r for r in patient.get(f"{LABS}/reports").get_json()["reports"]}
    assert set(reports) == {first, second}
    assert all(r["same_file"] == {"copies": 2, "counted_report_id": first} for r in reports.values())
    assert patient.get(f"{LABS}/reports/{second}").get_json()["report"]["same_file"]["counted_report_id"] == first
    history = patient.get(f"{LABS}/observations").get_json()["observations"]
    assert len(history) == 12 and {h["report_id"] for h in history if h["counted"]} == {first}
    assert sum(h["counted"] for h in history) == 6
    tests = {t["test_id"]: t for t in patient.get(f"{LABS}/trends").get_json()["tests"]}
    assert tests["hba1c"]["results"] == 2 and tests["hba1c"]["comparable"] == 1
    points = patient.get(f"{LABS}/trends/hba1c").get_json()["points"]
    assert [(p["report_id"], p["plotted"]) for p in sorted(points, key=lambda p: p["report_id"] != first)] == [
        (first, True), (second, False)]


def test_one_file_of_two_people_is_not_one_upload(patient, new_api):
    first, _ = confirm_report(patient)
    other = new_api()
    consented(other)
    theirs, _ = confirm_report(other)
    for client, rid in ((patient, first), (other, theirs)):
        report = client.get(f"{LABS}/reports/{rid}").get_json()["report"]
        assert report["same_file"] is None
        assert all(h["counted"] for h in client.get(f"{LABS}/observations").get_json()["observations"])
    # another person's report: not readable, not checkable, not confirmable
    pending = _uploaded(patient)
    target = observations(patient, pending)[0]
    for resp in (other.get(f"{LABS}/reports/{pending}"), other.get(f"{LABS}/reports/{pending}/pages/1/image"),
                 other.get(f"{LABS}/reports/{pending}/observations"),
                 other.patch(f"{LABS}/reports/{pending}/observations/{target['id']}", {"verified_fields": ["value"]}),
                 other.post(f"{LABS}/reports/{pending}/confirm", {"exclude": []}),
                 other.get(f"{E}/reports/compare?first={first}&second={theirs}")):
        assert resp.status_code == 404


def test_without_consent_nothing_is_listed(api):
    api.register()
    for path in (f"{LABS}/reports", f"{LABS}/observations", f"{LABS}/trends"):
        assert api.get(path).status_code == 403
