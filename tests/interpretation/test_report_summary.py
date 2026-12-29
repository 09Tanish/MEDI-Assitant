"""'Understand your report' summary (Phase 12): counts built only from the existing deterministic comparison.

Synthetic reports only (tools/lab_samples.py). The numbers in these tests are the synthetic report's printed
values and ranges; no clinical threshold is introduced by the summary.
"""
from __future__ import annotations

from preventvital.labs.models import LabObservation
from tests.interpretation.conftest import LABS, confirm_report, consented, sample, upload, verify_unsure


def summary(api, rid):
    resp = api.get(f"{LABS}/reports/{rid}/summary")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def by_test(s):
    return {o["test_id"]: o for o in s["observations"]}


def test_counts_distribution_and_flags(confirmed):
    api, rid, ids = confirmed
    s = summary(api, rid)
    t = s["totals"]
    assert t["observations"] == len(ids) == 6
    assert (t["within"], t["above"], t["below"], t["unavailable"]) == (1, 5, 0, 0)
    assert t["compared"] == 6 and sum(d["count"] for d in s["distribution"]) == 6
    assert s["report"]["lab_name"] == "Sunrise Diagnostics Laboratory" and s["report"]["sample_date"] == "2026-03-12"
    assert s["report"]["status"] == "confirmed" and s["report"]["source"] == "uploaded_report_confirmed_by_user"
    assert len(s["lab_flagged"]) == 5 and s["lab_critical"] == []
    assert len(s["outside_range"]) == 5 and len(s["discussion_points"]) == 5
    obs = by_test(s)
    assert obs["hdl_cholesterol"]["comparison"] == "within" and obs["hdl_cholesterol"]["printed_flag"] is None
    assert obs["glucose_fasting"]["comparison"] == "above" and obs["glucose_fasting"]["value"] == "104"
    assert obs["glucose_fasting"]["reported_range"] == "70 - 100"
    assert "not proof of good health" in s["notice"] and "not a diagnosis" in s["notice"]
    # discussion points are fixed educational templates: no diagnosis, no medication advice
    for d in s["discussion_points"]:
        assert "Ask your doctor" in d["text"]
        for banned in ("diabetes", "dose", "medication", "prescri", "you have"):
            assert banned not in d["text"].lower()


def test_interval_boundaries_inclusive_exclusive_one_and_two_sided(patient):
    rid, _ = confirm_report(patient, corrections={
        "glucose_fasting": {"value": "100"},  # "70 - 100" closed: 100 is inside
        "cholesterol_total": {"value": "200"},  # "< 200" exclusive: 200 is above
        "hdl_cholesterol": {"value": "40"},  # "> 40" exclusive: 40 is below
        "ldl_cholesterol": {"value": "100", "reference_range": "<= 100"},  # inclusive one-sided
        "hba1c": {"value": "4.0"},                                            # lower bound of "4.0 - 5.6"
    })
    obs = by_test(summary(patient, rid))
    assert obs["glucose_fasting"]["comparison"] == "within"
    assert obs["cholesterol_total"]["comparison"] == "above"
    assert obs["hdl_cholesterol"]["comparison"] == "below"
    assert obs["ldl_cholesterol"]["comparison"] == "within"
    assert obs["hba1c"]["comparison"] == "within"
    assert obs["ldl_cholesterol"]["range_used"] == {"low": None, "high": "100", "low_inclusive": True,
                                                    "high_inclusive": True}


def test_censored_missing_and_mismatched_ranges_are_unavailable(patient):
    rid, _ = confirm_report(patient, corrections={
        "glucose_fasting": {"value": "<80"},                                  # straddles 70: cannot be placed
        "hdl_cholesterol": {"value": "<30"},  # censored but entirely below "> 40"
        "cholesterol_total": {"reference_range": "Desirable < 200"},  # context wording: not chosen
        "ldl_cholesterol": {"reference_range": "2.0 - 3.0 mmol/L"},  # different unit: never compared
        "triglycerides": {"reference_range": ""},                             # no printed range
    })
    s = summary(patient, rid)
    obs = by_test(s)
    assert obs["glucose_fasting"]["comparison"] == "unavailable"
    assert obs["glucose_fasting"]["comparison_reason"] == "censored_value_straddles_limit"
    assert obs["hdl_cholesterol"]["comparison"] == "below"
    assert obs["cholesterol_total"]["comparison_reason"] == "reference_range_context_specific"
    assert obs["cholesterol_total"]["reported_range"] == "Desirable < 200"       # full printed text kept
    assert obs["ldl_cholesterol"]["comparison_reason"] == "reference_range_unit_mismatch"
    assert obs["ldl_cholesterol"]["reported_range"] == "2.0 - 3.0 mmol/L"
    assert obs["triglycerides"]["comparison_reason"] == "reference_range_missing"
    assert s["totals"]["unavailable"] == 4 and s["totals"]["compared"] == 2
    reasons = {u["reason"] for u in s["comparison_unavailable"]}
    assert reasons == {"censored_value_straddles_limit", "reference_range_context_specific",
                       "reference_range_unit_mismatch", "reference_range_missing"}
    fields = [m["field"] for m in s["missing_information"]]
    assert fields.count("reference_comparison") == 4
    # missing data is never counted as within or outside the range
    assert s["totals"]["within"] + s["totals"]["above"] + s["totals"]["below"] == 2


def test_corrections_replace_values_and_are_counted_once(patient):
    rid, ids = confirm_report(patient, corrections={"glucose_fasting": {"value": "95"}})
    s = summary(patient, rid)
    assert s["totals"]["observations"] == 6 == len(ids)
    assert [o["value"] for o in s["observations"] if o["test_id"] == "glucose_fasting"] == ["95"]
    assert by_test(s)["glucose_fasting"]["comparison"] == "within"


def test_excluded_rows_are_not_counted(patient):
    rid, _ = confirm_report(patient, exclude=("triglycerides",))
    s = summary(patient, rid)
    assert s["totals"]["observations"] == 5 and "triglycerides" not in by_test(s)


def test_previous_compatible_result_and_arithmetic_change(patient):
    confirm_report(patient, sample_date="2026-01-15")                                         # glucose 104
    confirm_report(patient, sample_date="2026-02-10", corrections={"glucose_fasting": {"value": "<40"}})
    rid, _ = confirm_report(patient, sample_date="2026-05-01", corrections={"glucose_fasting": {"value": "98"}})
    g = by_test(summary(patient, rid))["glucose_fasting"]["previous_compatible"]
    assert g["status"] == "available"
    assert g["previous"]["sample_date"] == "2026-01-15" and g["previous"]["value"] == "104"   # censored skipped
    assert g["change"]["delta"] == "-6" and g["change"]["unit"] == "mg/dL" and g["change"]["assessment"] is None
    assert g["previous"]["reported_range"] == "70 - 100"     # each point keeps its own printed range


def test_first_and_censored_results_have_no_change(patient):
    rid, _ = confirm_report(patient, sample_date="2026-01-15")
    g = by_test(summary(patient, rid))["glucose_fasting"]["previous_compatible"]
    assert g["status"] == "no_previous" and g["change"] is None
    rid2, _ = confirm_report(patient, sample_date="2026-03-01", corrections={"glucose_fasting": {"value": "<40"}})
    g2 = by_test(summary(patient, rid2))["glucose_fasting"]["previous_compatible"]
    assert g2 == {"status": "not_comparable", "reason": "censored_value", "previous": None, "change": None}


def test_missing_sample_date_is_reported(patient):
    data, ext = sample("report_text_basic")
    rid = upload(patient, data, "synthetic" + ext).get_json()["report"]["id"]
    obs = patient.get(f"{LABS}/reports/{rid}/observations").get_json()["observations"]
    verify_unsure(patient, rid)
    assert patient.post(f"{LABS}/reports/{rid}/confirm", {"exclude": []}).status_code == 200
    s = summary(patient, rid)
    assert len(obs) == s["totals"]["observations"]
    if not s["report"]["sample_date"]:
        assert "sample_date" in [m["field"] for m in s["missing_information"]]


def test_lab_critical_flag_is_surfaced_first(confirmed, app):
    api, rid, ids = confirmed
    with app.extensions["preventvital"].db.session_factory() as s:
        row = s.get(LabObservation, ids["glucose_fasting"])
        row.raw = {**row.raw, "flag_text": "HH"}
        s.commit()
    out = summary(api, rid)
    assert out["lab_critical"] == [ids["glucose_fasting"]]
    crit = [d for d in out["discussion_points"] if d["kind"] == "critical"]
    assert len(crit) == 1 and "112" in crit[0]["text"]
    assert by_test(out)["glucose_fasting"]["lab_critical"] is True


def test_unconfirmed_deleted_cross_user_and_anonymous(patient, new_api):
    data, ext = sample("report_text_basic")
    rid = upload(patient, data, "synthetic" + ext).get_json()["report"]["id"]
    resp = patient.get(f"{LABS}/reports/{rid}/summary")
    assert resp.status_code == 409 and resp.get_json()["code"] == "report_not_confirmed"
    rid2, _ = confirm_report(patient)
    other = new_api()
    consented(other, "other-summary@example.test")
    assert other.get(f"{LABS}/reports/{rid2}/summary").status_code == 404
    assert new_api().get(f"{LABS}/reports/{rid2}/summary").status_code == 401
    assert patient.delete(f"{LABS}/reports/{rid2}").status_code in (200, 204)
    assert patient.get(f"{LABS}/reports/{rid2}/summary").status_code == 404


def test_summary_is_deterministic_and_never_calls_a_model(confirmed, monkeypatch):
    api, rid, _ = confirmed
    import preventvital.vita.providers as providers

    def forbidden(*_a, **_k):
        raise AssertionError("no language model may be called")

    for name in dir(providers):
        obj = getattr(providers, name)
        if isinstance(obj, type) and hasattr(obj, "generate"):
            monkeypatch.setattr(obj, "generate", forbidden, raising=False)
    a, b = summary(api, rid), summary(api, rid)
    assert a == b
