"""Health data quality API (Phase 20). Signed-in patients, their own records only.

GET  /api/v1/data-quality/summary                               dashboard counts (no health judgement)
GET  /api/v1/data-quality/observations?status=<validation>      the user's lab observations with quality status
GET  /api/v1/data-quality/observations/<id>/history             original, corrections, amendments
POST /api/v1/data-quality/observations/<id>/amendments          correct a confirmed result (reason, expected_version)
GET  /api/v1/data-quality/review                                possible duplicates and conflicts
POST /api/v1/data-quality/review/<group_id>/decision            record a review decision
GET  /api/v1/data-quality/trends/<test_id>                      compatibility-checked series for one test
GET  /api/v1/data-quality/units                                 the unit registry (no personal data)
GET  /api/v1/data-quality/terminology                           the LOINC mapping assessment (no personal data)
GET  /api/v1/data-quality/references                            cited analyte conversions and freshness research

Identifiers travel in paths only as opaque ids; no health value is ever placed in a URL, log line or audit event.
"""
from __future__ import annotations

from flask import current_app, jsonify, request

from ..api import bp, rate_limit
from ..clinical.service import is_production
from ..core import audit
from ..core.authz import require_user
from ..core.db import get_session, transaction
from ..core.errors import ApiError
from . import service
from . import units as U


def _user():
    user = require_user()
    rate_limit("data_quality", user.id)
    return user


@bp.get("/data-quality/summary")
def dq_summary():
    user = _user()
    out = service.summary(get_session(), user.id)
    audit.record("dq.summary.view", actor_user_id=user.id, target_type="data_quality")
    return jsonify(out)


@bp.get("/data-quality/observations")
def dq_observations():
    user = _user()
    status = request.args.get("status") or None
    return jsonify({"observations": service.observations(get_session(), user.id, status=status)})


@bp.get("/data-quality/observations/<obs_id>/history")
def dq_observation_history(obs_id: str):
    user = _user()
    return jsonify(service.observation_history(get_session(), user.id, obs_id))


@bp.post("/data-quality/observations/<obs_id>/amendments")
def dq_amend(obs_id: str):
    user = _user()
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_request", "Send a JSON object.")
    with transaction() as s:
        out = service.amend(s, user.id, obs_id, data)
    return jsonify(out), 201


@bp.get("/data-quality/review")
def dq_review():
    user = _user()
    return jsonify({"groups": service.review_groups(get_session(), user.id)})


@bp.post("/data-quality/review/<group_id>/decision")
def dq_decide(group_id: str):
    user = _user()
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("decision"), str):
        raise ApiError(400, "invalid_request", "Send a JSON object with a decision.")
    kept = data.get("kept_observation_id")
    reason = data.get("reason")
    if kept is not None and not isinstance(kept, str):
        raise ApiError(400, "invalid_field", "kept_observation_id must be text.", fields=["kept_observation_id"])
    if reason is not None and not isinstance(reason, str):
        raise ApiError(400, "invalid_field", "reason must be text.", fields=["reason"])
    with transaction() as s:
        out = service.decide(s, user.id, group_id, data["decision"], kept_observation_id=kept, reason=reason)
    return jsonify(out), 201


@bp.get("/data-quality/trends/<test_id>")
def dq_trend(test_id: str):
    user = _user()
    s = get_session()
    if not service.lab_consented(s, user.id):
        raise ApiError(403, "consent_required", "Consent is required.", missing_consents=list(service.LAB_CONSENTS))
    from ..interpretation import service as interp
    return jsonify(interp.trend(s, user.id, test_id))


@bp.get("/data-quality/units")
def dq_units():
    _user()
    return jsonify(U.get_registry().describe())


@bp.get("/data-quality/terminology")
def dq_terminology():
    """The LOINC mapping assessment: reference data only, no personal data."""
    _user()
    from . import loinc
    return jsonify(loinc.summary())


def _reviewed_text_only(ref: dict) -> dict:
    """AUD-02-003: guideline sentences have no clinical review record, so production names the source without its text."""
    if not is_production(current_app.extensions["preventvital"].cfg) or ref.get("approved"):
        return ref
    return {**ref, "text_status": "withheld_not_reviewed", "references": [
        {k: v for k, v in r.items() if k not in ("quote", "paraphrase")} for r in ref["references"]]}


@bp.get("/data-quality/references")
def dq_references():
    """Phase 20B reference data (no personal data): evidence-cited analyte conversions (not clinically approved) and
    freshness research references (no expiry is assigned)."""
    _user()
    from . import analyte, freshness
    reg = analyte.registry()
    tests = sorted({t for e in reg["entries"] for t in e["test_ids"]} | set(freshness.policy()["tests"]))
    return jsonify({
        "analyte_conversions": {"version": reg["version"], "status": reg["status"], "clinical_use": reg["clinical_use"],
                                "entries": [{"test_ids": e["test_ids"], "status": e["status"], "kind": e["kind"],
                                             "evidence": e["evidence"], "note": e["note"]} for e in reg["entries"]]},
        "freshness": {"status": freshness.policy()["status"], "statement": freshness.policy()["statement"],
                      "tests": [_reviewed_text_only(freshness.reference(t)) for t in tests]}})
