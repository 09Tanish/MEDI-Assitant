"""Interpretation, cards and trends through the API: consent, ownership, storage, deletion. Synthetic data only."""
from __future__ import annotations

import pytest
from sqlalchemy import select

from preventvital.interpretation.models import LabInterpretation
from tests.foundation.conftest import Api
from tests.interpretation.conftest import (LABS, SYNTHETIC_BORDERLINE, SYNTHETIC_CRITICAL, confirm_report, consented,
                                           rule, sample, submit_and_approve, upload)
from tests.knowledge.conftest import ingest

CONFIRM_DELETE = {"password": "Correct-Horse-Battery-9", "confirm": "DELETE MY ACCOUNT"}


def _rows(flask_app, **where):
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        q = select(LabInterpretation)
        for k, v in where.items():
            q = q.where(getattr(LabInterpretation, k) == v)
        return s.scalars(q).all()


def test_interpretation_is_stored_and_reproducible(confirmed, app):
    api, _, ids = confirmed
    url = f"{LABS}/observations/{ids['glucose_fasting']}/interpretation"
    first = api.get(url).get_json()
    assert first["result_state"] == "above_reference_range" and first["engine_version"]
    assert first["inputs"]["value"] == "104" and first["range_used"]["high"] == "100"
    assert first["rule_versions"] == [] and first["evidence_chunk_ids"] == []
    assert api.get(url).get_json()["interpretation_id"] == first["interpretation_id"]     # unchanged inputs
    rows = _rows(app, observation_id=ids["glucose_fasting"])
    assert len(rows) == 1 and rows[0].status == "current"
    repro = api.get(f"{LABS}/observations/{ids['glucose_fasting']}/interpretations/"
                    f"{first['interpretation_id']}/reproduce").get_json()
    assert repro["identical"] is True


def test_encrypted_at_rest(confirmed, app):
    api, _, ids = confirmed
    api.get(f"{LABS}/observations/{ids['glucose_fasting']}/interpretation")
    with app.extensions["preventvital"].db.engine.connect() as conn:
        raw = conn.exec_driver_sql("SELECT record FROM lab_interpretations").scalar_one()
    # Phase 18B (controlled fix of an intermittent failure): random ciphertext can contain "104" or spell "glucose"
    # by chance, so assert the stored form instead: only the format marker plus a base64 Fernet token, which
    # decrypts to the record. No plaintext JSON is stored, and the assertion is not weakened.
    import re

    from preventvital.core import crypto
    assert re.fullmatch(r"pv1:[A-Za-z0-9_\-]+=*", raw), "record is not stored as a single ciphertext token"
    assert "{" not in raw and "104" in crypto.get_keyring().decrypt(raw)


def test_new_approved_rule_supersedes_and_keeps_history(confirmed, app, new_api):
    api, _, ids = confirmed
    oid = ids["glucose_fasting"]
    before = api.get(f"{LABS}/observations/{oid}/interpretation").get_json()
    submit_and_approve(app, new_api, rule(SYNTHETIC_CRITICAL))                 # synthetic: >= 103 (dev only)
    after = api.get(f"{LABS}/observations/{oid}/interpretation").get_json()
    assert after["result_state"] == "critical" and after["basis"] == "approved_clinical_rule"
    assert after["rule_versions"][0]["rule_id"] == SYNTHETIC_CRITICAL["rule_id"]
    hist = api.get(f"{LABS}/observations/{oid}/interpretations").get_json()["interpretations"]
    assert [h["status"] for h in hist] == ["current", "superseded"]
    assert hist[1]["interpretation_id"] == before["interpretation_id"]
    old = api.get(f"{LABS}/observations/{oid}/interpretations/{before['interpretation_id']}/reproduce")
    assert old.get_json()["identical"] is True                                  # old result still reproducible


def test_borderline_rule_uses_profile_age(confirmed, app, new_api):
    api, _, ids = confirmed
    submit_and_approve(app, new_api, rule(SYNTHETIC_BORDERLINE))
    url = f"{LABS}/observations/{ids['hba1c']}/interpretation"
    no_age = api.get(url).get_json()
    assert no_age["result_state"] == "above_reference_range"
    assert "rule_population_unknown" in [lim["code"] for lim in no_age["limitations"]]
    assert api.put("/api/v1/me/profile", {"age": 40}).status_code == 200
    with_age = api.get(url).get_json()
    assert with_age["result_state"] == "borderline" and with_age["population_used"]["age_years"] == 40


def test_unconfirmed_observations_are_refused(patient):
    data, ext = sample("report_text_basic")
    rid = upload(patient, data, "synthetic" + ext).get_json()["report"]["id"]
    oid = patient.get(f"{LABS}/reports/{rid}/observations").get_json()["observations"][0]["id"]
    resp = patient.get(f"{LABS}/observations/{oid}/interpretation")
    assert resp.status_code == 409 and resp.get_json()["code"] == "observation_not_confirmed"
    assert patient.get(f"{LABS}/observations/{oid}/card").status_code == 409
    assert patient.get(f"{LABS}/reports/{rid}/cards").get_json()["code"] == "report_not_confirmed"


def test_excluded_observation_is_not_interpreted(patient):
    _, ids = confirm_report(patient, exclude=("triglycerides",))
    resp = patient.get(f"{LABS}/observations/{ids['triglycerides']}/interpretation")
    assert resp.status_code == 409


def test_cross_user_access_is_denied(confirmed, new_api, app):
    api, rid, ids = confirmed
    other = new_api()
    consented(other, "other@example.test")
    oid = ids["glucose_fasting"]
    for path in (f"/observations/{oid}/interpretation", f"/observations/{oid}/card",
                 f"/observations/{oid}/interpretations", f"/reports/{rid}/cards"):
        assert other.get(LABS + path).status_code == 404
    assert other.get(f"{LABS}/trends/glucose_fasting").get_json()["points"] == []
    assert other.get(f"{LABS}/trends").get_json()["tests"] == []
    assert _rows(app, user_id=other.get("/api/v1/auth/me").get_json()["user"]["id"]) == []


def test_requires_login_and_consent(app, api, new_api):
    assert new_api().get(f"{LABS}/trends").status_code == 401
    api.register("noconsent@example.test")
    resp = api.get(f"{LABS}/trends")
    assert resp.status_code == 403 and resp.get_json()["code"] == "consent_required"


def test_unknown_test_id(confirmed):
    api, _, _ = confirmed
    assert api.get(f"{LABS}/trends/not_a_test").status_code == 404


def test_report_cards_and_unavailable_education(confirmed):
    api, rid, ids = confirmed
    cards = api.get(f"{LABS}/reports/{rid}/cards").get_json()["cards"]
    assert len(cards) == len(ids)
    for c in cards:
        for key in ("test", "confirmed_value", "unit", "reported_range", "printed_flag", "deterministic_comparison",
                    "education", "history", "limitations", "clinical_review_status", "critical_screening"):
            assert key in c
        assert c["education"]["status"] == "unavailable"
        assert "Your verified result is shown" in c["education"]["message"]
        assert c["critical_screening"]["status"] == "clinical_configuration_unavailable"
        assert c["clinical_review_status"]["rules"] == "no approved clinical rules exist for this test"


SYNTHETIC_GLUCOSE_DOC = """---
title: Fasting plasma glucose test explainer (synthetic test document)
organization: Synthetic Test Organisation
license: Synthetic test content (CC0)
source_url: https://example.test/glucose
category: synthetic_tests
---
# What the fasting plasma glucose test measures
The fasting plasma glucose test measures the amount of glucose in the liquid part of blood after a period without food.
This synthetic explainer exists only for software tests and contains no clinical thresholds.
"""


@pytest.fixture()
def kpatient(make_app, tmp_path):
    flask_app = make_app(KNOWLEDGE_DIR=str(tmp_path / "kindex"))
    client = Api(flask_app)
    consented(client)
    return flask_app, client


def test_card_cites_approved_evidence_only(kpatient):
    flask_app, api = kpatient
    _, ids = confirm_report(api)
    oid = ids["glucose_fasting"]
    key = ingest(flask_app, SYNTHETIC_GLUCOSE_DOC, "glucose.md")                 # pending review
    assert api.get(f"{LABS}/observations/{oid}/card").get_json()["education"]["status"] == "unavailable"
    from preventvital.knowledge.service import get_service
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        get_service(flask_app).review(s, key, "approved", reviewer_user_id="synthetic-reviewer",
                                      reviewer_name="Synthetic Reviewer")
        s.commit()
    card = api.get(f"{LABS}/observations/{oid}/card").get_json()
    edu = card["education"]
    assert edu["status"] == "available" and edu["evidence_review_status"] == "reviewer_approved"
    assert edu["citations"] and all(c["review_status"] == "approved" for c in edu["citations"])
    assert edu["citations"][0]["doc_key"] == key
    assert "104" not in edu["query_basis"]
    stored = api.get(f"{LABS}/observations/{oid}/interpretation").get_json()
    assert stored["evidence_chunk_ids"] == [c["chunk_id"] for c in edu["citations"]]


def test_card_never_shows_evidence_about_another_test(kpatient):
    """Regression from the PR 4 browser demo: the triglycerides card showed the glucose explainer."""
    flask_app, api = kpatient
    _, ids = confirm_report(api)
    key = ingest(flask_app, SYNTHETIC_GLUCOSE_DOC, "glucose.md")
    from preventvital.knowledge.service import get_service
    with flask_app.extensions["preventvital"].db.session_factory() as s:
        get_service(flask_app).review(s, key, "approved", reviewer_user_id="synthetic-reviewer",
                                      reviewer_name="Synthetic Reviewer")
        s.commit()
    for test_id in ("triglycerides", "hba1c", "hdl_cholesterol", "ldl_cholesterol", "cholesterol_total"):
        edu = api.get(f"{LABS}/observations/{ids[test_id]}/card").get_json()["education"]
        assert edu["status"] == "unavailable", (test_id, edu.get("citations"))
    assert api.get(f"{LABS}/observations/{ids['glucose_fasting']}/card").get_json()["education"]["status"] == \
        "available"


def test_production_never_uses_unreviewed_evidence(kpatient, monkeypatch):
    flask_app, api = kpatient
    _, ids = confirm_report(api)
    ingest(flask_app, SYNTHETIC_GLUCOSE_DOC, "glucose.md")
    from preventvital.knowledge.service import get_service
    monkeypatch.setitem(get_service(flask_app).cfg, "KNOWLEDGE_ALLOW_UNREVIEWED", True)
    monkeypatch.setitem(get_service(flask_app).cfg, "ENV_NAME", "production")
    path = f"{LABS}/observations/{ids['glucose_fasting']}/card"
    assert api.get(path).get_json()["code"] == "capability_not_released"
    from tests.assurance.helpers import pass_all_gates
    pass_all_gates(flask_app, "lab_interpretation_rules")       # SYNTHETIC: behind the outer lock the text stays withheld as well
    edu = api.get(path).get_json()["education"]
    assert edu["status"] == "unavailable"


def test_knowledge_failure_does_not_break_cards(confirmed, monkeypatch):
    api, _, ids = confirmed
    from preventvital.knowledge import answer

    def boom(*_a, **_k):
        raise RuntimeError("index down")
    monkeypatch.setattr(answer, "ask", boom)
    card = api.get(f"{LABS}/observations/{ids['glucose_fasting']}/card")
    assert card.status_code == 200
    assert card.get_json()["education"]["reason"] == "knowledge_unavailable"
    assert card.get_json()["confirmed_value"] == "104"


def test_trends_chronological_units_and_censoring(patient):
    confirm_report(patient, sample_date="2026-05-01", corrections={"glucose_fasting": {"value": "98"}})
    confirm_report(patient, sample_date="2026-01-15")                            # value 104 (as printed)
    confirm_report(patient, sample_date="2026-03-10",
                   corrections={"glucose_fasting": {"value": "5.5", "unit": "mmol/L",
                                                    "reference_range": "3.9 - 5.5"}})
    confirm_report(patient, sample_date="2026-07-01", corrections={"glucose_fasting": {"value": "<40"}})
    t = patient.get(f"{LABS}/trends/glucose_fasting").get_json()
    assert [p["sample_date"] for p in t["points"]] == ["2026-01-15", "2026-03-10", "2026-05-01", "2026-07-01"]
    assert t["plot_unit"] == "mg/dL" and t["order"] == "oldest_first"
    p = {pt["sample_date"]: pt for pt in t["points"]}
    assert p["2026-01-15"]["plot_value"] == "104" and p["2026-01-15"]["change_from_previous"] is None
    mmol = p["2026-03-10"]
    assert mmol["value_as_reported"] == "5.5" and mmol["unit_as_reported"] == "mmol/L"
    # Phase 20 (DQ-09): the catalogue's mg/dL <-> mmol/L factor is unverified, so this point is never plotted
    # (before Phase 20 it could be plotted after that conversion).
    assert mmol["plotted"] is False and mmol["excluded_reason"] == "unit_conversion_not_verified"
    assert p["2026-07-01"]["plotted"] is False and p["2026-07-01"]["excluded_reason"] == "censored_value"
    change = p["2026-05-01"]["change_from_previous"]
    assert change["assessment"] is None and change["unit"] == "mg/dL"
    assert t["trend_assessment"] is None and t["trend_assessment_status"] == "clinical_configuration_unavailable"
    assert "not an assessment of improvement or worsening" in t["notice"]
    overview = patient.get(f"{LABS}/trends").get_json()["tests"]
    # UX-04: the mmol/L result and the "<40" one are not comparable points
    assert {"test_id": "glucose_fasting", "test_name": "Fasting plasma glucose", "results": 4, "comparable": 2} in overview


def test_report_deletion_removes_interpretations(confirmed, app):
    api, rid, ids = confirmed
    api.get(f"{LABS}/reports/{rid}/cards")
    assert len(_rows(app)) == len(ids)
    assert api.delete(f"{LABS}/reports/{rid}").status_code in (200, 204)
    assert _rows(app) == []
    assert api.get(f"{LABS}/observations/{ids['glucose_fasting']}/interpretation").status_code == 404


@pytest.mark.parametrize("purpose", ["lab_report_processing", "health_data_storage"])
def test_consent_withdrawal_erases_interpretations(confirmed, app, purpose):
    api, rid, ids = confirmed
    api.get(f"{LABS}/reports/{rid}/cards")
    assert _rows(app)
    assert api.post(f"/api/v1/me/consents/{purpose}/withdraw", {}).status_code == 200
    assert _rows(app) == []
    assert api.get(f"{LABS}/trends").status_code == 403


def test_account_erasure_erases_interpretations(confirmed, app):
    api, rid, _ = confirmed
    api.get(f"{LABS}/reports/{rid}/cards")
    assert _rows(app)
    from tests.foundation.conftest import PASSWORD
    resp = api.post("/api/v1/me/deletion-requests", {**CONFIRM_DELETE, "password": PASSWORD})
    assert resp.status_code == 202
    assert _rows(app) == []


def test_interpretation_never_calls_a_language_model(confirmed, monkeypatch):
    api, rid, _ = confirmed
    from preventvital.knowledge import llm

    def forbidden(*_a, **_k):
        raise AssertionError("an LLM was called")
    for name in dir(llm):
        cls = getattr(llm, name)
        if isinstance(cls, type) and hasattr(cls, "generate") and name != "NoLLM":
            monkeypatch.setattr(cls, "generate", forbidden)
    assert api.get(f"{LABS}/reports/{rid}/cards").status_code == 200


def test_content_is_not_logged(confirmed, caplog):
    api, rid, _ = confirmed
    with caplog.at_level("DEBUG"):
        api.get(f"{LABS}/reports/{rid}/cards")
    assert "104" not in caplog.text and "70 - 100" not in caplog.text


@pytest.mark.parametrize("value,unit,printed,state,edges", [
    ("129.9", "mg/dL", "< 130", "within_reference_range", (None, "130", True, False)),
    ("130", "mg/dL", "< 130", "above_reference_range", (None, "130", True, False)),
    ("130", "mg/dL", "<= 130", "within_reference_range", (None, "130", True, True)),
    ("130.1", "mg/dL", "<= 130", "above_reference_range", (None, "130", True, True)),
    ("40", "mg/dL", "> 40", "below_reference_range", ("40", None, False, True)),
    ("40", "mg/dL", ">= 40", "within_reference_range", ("40", None, True, True)),
    ("70", "mg/dL", "70 - 100", "within_reference_range", ("70", "100", True, True)),
    ("100", "mg/dL", "70 - 100", "within_reference_range", ("70", "100", True, True)),
    ("69.9", "mg/dL", "70 - 100", "below_reference_range", ("70", "100", True, True)),
])
def test_trend_point_places_the_value_like_the_card(value, unit, printed, state, edges):
    """PO-01: the chart's band and table use the comparison of the report card, limit by limit."""
    from preventvital.interpretation import engine
    from preventvital.interpretation.service import _plotted_range
    out = _plotted_range({"value_as_reported": value, "unit_as_reported": unit, "comparator": None, "reported_range": printed, "transformation": None})
    card = engine.reference_comparison({"value": value, "unit": unit, "comparator": None, "reference_range_text": printed})
    assert out["range_comparison"] == state == card["state"]
    u = out["range_used"]
    assert (u["low"], u["high"], u["low_inclusive"], u["high_inclusive"]) == edges and u == card["range_used"]
    assert out["range_in_other_unit"] is False


def test_trend_point_never_hands_out_limits_in_another_unit():
    """PO-01: a converted value keeps its comparison; the limits in the old unit are not offered for drawing."""
    from preventvital.interpretation.service import _plotted_range
    p = {"value_as_reported": "135", "unit_as_reported": "g/L", "comparator": None, "reported_range": "120 - 160"}
    out = _plotted_range({**p, "transformation": {"from": "g/L", "to": "g/dL"}})
    assert out == {"range_comparison": "within_reference_range", "range_used": None, "range_in_other_unit": True}
    for printed in (None, "Male: 120 - 160", "negative"):
        none = _plotted_range({**p, "reported_range": printed, "transformation": None})
        assert none["range_used"] is None and none["range_in_other_unit"] is False


def test_trend_api_gives_each_report_its_own_range(patient):
    confirm_report(patient)
    t = patient.get(f"{LABS}/trends/glucose_fasting").get_json()
    assert t["points"][0]["range_used"]["high"] == "100" and t["points"][0]["range_comparison"] == "above_reference_range"
