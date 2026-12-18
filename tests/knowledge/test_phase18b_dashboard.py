"""Phase 18B evidence-intelligence dashboard API (§6): roles, denominators, filters, provenance, no question text."""

from __future__ import annotations

import json

from preventvital.knowledge import unanswered
from tests.interpretation.conftest import staff

URL = "/api/v1/admin/knowledge/evidence-intelligence"


def test_dashboard_is_restricted(app, new_api):
    anon = new_api()
    assert anon.get(URL).status_code in (401, 403)
    patient = new_api()
    patient.register("dash.patient@example.test")
    assert patient.get(URL).status_code == 403


def test_dashboard_reports_denominators_filters_and_no_question_text(app, new_api):
    adm = staff(app, new_api, "admin", "dash.adm@example.test")
    unanswered.COUNTERS.record({"category": "missing_evidence", "confidence": "candidate"}, source="real")
    body = adm.get(URL).get_json()
    src = body["sources"]
    assert src["denominator"] >= src["matching_filters"] > 0
    assert sum(src["by_source_type"].values()) == src["matching_filters"]
    assert body["guidelines"]["active"] == 0 and body["review_queue"]["items"] >= 0
    assert body["terminology"]["active"] == 0 and body["terminology"]["regional_active"] == 0
    assert body["illustrations"]["servier_assets"] == 0
    assert body["limitations"] and all(m.get("file") for m in body["provenance"].values())
    assert body["unanswered"]["live"]["real"]["missing_evidence"]["candidate"] >= 1
    india = adm.get(URL + "?geography=india&source_type=clinical_practice_guideline").get_json()["sources"]
    assert 0 < india["matching_filters"] < src["matching_filters"]
    assert set(india["by_source_type"]) == {"clinical_practice_guideline"}
    none = adm.get(URL + "?disease=not_a_category").get_json()["sources"]
    assert none["matching_filters"] == 0 and none["denominator"] == src["denominator"]
    text = json.dumps(body)
    assert "@example.test" not in text
    live = body["unanswered"]["live"]
    assert set(live["real"]["missing_evidence"]) <= {"candidate", "confirmed"}
    assert not any(k in json.dumps(live) for k in ('"question"', '"text"', '"query"', '"user'))


def test_clinician_can_read(app, new_api):
    doc = staff(app, new_api, "clinician", "dash.doc@example.test")
    assert doc.get(URL).status_code == 200
