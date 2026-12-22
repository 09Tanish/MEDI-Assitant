"""Phase 20B (DQ-13): one data-quality problem checked end to end in every consuming module, through the real
engines rather than the readiness interface alone. Synthetic data only.

Scenario: the same synthetic report is confirmed twice for the same sample date, the second time with fasting glucose
corrected to a different value -> a `conflict` group. Expected per consumer (readiness.OPERATIONS):
  filtering consumers (Vital Score, health risk, programme matching, trend): the conflicting results are excluded with
  reason `conflicting_records`; display consumers (VITA own records, report analytics, programme lab history): the
  results stay visible and are annotated `needs_review`. Nothing is averaged, picked or deleted.
"""
from __future__ import annotations

import pytest

from tests.foundation.conftest import api, app, make_app, new_api  # noqa: F401
from tests.interpretation.conftest import confirm_report
from tests.labs.conftest import consented
from tests.programs.conftest import ENROLL, RECS
from tests.programs.conftest import demo_activate as programs_demo_activate
from tests.risk.conftest import RISKS, recent
from tests.score.conftest import SCORE
from tests.score.conftest import demo_activate as score_demo_activate

LABS = "/api/v1/labs"


@pytest.fixture()
def conflicted(app, api):  # noqa: F811
    consented(api)
    api.grant("personalized_ai")
    programs_demo_activate(app)          # synthetic programmes, policy and synthetic risk rules
    score_demo_activate(app)
    day = recent()
    _, ids1 = confirm_report(api, sample_date=day)
    _, ids2 = confirm_report(api, sample_date=day, corrections={"glucose_fasting": {
        "value": "140", "reason": "synthetic conflicting value"}})
    return api, {ids1["glucose_fasting"], ids2["glucose_fasting"]}, {ids1["hba1c"], ids2["hba1c"]}


def _excluded(dq: dict) -> dict[str, list[str]]:
    return {e["observation_id"]: e["reasons"] for e in dq["excluded"]}


def test_review_queue_shows_one_conflict(conflicted):
    client, glucose, _ = conflicted
    groups = client.get("/api/v1/data-quality/review").get_json()["groups"]
    kinds = sorted((g["kind"], g["test_id"]) for g in groups)
    assert ("conflict", "glucose_fasting") in kinds


def test_health_risk_excludes_conflicting_results(conflicted):
    client, glucose, hba1c = conflicted
    body = client.get(RISKS).get_json()
    ex = _excluded(body["data_quality"])
    assert all("conflicting_records" in ex[g] for g in glucose)
    # the identical, non-conflicting HbA1c results are a duplicate: counted once, the other kept
    assert sum(h in ex for h in hba1c) == 1 and "duplicate_record" in ex[next(h for h in hba1c if h in ex)]


def test_vital_score_excludes_conflicting_results(conflicted):
    client, glucose, _ = conflicted
    body = client.get(SCORE).get_json()
    ex = _excluded(body["data_quality"])
    assert all("conflicting_records" in ex.get(g, []) for g in glucose)


def test_programme_matching_excludes_and_progress_annotates(conflicted):
    client, glucose, _ = conflicted
    recs = client.get(RECS).get_json()
    ex = _excluded(recs["data_quality"])
    assert all("conflicting_records" in ex.get(g, []) for g in glucose)
    eid = client.post(ENROLL, {"program_id": "synthetic-demo-diabetes-prevention", "confirm": True}) \
        .get_json()["enrollment"]["id"]
    hist = client.get(f"{ENROLL}/{eid}/progress").get_json()["lab_history"]
    gl = [o for o in hist if o["test_id"] == "glucose_fasting"]
    assert sorted(o["value"] for o in gl) == ["104", "140"]          # both still shown, exactly as confirmed
    assert {o["data_quality_status"] for o in gl} == {"needs_review"}


def test_trend_excludes_and_report_analytics_annotate(conflicted):
    client, glucose, _ = conflicted
    trend = client.get(f"{LABS}/trends/glucose_fasting").get_json()
    assert trend["plotted_count"] == 0
    assert {p["excluded_reason"] for p in trend["points"]} == {"conflicting_records"}
    reports = client.get(f"{LABS}/reports").get_json()["reports"]
    flagged = set()
    for r in reports:
        flagged |= set(client.get(f"{LABS}/reports/{r['id']}/summary").get_json()["data_quality"]["needs_review"])
    assert glucose <= flagged


def test_vita_own_lab_results_annotate_not_hide(app, conflicted):  # noqa: F811
    client, glucose, _ = conflicted
    from preventvital.health import integration as hi
    uid = client.get("/api/v1/auth/me").get_json()["user"]["id"]
    with app.app_context(), app.extensions["preventvital"].db.session_factory() as s:
        out = hi.own_lab_results(s, uid, test_id="glucose_fasting")
    assert out["status"] == "ok"
    got = {r["observation_id"]: r for r in out["results"]}
    assert glucose <= set(got)
    assert all(got[g]["data_quality_status"] == "needs_review" for g in glucose)
    assert all(len(got[g]["limitations"]) >= 2 for g in glucose)
