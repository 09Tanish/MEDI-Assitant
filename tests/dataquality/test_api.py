"""Phase 20 end-to-end tests: duplicates, conflicts, review, amendments, readiness, isolation, consent, deletion,
audit content. Every report is synthetic (tools/lab_samples.py); no real patient data."""
from __future__ import annotations

import json
import logging

import pytest
from sqlalchemy import select

from tests.encrypted_storage import decrypt_all
from tests.foundation.conftest import api, app, make_app, new_api  # noqa: F401
from tests.interpretation.conftest import by_test, confirm_report
from tests.labs.conftest import consented

DQ = "/api/v1/data-quality"
LABS = "/api/v1/labs"


@pytest.fixture()
def patient(api):  # noqa: F811
    consented(api)
    return api


def _groups(client):
    resp = client.get(f"{DQ}/review")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["groups"]


def _session(app):  # noqa: F811
    return app.extensions["preventvital"].db.session_factory()


def _user_id(client) -> str:
    return client.get("/api/v1/auth/me").get_json()["user"]["id"]


# ---------------------------------------------------------------------------------------- duplicates (DQ-06)
def test_same_file_uploaded_twice_is_a_duplicate_upload_counted_once(patient):
    rid1, ids1 = confirm_report(patient)
    rid2, ids2 = confirm_report(patient)
    groups = _groups(patient)
    kinds = {g["kind"] for g in groups}
    assert kinds == {"duplicate_upload"}
    g = next(g for g in groups if g["test_id"] == "glucose_fasting")
    assert sorted(o["observation_id"] for o in g["observations"]) == sorted(
        [ids1["glucose_fasting"], ids2["glucose_fasting"]])
    used = [o for o in g["observations"] if o["used_in_calculations"]]
    assert len(used) == 1 and g["review_status"] == "needs_review"
    # nothing deleted: both reports and both results still exist
    for rid in (rid1, rid2):
        assert patient.get(f"{LABS}/reports/{rid}").status_code == 200
    trend = patient.get(f"{LABS}/trends/glucose_fasting").get_json()
    assert trend["plotted_count"] == 1
    assert [p["excluded_reason"] for p in trend["points"] if not p["plotted"]] == ["duplicate_record"]
    s = patient.get(f"{DQ}/summary").get_json()["laboratory"]
    assert s["duplicate_groups"] == len(groups) and s["conflict_groups"] == 0 and s["reports"] == 2


def test_results_on_different_dates_are_legitimate_repeats_not_duplicates(patient):
    confirm_report(patient, sample_date="2026-03-12")
    confirm_report(patient, sample_date="2026-06-12")
    assert _groups(patient) == []
    trend = patient.get(f"{LABS}/trends/glucose_fasting").get_json()
    assert trend["plotted_count"] == 2
    assert trend["points"][1]["change_from_previous"]["assessment"] is None   # never "improved"/"worse"


def test_distinct_measurements_decision_restores_both(patient):
    confirm_report(patient)
    confirm_report(patient)
    g = next(g for g in _groups(patient) if g["test_id"] == "hba1c")
    resp = patient.post(f"{DQ}/review/{g['group_id']}/decision", {"decision": "distinct_measurements",
                                                                  "reason": "Two separate tests that day"})
    assert resp.status_code == 201, resp.get_json()
    g2 = next(x for x in _groups(patient) if x["group_id"] == g["group_id"])
    assert g2["review_status"] == "resolved" and all(o["used_in_calculations"] for o in g2["observations"])
    # reopening appends a decision; history is not rewritten
    assert patient.post(f"{DQ}/review/{g['group_id']}/decision", {"decision": "reopened"}).status_code == 201
    g3 = next(x for x in _groups(patient) if x["group_id"] == g["group_id"])
    assert g3["review_status"] == "needs_review"


def test_review_decision_validation(patient):
    confirm_report(patient)
    confirm_report(patient)
    g = _groups(patient)[0]
    url = f"{DQ}/review/{g['group_id']}/decision"
    assert patient.post(url, {"decision": "conflict_kept_with_exclusion"}).status_code == 400
    assert patient.post(url, {"decision": "confirmed_duplicate"}).status_code == 400        # which one to keep?
    assert patient.post(url, {"decision": "confirmed_duplicate", "kept_observation_id": "x" * 32}).status_code \
        == 400
    keep = g["observations"][1]["observation_id"]
    assert patient.post(url, {"decision": "confirmed_duplicate", "kept_observation_id": keep}).status_code == 201
    g2 = next(x for x in _groups(patient) if x["group_id"] == g["group_id"])
    assert [o["observation_id"] for o in g2["observations"] if o["used_in_calculations"]] == [keep]
    assert patient.post(f"{DQ}/review/{'0' * 64}/decision", {"decision": "reopened"}).status_code == 404


# ---------------------------------------------------------------------------------------- conflicts (DQ-07)
def _conflict(patient):
    confirm_report(patient)
    _rid2, ids2 = confirm_report(patient, name="report_text_basic", corrections={"glucose_fasting": {
        "value": "140", "reason": "synthetic conflicting value"}})
    return ids2


def test_conflicting_values_for_the_same_event_are_excluded_until_reviewed(patient):
    _conflict(patient)
    groups = _groups(patient)
    conflict = [g for g in groups if g["kind"] == "conflict"]
    assert len(conflict) == 1 and conflict[0]["test_id"] == "glucose_fasting"
    assert conflict[0]["reasons"] == ["value_differs"]
    assert not any(o["used_in_calculations"] for o in conflict[0]["observations"])   # no averaging, no picking
    trend = patient.get(f"{LABS}/trends/glucose_fasting").get_json()
    assert trend["plotted_count"] == 0
    assert {p["excluded_reason"] for p in trend["points"]} == {"conflicting_records"}
    # both values remain visible exactly as confirmed
    assert sorted(o["value"] for o in conflict[0]["observations"]) == ["104", "140"]
    keep = next(o["observation_id"] for o in conflict[0]["observations"] if o["value"] == "104")
    resp = patient.post(f"{DQ}/review/{conflict[0]['group_id']}/decision",
                        {"decision": "conflict_kept_with_exclusion", "kept_observation_id": keep,
                         "reason": "Second upload was mistyped"})
    assert resp.status_code == 201
    trend = patient.get(f"{LABS}/trends/glucose_fasting").get_json()
    assert trend["plotted_count"] == 1 and trend["points"][0]["value_as_reported"] == "104"


# ---------------------------------------------------------------------------------------- amendments (DQ-11)
def test_amending_a_confirmed_result_keeps_every_version_and_supersedes_derived_outputs(patient, app):  # noqa: F811
    rid, ids = confirm_report(patient)
    oid = ids["glucose_fasting"]
    interp = patient.get(f"{LABS}/observations/{oid}/interpretation").get_json()
    url = f"{DQ}/observations/{oid}/amendments"
    assert patient.post(url, {"value": "105", "expected_version": 0}).status_code == 400          # reason required
    assert patient.post(url, {"value": "105", "reason": "typo"}).status_code == 400              # version required
    assert patient.post(url, {"value": "105", "reason": "typo", "expected_version": 3}).status_code == 409
    assert patient.post(url, {"colour": "x", "reason": "r", "expected_version": 0}).status_code == 400
    resp = patient.post(url, {"value": "105", "reason": "Transcription typo", "expected_version": 0})
    assert resp.status_code == 201, resp.get_json()
    assert resp.get_json()["version"] == 1 and resp.get_json()["invalidated"]["lab_interpretations"] == 1
    # a stale client (still on version 0) cannot overwrite the newer correction
    stale = patient.post(url, {"value": "106", "reason": "stale tab", "expected_version": 0})
    assert stale.status_code == 409 and stale.get_json()["current_version"] == 1
    hist = patient.get(f"{DQ}/observations/{oid}/history").get_json()
    assert hist["original"]["value"] == "104"            # the raw extraction is untouched
    assert hist["current"]["value"] == "105"
    assert hist["amendments"][0]["changes"]["value"] == {"from": "104", "to": "105"}
    assert hist["amendments"][0]["reason"] == "Transcription typo"
    assert "patient_corrected" in hist["provenance"]["sources"] and hist["provenance"]["clinically_verified"] is False
    new = patient.get(f"{LABS}/observations/{oid}/interpretation").get_json()
    assert new["interpretation_id"] != interp["interpretation_id"] and new["inputs"]["value"] == "105"
    versions = patient.get(f"{LABS}/observations/{oid}/interpretations").get_json()
    rows = versions if isinstance(versions, list) else versions.get("interpretations", versions.get("versions"))
    assert {r["status"] for r in rows} == {"current", "superseded"}
    # the stored amendment keeps the before/after snapshots, encrypted at rest
    from preventvital.dataquality.models import LabAmendment
    with _session(app) as s:
        a = s.scalar(select(LabAmendment).where(LabAmendment.observation_id == oid))
        assert a.record["before"]["value"] == "104" and a.record["after"]["value"] == "105"
        raw = s.connection().exec_driver_sql("SELECT record, reason FROM lab_amendments").fetchone()
        record, reason = decrypt_all(raw)
        assert "104" in record and "Transcription" in reason


def test_amendment_refuses_unsupported_unit_unknown_test_future_date_and_unconfirmed(patient):
    rid, ids = confirm_report(patient)
    url = f"{DQ}/observations/{ids['glucose_fasting']}/amendments"
    assert patient.post(url, {"unit": "bananas", "reason": "r", "expected_version": 0}).get_json()[
        "code"] == "unsupported_unit"
    assert patient.post(url, {"test_id": "made_up", "reason": "r", "expected_version": 0}).status_code == 400
    assert patient.post(url, {"sample_date": "2999-01-01", "reason": "r", "expected_version": 0}).status_code == 400
    assert patient.post(url, {"value": "abc", "reason": "r", "expected_version": 0}).status_code == 409
    from tests.labs.conftest import sample, upload
    data, ext = sample("report_text_basic")
    rid2 = upload(patient, data, "synthetic" + ext).get_json()["report"]["id"]
    pending = by_test(patient, rid2)["glucose_fasting"]["id"]
    assert patient.post(f"{DQ}/observations/{pending}/amendments",
                        {"value": "1", "reason": "r", "expected_version": 0}).status_code == 409


def test_concurrent_amendments_cannot_both_win(patient, app):  # noqa: F811
    """Two sessions read version 0 and both try to write version 1: the unique (observation, sequence) constraint
    lets exactly one commit."""
    from preventvital.core.errors import ApiError
    from preventvital.dataquality import service
    _rid, ids = confirm_report(patient)
    oid, uid = ids["glucose_fasting"], _user_id(patient)
    with app.test_request_context():
        s1, s2 = _session(app), _session(app)
        try:
            service.amend(s1, uid, oid, {"value": "105", "reason": "first", "expected_version": 0})
            s1.commit()
            with pytest.raises(ApiError) as err:
                service.amend(s2, uid, oid, {"value": "107", "reason": "second", "expected_version": 0})
            assert err.value.status == 409
        finally:
            s1.close()
            s2.close()
    assert patient.get(f"{DQ}/observations/{oid}/history").get_json()["current"]["value"] == "105"


# ---------------------------------------------------------------------------------------- isolation and consent
def test_another_users_records_and_groups_read_as_not_found(patient, new_api):  # noqa: F811
    _rid, ids = confirm_report(patient)
    confirm_report(patient)
    group = _groups(patient)[0]["group_id"]
    other = new_api()
    consented(other)
    oid = ids["glucose_fasting"]
    assert other.get(f"{DQ}/observations/{oid}/history").status_code == 404
    assert other.post(f"{DQ}/observations/{oid}/amendments",
                      {"value": "1", "reason": "x", "expected_version": 0}).status_code == 404
    assert other.post(f"{DQ}/review/{group}/decision", {"decision": "reopened"}).status_code == 404
    assert other.get(f"{DQ}/review").get_json()["groups"] == []
    assert other.get(f"{DQ}/summary").get_json()["laboratory"]["total_observations"] == 0


def test_anonymous_users_are_refused(app):  # noqa: F811
    from tests.foundation.conftest import Api
    anon = Api(app)
    for path in ("/summary", "/review", "/units", "/observations"):
        assert anon.get(DQ + path).status_code == 401


def test_without_consent_the_dashboard_says_not_authorized_not_empty(api):  # noqa: F811
    api.register()
    out = api.get(f"{DQ}/summary").get_json()
    assert out["laboratory"]["status"] == "not_authorized" and out["vitals"]["status"] == "not_authorized"
    assert api.get(f"{DQ}/review").status_code == 403


def test_withdrawing_consent_and_deleting_reports_erase_dq_records(patient, app):  # noqa: F811
    from preventvital.dataquality.models import DataQualityDecision, DataQualityReviewItem, LabAmendment
    rid1, ids1 = confirm_report(patient)
    rid2, _ = confirm_report(patient)
    g = _groups(patient)[0]
    assert patient.post(f"{DQ}/review/{g['group_id']}/decision", {"decision": "distinct_measurements"}
                        ).status_code == 201
    assert patient.post(f"{DQ}/observations/{ids1['hba1c']}/amendments",
                        {"value": "6.2", "reason": "typo", "expected_version": 0}).status_code == 201
    assert patient.delete(f"{LABS}/reports/{rid1}").status_code in (200, 204)
    with _session(app) as s:
        assert s.scalars(select(LabAmendment)).all() == []
        assert s.scalars(select(DataQualityReviewItem)).all() == []   # every item mentioned the deleted report
    confirm_report(patient)
    g = _groups(patient)[0]
    assert patient.post(f"{DQ}/review/{g['group_id']}/decision", {"decision": "distinct_measurements"}
                        ).status_code == 201
    assert patient.post("/api/v1/me/consents/lab_report_processing/withdraw", {}).status_code == 200
    with _session(app) as s:
        for model in (LabAmendment, DataQualityReviewItem, DataQualityDecision):
            assert s.scalars(select(model)).all() == []


# ---------------------------------------------------------------------------------------- readiness (DQ-13)
def test_readiness_filters_but_never_suppresses_critical_notices(patient, app):  # noqa: F811
    from preventvital.dataquality import readiness
    from preventvital.labs import service as labs
    from preventvital.risk import service as risk
    _conflict(patient)
    uid = _user_id(patient)
    with app.test_request_context(), _session(app) as s:
        rows = labs.confirmed_history(s, uid)
        kept, rep = readiness.filter_rows(s, uid, rows, "health_risk")
        excluded = {e["observation_id"]: e["reasons"] for e in rep["excluded"]}
        glucose = [r["observation_id"] for r in rows if r["test_id"] == "glucose_fasting"]
        assert all(excluded[g] == ["conflicting_records"] for g in glucose)
        assert rep["considered"] == len(rows) == len(kept) + len(excluded)
        # display-only consumers are annotated, not filtered
        _, rep2 = readiness.filter_rows(s, uid, rows, "lab_interpretation")
        assert rep2["eligible"] == len(rows)
        # critical notices are computed over ALL confirmed inputs (unfiltered) by design
        inputs = risk.observation_inputs(s, app.extensions["preventvital"].cfg, uid, None,
                                         {"age_years": None, "sex": None, "pregnancy": None})
        assert {i["observation_id"] for i in inputs} >= set(glucose)


def test_unverified_analyte_conversion_is_not_relied_on(patient, app):  # noqa: F811
    from preventvital.dataquality import readiness
    rid, ids = confirm_report(patient, corrections={"glucose_fasting": {"value": "5.8", "unit": "mmol/L"}})
    uid = _user_id(patient)
    with app.test_request_context(), _session(app) as s:
        from preventvital.labs import service as labs
        rows = [r for r in labs.confirmed_history(s, uid) if r["test_id"] == "glucose_fasting"]
        _kept, rep = readiness.filter_rows(s, uid, rows, "vital_score")
        assert rep["excluded"][0]["reasons"] == ["unverified_unit_conversion"]
    # and the trend never plots it after a catalogue (unverified) conversion
    confirm_report(patient, sample_date="2026-06-01")
    trend = patient.get(f"{LABS}/trends/glucose_fasting").get_json()
    mmol = next(p for p in trend["points"] if p["unit_as_reported"] == "mmol/L")
    assert mmol["plotted"] is False and mmol["excluded_reason"] == "unit_conversion_not_verified"


# ---------------------------------------------------------------------------------------- privacy of logs and audit
def test_no_health_values_in_audit_events_or_logs(patient, app, caplog):  # noqa: F811
    caplog.set_level(logging.DEBUG)
    _rid, ids = confirm_report(patient)
    confirm_report(patient)
    oid = ids["glucose_fasting"]
    patient.post(f"{DQ}/observations/{oid}/amendments", {"value": "777.77", "reason": "SECRETREASON",
                                                         "expected_version": 0})
    g = _groups(patient)[0]
    patient.post(f"{DQ}/review/{g['group_id']}/decision", {"decision": "distinct_measurements",
                                                           "reason": "SECRETREASON2"})
    patient.get(f"{DQ}/summary")
    from preventvital.models import AuditEvent
    with _session(app) as s:
        events = s.scalars(select(AuditEvent).where(AuditEvent.action.like("dq.%"))).all()
        dumped = json.dumps([[e.action, e.details] for e in events])
    assert {"dq.observation.amend", "dq.review.decide", "dq.summary.view"} <= {e[0] for e in json.loads(dumped)}
    for secret in ("777.77", "SECRETREASON", "104", "mg/dL"):
        assert secret not in dumped
        assert secret not in caplog.text


def test_errors_do_not_reveal_values_or_other_records(patient):
    _rid, ids = confirm_report(patient)
    resp = patient.post(f"{DQ}/observations/{ids['glucose_fasting']}/amendments",
                        {"value": "abc", "reason": "r", "expected_version": 0})
    body = json.dumps(resp.get_json())
    assert "104" not in body and "abc" not in body
    assert patient.get(f"{DQ}/observations/{'z' * 32}/history").get_json()["code"] == "not_found"


def test_unit_registry_endpoint_contains_no_personal_data(patient):
    out = patient.get(f"{DQ}/units").get_json()
    assert out["ucum_source"]["ucum_version"] == "2.3" and "mg/dL" in out["units"]


def test_terminology_endpoint_and_observation_identity_show_unverified_loinc(patient):
    _rid, ids = confirm_report(patient)
    body = patient.get(f"{DQ}/terminology").get_json()
    assert body["counts"]["verified_exact"] == 0 and body["loinc_release_checked"].startswith("LOINC 2.83")
    obs = patient.get(f"{DQ}/observations").get_json()["observations"]
    cats = {o["test_id"]: o["loinc_mapping_category"] for o in obs}
    assert cats.get("ldl_cholesterol") == "method_specific"
    assert set(cats.values()) <= {"candidate", "method_specific", "unmapped"}


def test_report_statistics_annotate_duplicates_without_changing_counts(patient):
    rid1, _ = confirm_report(patient)
    before = patient.get(f"{LABS}/reports/{rid1}/summary").get_json()
    assert before["data_quality"]["needs_review"] == []
    rid2, _ = confirm_report(patient)
    after1 = patient.get(f"{LABS}/reports/{rid1}/summary").get_json()
    after2 = patient.get(f"{LABS}/reports/{rid2}/summary").get_json()
    assert after1["totals"] == before["totals"] == after2["totals"]          # counts unchanged, nothing removed
    flagged = set(after1["data_quality"]["needs_review"]) | set(after2["data_quality"]["needs_review"])
    assert flagged                                                            # the duplicate is visible
    assert all(o["data_quality"]["status"] in ("needs_review", "no_issue_detected")
               for o in after2["observations"])
