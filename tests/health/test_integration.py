"""The clinical integration interface. Phase 10: approval is verified on the server, never taken from the caller;
reading a user's own records (VITA) is a separate, consent-gated path that needs no clinical configuration.
Missing is never normal. Every value here is SYNTHETIC."""

from __future__ import annotations

import dataclasses
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from preventvital.core.errors import ApiError
from preventvital.health import integration as hi
from preventvital.models import AuditEvent, User
from tests.score.conftest import demo_activate, set_production, store_config, synthetic

from .conftest import H, bp, single, tracked

FORGED = hi.ClinicalRequest("health_risk", "synthetic-approved-config", 1, "0" * 64)


def _uid(app, api):
    email = api.get("/api/v1/auth/me").get_json()["user"]["email"]
    with app.extensions["preventvital"].db.session_factory() as s:
        return s.scalar(select(User.id).where(User.email == email))


def _engine(app, api, req, ids, **kw):
    uid = _uid(app, api)
    ext = app.extensions["preventvital"]
    with app.app_context(), ext.db.session_factory() as s:
        return hi.engine_inputs(s, ext.cfg, uid, req, ids, **kw)


def _own(app, api, ids, **kw):
    uid = _uid(app, api)
    with app.app_context(), app.extensions["preventvital"].db.session_factory() as s:
        return hi.own_records(s, uid, ids, **kw)


def _personal(api):
    assert api.grant("personalized_ai").status_code in (200, 201)
    return api


def _active_score(app):
    """The demonstration score configuration the score service would actually run (synthetic, non-production)."""
    from preventvital.score import service
    ext = app.extensions["preventvital"]
    demo_activate(app)
    with ext.db.session_factory() as s:
        active, _ = service.active_config(s, ext.cfg)
    assert active is not None
    return active


def _request(active, **changes):
    req = hi.ClinicalRequest("vital_score", active.formula_id, active.version, active.checksum)
    return dataclasses.replace(req, **changes)


def _declare(monkeypatch, inputs):
    """Simulate a FUTURE configuration schema that declares health inputs, by wrapping the real resolver."""
    cap, real = hi.CLINICAL_CONSUMERS["vital_score"]

    def resolver(s, cfg):
        return [dataclasses.replace(a, config={**a.config, "health_inputs": inputs}) for a in real(s, cfg)]
    monkeypatch.setitem(hi.CLINICAL_CONSUMERS, "vital_score", (cap, resolver))


# ------------------------------------------------------------------------ forged / stale / unauthorised requests
def test_forged_approval_context_gets_nothing(app, user):
    """Claiming approval with an id that matches no stored, approved configuration is refused (§3 regression)."""
    user.post(f"{H}/vitals", bp())
    out = _engine(app, user, FORGED, ["vital.systolic_bp"])
    assert out["status"] == "refused" and out["reason"] == "configuration_not_found" and out["inputs"] == {}
    # the old interface trusted mode="approved"; it no longer exists
    assert not hasattr(hi, "ConsumerContext")
    assert "mode" not in {f.name for f in dataclasses.fields(hi.ClinicalRequest)}


def test_stored_but_unapproved_configuration_is_refused(app, user):
    store_config(app, synthetic(formula_id="synthetic-draft-only"))  # draft, never approved or activated
    out = _engine(app, user, hi.ClinicalRequest("vital_score", "synthetic-draft-only", 1, "x"), ["vital.weight"])
    assert out["reason"] == "configuration_not_active" and out["inputs"] == {}


def test_stale_version_and_checksum_mismatch_are_refused(app, user):
    active = _active_score(app)
    out = _engine(app, user, _request(active, configuration_version=active.version + 1), ["vital.weight"])
    assert out["reason"] == "stale_configuration_version"
    out = _engine(app, user, _request(active, configuration_checksum="f" * 64), ["vital.weight"])
    assert out["reason"] == "configuration_checksum_mismatch"


def test_configuration_of_another_consumer_is_not_accepted(app, user):
    active = _active_score(app)
    out = _engine(app, user, _request(active, consumer="health_risk"), ["vital.weight"])
    assert out["reason"] == "configuration_not_found"


def test_unauthorized_consumers_are_refused(app, user):
    for consumer, reason in (("someone_else", "unauthorized_consumer"), ("", "unauthorized_consumer"),
                             ("vita", "assistant_is_not_a_clinical_consumer"),
                             ("who_cvd_south_asia", "capability_not_implemented")):
        out = _engine(app, user, hi.ClinicalRequest(consumer, "x", 1, "x"), ["vital.weight"])
        assert out["status"] == "refused" and out["reason"] == reason and out["inputs"] == {}
    out = _engine(app, user, {"consumer": "vital_score", "mode": "approved"}, ["vital.weight"])
    assert out["reason"] == "invalid_request"


def test_current_configurations_declare_no_health_inputs(app, user):
    """No configuration schema declares health inputs, so no engine can read vital signs yet [CLINICAL]."""
    active = _active_score(app)
    out = _engine(app, user, _request(active), ["vital.systolic_bp"])
    assert out["reason"] == "inputs_not_declared_by_configuration"


def test_production_is_derived_from_server_config_not_the_caller(app, user, monkeypatch):
    active = _active_score(app)
    _declare(monkeypatch, ["vital.weight"])
    assert _engine(app, user, _request(active), ["vital.weight"])["status"] == "ok"
    set_production(app, monkeypatch)  # demonstration configurations stop resolving; release gates apply
    out = _engine(app, user, _request(active), ["vital.weight"])
    assert out["status"] == "refused" and out["inputs"] == {}
    assert out["reason"] in ("configuration_not_active", "release_gate:release_gate_not_passed")
    with pytest.raises(TypeError):
        _engine(app, user, _request(active), ["vital.weight"], production=False)


def test_verified_request_reports_server_derived_mode(app, user, monkeypatch):
    active = _active_score(app)
    _declare(monkeypatch, ["vital.weight", "derived.bmi"])
    out = _engine(app, user, _request(active), ["vital.weight"])
    assert out["status"] == "ok" and out["mode"] == "demonstration"
    assert out["verified"]["checksum"] == active.checksum and out["verified"]["production"] is False
    assert _engine(app, user, _request(active), ["vital.systolic_bp"])["reason"] == \
        "inputs_not_declared_by_configuration"


def test_reads_and_refusals_are_audited(app, user, monkeypatch):
    _engine(app, user, FORGED, ["vital.weight"])
    active = _active_score(app)
    _declare(monkeypatch, ["vital.weight"])
    _engine(app, user, _request(active), ["vital.weight"])
    with app.extensions["preventvital"].db.session_factory() as s:
        events = {(a.action, (a.details or {}).get("reason")) for a in s.scalars(select(AuditEvent))}
    assert ("health.inputs.refused", "configuration_not_found") in events
    assert any(a == "health.inputs.read" for a, _ in events)


def test_unknown_input_ids_are_rejected(app, user):
    with pytest.raises(ApiError):
        _engine(app, user, FORGED, ["vital.glucose"])
    with pytest.raises(ApiError):
        _personal(user)
        _own(app, user, ["vital.glucose"])


# ----------------------------------------------------------------------------- own records (display only)
def test_own_records_need_personalisation_consent(app, user):
    user.post(f"{H}/vitals", bp())
    out = _own(app, user, ["vital.systolic_bp"])
    assert out["status"] == "refused" and out["reason"] == "personalized_ai_consent_missing" and out["inputs"] == {}


def test_own_records_need_no_clinical_configuration(app, user):
    """Showing a user's own reading does not require an invented scoring configuration."""
    _personal(user)
    user.post(f"{H}/vitals", bp(sys=130, dia=85, measured_at="2026-12-01T08:00:00+05:30"))
    user.post(f"{H}/vitals", bp(sys=126, dia=80, measured_at="2026-12-05T08:00:00+05:30"))
    user.post(f"{H}/vitals/import", {"device": {"name": "Synthetic"}, "readings": [
        bp(sys=150, dia=95, measured_at="2026-12-09T08:00:00+05:30")]})  # pending: must not be used
    out = _own(app, user, ["vital.systolic_bp", "vital.weight", "derived.bmi"])
    assert out["status"] == "ok" and out["purpose"] == "own_records"
    sbp = out["inputs"]["vital.systolic_bp"]
    assert sbp["value"] == "126" and sbp["unit"] == "mmHg" and sbp["source_kind"] == "self_reported"
    assert sbp["confirmation_status"] == "user_confirmed" and sbp["verification_status"] == "not_verified"
    assert sbp["independently_verified"] is False and sbp["limitations"] and sbp["method"] == "automated_upper_arm"
    assert out["inputs"]["vital.weight"] == {"status": "missing"}
    assert out["inputs"]["derived.bmi"] == {"status": "missing"}
    assert "must not be replaced" in out["missing_data_rule"]


def test_pending_only_values_are_not_used(app, user):
    _personal(user)
    user.post(f"{H}/vitals/import", {"device": {"name": "Synthetic"}, "readings": [single("weight", 70, "kg")]})
    assert _own(app, user, ["vital.weight"])["inputs"]["vital.weight"] == {"status": "pending_confirmation_only"}


def test_history_is_user_reported_not_a_diagnosis(app, user):
    _personal(user)
    user.post(f"{H}/history", {"category": "diabetes", "none_reported": True})
    user.post(f"{H}/history", {"category": "hypertension", "details": {"year_diagnosed": 2020}})
    user.post(f"{H}/lifestyle", {"domain": "tobacco", "answers": {"status": "prefer_not_to_say"}})
    out = _own(app, user, ["history.diabetes", "history.hypertension", "history.cardiovascular",
                           "lifestyle.tobacco_status", "family.premature_cvd_answer"])["inputs"]
    assert out["history.diabetes"] == {"status": "reported_absent", "source_kind": "self_reported",
                                       "independently_verified": False}
    assert out["history.hypertension"]["status"] == "reported_present"
    assert out["history.hypertension"]["verification_status"] == "user_reported_not_a_confirmed_diagnosis"
    assert out["history.cardiovascular"] == {"status": "missing"}
    assert out["lifestyle.tobacco_status"] == {"status": "declined"}
    assert out["family.premature_cvd_answer"] == {"status": "missing"}


def test_inputs_without_group_consent_are_reported_as_such(app, api):
    _personal(tracked(api))  # no medical_history_storage consent
    out = _own(app, api, ["history.diabetes", "vital.weight"])["inputs"]
    assert out["history.diabetes"] == {"status": "no_consent"} and out["vital.weight"] == {"status": "missing"}


def test_values_after_as_of_are_not_used(app, user):
    _personal(user)
    user.post(f"{H}/vitals", bp(sys=126, dia=80, measured_at="2026-12-05T08:00:00+05:30"))
    out = _own(app, user, ["vital.systolic_bp"], as_of=datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert out["inputs"]["vital.systolic_bp"] == {"status": "missing"}


def test_own_series_and_isolation(app, user, new_api):
    _personal(user)
    user.post(f"{H}/vitals", bp(sys=130, dia=85, measured_at="2026-12-01T08:00:00+05:30"))
    user.post(f"{H}/vitals", bp(sys=126, dia=80, measured_at="2026-12-05T08:00:00+05:30"))
    other = _personal(tracked(new_api(), history=True))
    other.post(f"{H}/vitals", bp(sys=180, dia=110))
    ext = app.extensions["preventvital"]
    me, them = _uid(app, user), _uid(app, other)  # resolve outside the app context (requests share `g` inside it)
    with app.app_context(), ext.db.session_factory() as s:
        mine = hi.own_series(s, me, "blood_pressure")
        theirs = hi.own_series(s, them, "blood_pressure")
    assert [r["values"]["systolic"]["value"] for r in mine["readings"]] == ["126", "130"]
    assert [r["values"]["systolic"]["value"] for r in theirs["readings"]] == ["180"]
    assert mine["total_confirmed"] == 2


def test_own_lab_results_need_lab_consent(app, user):
    _personal(user)
    ext, uid = app.extensions["preventvital"], _uid(app, user)
    with app.app_context(), ext.db.session_factory() as s:
        assert hi.own_lab_results(s, uid)["status"] == "no_consent"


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
