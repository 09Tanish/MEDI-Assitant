"""The clinical integration interface (PR 9): only approved configurations get data; missing is never normal."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from preventvital.health import integration as hi
from preventvital.models import AuditEvent, User

from .conftest import H, bp, single, tracked

APPROVED = hi.ConsumerContext("health_risk", "approved", "synthetic-approved-config", 1)
DEMO = hi.ConsumerContext("vital_score", "demonstration", "synthetic-demo-config", 1)


def _uid(app, api):
    email = api.get("/api/v1/auth/me").get_json()["user"]["email"]
    with app.extensions["preventvital"].db.session_factory() as s:
        return s.scalar(select(User.id).where(User.email == email))


def _inputs(app, api, ctx, ids, *, production=False):
    uid = _uid(app, api)
    with app.app_context(), app.extensions["preventvital"].db.session_factory() as s:
        return hi.engine_inputs(s, uid, ctx, ids, production=production)


def test_unapproved_or_unknown_consumers_get_nothing(app, user):
    user.post(f"{H}/vitals", bp())
    for ctx in (hi.ConsumerContext("health_risk", "draft", "x"), hi.ConsumerContext("health_risk", "approved", None),
                hi.ConsumerContext("someone_else", "approved", "x")):
        out = _inputs(app, user, ctx, ["vital.systolic_bp"])
        assert out["status"] == "refused" and out["inputs"] == {}
    out = _inputs(app, user, DEMO, ["vital.systolic_bp"], production=True)
    assert out["reason"] == "demonstration_configuration_refused_in_production" and out["inputs"] == {}


def test_approved_consumer_gets_latest_confirmed_value_with_provenance(app, user):
    user.post(f"{H}/vitals", bp(sys=130, dia=85, measured_at="2026-12-01T08:00:00+05:30"))
    user.post(f"{H}/vitals", bp(sys=126, dia=80, measured_at="2026-12-05T08:00:00+05:30"))
    user.post(f"{H}/vitals/import", {"device": {"name": "Synthetic"}, "readings": [
        bp(sys=150, dia=95, measured_at="2026-12-09T08:00:00+05:30")]})  # pending: must not be used
    out = _inputs(app, user, APPROVED, ["vital.systolic_bp", "vital.weight", "derived.bmi"])
    assert out["status"] == "ok"
    sbp = out["inputs"]["vital.systolic_bp"]
    assert sbp["value"] == "126" and sbp["source_kind"] == "self_reported" and sbp["independently_verified"] is False
    assert out["inputs"]["vital.weight"] == {"status": "missing"}
    assert out["inputs"]["derived.bmi"] == {"status": "missing"}
    assert "must not be replaced" in out["missing_data_rule"]


def test_pending_only_and_demo_outside_production(app, user):
    user.post(f"{H}/vitals/import", {"device": {"name": "Synthetic"}, "readings": [single("weight", 70, "kg")]})
    out = _inputs(app, user, DEMO, ["vital.weight"])
    assert out["status"] == "ok" and out["inputs"]["vital.weight"] == {"status": "pending_confirmation_only"}


def test_history_absence_is_user_reported_not_assumed(app, user):
    user.post(f"{H}/history", {"category": "diabetes", "none_reported": True})
    user.post(f"{H}/lifestyle", {"domain": "tobacco", "answers": {"status": "prefer_not_to_say"}})
    out = _inputs(app, user, APPROVED, ["history.diabetes", "history.hypertension", "lifestyle.tobacco_status",
                                        "family.premature_cvd_answer"])["inputs"]
    assert out["history.diabetes"] == {"status": "reported_absent", "source_kind": "self_reported",
                                       "independently_verified": False}
    assert out["history.hypertension"] == {"status": "missing"}
    assert out["lifestyle.tobacco_status"] == {"status": "declined"}
    assert out["family.premature_cvd_answer"] == {"status": "missing"}


def test_inputs_without_consent_are_reported_as_such(app, api):
    tracked(api)  # no medical_history_storage consent
    out = _inputs(app, api, APPROVED, ["history.diabetes", "vital.weight"])["inputs"]
    assert out["history.diabetes"] == {"status": "no_consent"} and out["vital.weight"] == {"status": "missing"}


def test_vita_needs_personalisation_consent_and_reads_are_audited(app, user):
    out = _inputs(app, user, hi.ConsumerContext("vita", "approved", "synthetic"), ["vital.weight"])
    assert out["status"] == "refused" and out["reason"] == "personalized_ai_consent_missing"
    _inputs(app, user, APPROVED, ["vital.weight"])
    with app.extensions["preventvital"].db.session_factory() as s:
        actions = [a.action for a in s.scalars(select(AuditEvent))]
    assert "health.inputs.refused" in actions and "health.inputs.read" in actions


def test_unknown_input_ids_are_rejected(app, user):
    import pytest

    from preventvital.core.errors import ApiError
    with pytest.raises(ApiError):
        _inputs(app, user, APPROVED, ["vital.glucose"])


def test_values_after_as_of_are_not_used(app, user):
    user.post(f"{H}/vitals", bp(sys=126, dia=80, measured_at="2026-12-05T08:00:00+05:30"))
    uid = _uid(app, user)
    with app.app_context(), app.extensions["preventvital"].db.session_factory() as s:
        out = hi.engine_inputs(s, uid, APPROVED, ["vital.systolic_bp"], production=False,
                               as_of=datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert out["inputs"]["vital.systolic_bp"] == {"status": "missing"}


def test_who_readiness_lists_inputs_and_computes_no_risk(app, user):
    r = user.get(f"{H}/cvd-input-readiness").get_json()
    assert r["model_status"] == "not_implemented" and r["risk_estimate"] is None
    assert set(r["non_laboratory_model_inputs_missing"]) == {"age", "sex", "smoking_status", "systolic_bp", "bmi"}
    assert r["source"]["evidence_id"] == "pubmed_31488387"
    user.post(f"{H}/vitals", bp())
    user.post(f"{H}/vitals", single("height", 170, "cm"))
    user.post(f"{H}/vitals", single("weight", 70, "kg"))
    user.post(f"{H}/lifestyle", {"domain": "tobacco", "answers": {"status": "never"}})
    user.post(f"{H}/history", {"category": "diabetes", "none_reported": True})
    user.post(f"{H}/history", {"category": "cardiac_event", "details": {"event_type": "stroke", "year": 2021}})
    r = user.get(f"{H}/cvd-input-readiness").get_json()
    assert set(r["non_laboratory_model_inputs_recorded"]) == {"smoking_status", "systolic_bp", "bmi"}
    assert "diabetes_history" in r["laboratory_model_inputs_recorded"]
    assert r["inputs"]["total_cholesterol"] == {"status": "no_consent"}
    assert any("without known cardiovascular disease" in n for n in r["notes"])
    assert "risk" not in {k for k in r["inputs"]}


def test_existing_engines_do_not_read_health_data():
    """Score, risk and program engines are unchanged: nothing wires the new measurements into them yet."""
    import pathlib
    root = pathlib.Path(hi.__file__).resolve().parents[1]
    for pkg in ("score", "risk", "programs", "interpretation", "knowledge"):
        for f in (root / pkg).glob("*.py"):
            src = f.read_text(encoding="utf-8")
            assert "from ..health" not in src and "preventvital.health" not in src, f
