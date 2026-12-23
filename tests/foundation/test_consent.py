"""Versioned, explicit consent: grant, prerequisites, withdrawal and erasure."""
from __future__ import annotations

from sqlalchemy import select

from preventvital.consent.purposes import PURPOSES
from preventvital.core.db import utcnow
from preventvital.models import ConsentRecord, UserProfile

EXPECTED_PURPOSES = {"health_data_storage", "care_planning", "lab_report_processing", "personalized_ai", "conversation_memory",
                     "third_party_ai_processing", "employer_wellness_sharing",
                     "health_tracking", "medical_history_storage"}  # PR 9


def test_purposes_are_published_with_versions(api):
    purposes = api.get("/api/v1/consents/purposes").get_json()["purposes"]
    assert {p["purpose"] for p in purposes} == EXPECTED_PURPOSES
    assert all(p["notice_version"] and p["notice"] for p in purposes)


def test_nothing_is_preselected(api, db_session):
    api.register("fresh@example.test")
    status = api.get("/api/v1/me/consents").get_json()["status"]
    assert status and not any(s["granted"] for s in status.values())
    assert db_session.scalar(select(ConsentRecord)) is None


def test_grant_requires_explicit_true(api):
    api.register("explicit@example.test")
    v = PURPOSES["health_data_storage"].version
    for granted in (None, False, "true", 1):
        body = {"purpose": "health_data_storage", "notice_version": v}
        if granted is not None:
            body["granted"] = granted
        r = api.post("/api/v1/me/consents", body)
        assert r.status_code == 400 and r.get_json()["code"] == "explicit_consent_required", granted


def test_grant_requires_current_notice_version(api):
    api.register("version@example.test")
    r = api.post("/api/v1/me/consents", {"purpose": "health_data_storage", "notice_version": "old", "granted": True})
    assert r.status_code == 409 and r.get_json()["current_version"] == PURPOSES["health_data_storage"].version


def test_prerequisites_enforced(api):
    api.register("prereq@example.test")
    r = api.grant("lab_report_processing")
    assert r.status_code == 409 and r.get_json()["requires"] == ["health_data_storage"]
    assert api.grant("health_data_storage").status_code == 201
    assert api.grant("lab_report_processing").status_code == 201
    assert api.grant("lab_report_processing").status_code == 200, "repeat grant is idempotent"


def test_employer_sharing_cannot_be_enabled(api):
    api.register("employee@example.test")
    r = api.grant("employer_wellness_sharing")
    assert r.status_code == 403 and r.get_json()["code"] == "purpose_unavailable"


def test_unknown_purpose(api):
    api.register("unknown@example.test")
    assert api.post("/api/v1/me/consents", {"purpose": "sell_my_data", "notice_version": "x", "granted": True}).status_code == 404


def test_health_profile_needs_consent(api):
    api.register("needs@example.test")
    r = api.put("/api/v1/me/profile", {"age": 34, "conditions": "synthetic"})
    assert r.status_code == 403 and r.get_json()["code"] == "consent_required"
    ok = api.put("/api/v1/me/profile", {"display_name": "Test User", "language": "hi-IN"})
    assert ok.status_code == 200, "non-health account fields do not need health consent"
    api.grant("health_data_storage")
    r = api.put("/api/v1/me/profile", {"age": 34, "conditions": "synthetic"})
    assert r.get_json()["profile"]["health"] == {"age": 34, "conditions": ["synthetic"],
                                                 "age_recorded_on": utcnow().date().isoformat()}   # AUD-04-004


def test_withdrawal_cascades_and_erases(api, db_session):
    user = api.register("withdraw@example.test")
    for p in ("health_data_storage", "personalized_ai", "conversation_memory", "third_party_ai_processing"):
        assert api.grant(p).status_code == 201
    api.put("/api/v1/me/profile", {"age": 50, "medications": "synthetic-med", "display_name": "W"})

    r = api.post("/api/v1/me/consents/health_data_storage/withdraw")
    assert r.status_code == 200
    body = r.get_json()
    assert set(body["withdrawn_purposes"]) == {"health_data_storage", "personalized_ai", "conversation_memory"}
    assert body["erased"] == {"health_profile": 1}

    status = api.get("/api/v1/me/consents").get_json()["status"]
    assert status["third_party_ai_processing"]["granted"] is True, "independent purpose untouched"
    assert not status["health_data_storage"]["granted"]
    profile = db_session.get(UserProfile, user["id"])
    assert profile.health_data is None and profile.display_name == "W"
    records = db_session.scalars(select(ConsentRecord).where(ConsentRecord.purpose == "health_data_storage")).all()
    assert records[0].status == "withdrawn" and records[0].withdrawn_at is not None, "kept as evidence"


def test_withdraw_not_granted(api):
    api.register("nogrant@example.test")
    assert api.post("/api/v1/me/consents/health_data_storage/withdraw").status_code == 404


def test_regrant_after_withdrawal_creates_new_record(api):
    api.register("regrant@example.test")
    api.grant("third_party_ai_processing")
    api.post("/api/v1/me/consents/third_party_ai_processing/withdraw")
    assert api.grant("third_party_ai_processing").status_code == 201
    history = api.get("/api/v1/me/consents").get_json()["history"]
    assert [h["status"] for h in history] == ["granted", "withdrawn"]


def test_new_notice_version_requires_fresh_consent(api, monkeypatch, db_session):
    from dataclasses import replace

    from preventvital.consent import purposes
    api.register("notice@example.test")
    api.grant("health_data_storage")
    monkeypatch.setitem(purposes.PURPOSES, "health_data_storage",
                        replace(purposes.PURPOSES["health_data_storage"], version="0.2-draft"))
    assert api.get("/api/v1/me/consents").get_json()["status"]["health_data_storage"]["granted"] is False
    assert api.put("/api/v1/me/profile", {"age": 30}).status_code == 403
    assert api.grant("health_data_storage").status_code == 201
    statuses = sorted(r.status for r in db_session.scalars(select(ConsentRecord)))
    assert statuses == ["granted", "superseded"]
