"""
Laboratory interpretation API (PR 4). All endpoints need a signed-in user with
health_data_storage and lab_report_processing consent, and act only on that
user's own confirmed observations (cross-user ids return 404 and are audited).

GET /api/v1/labs/observations/<id>/interpretation           current stored interpretation (recomputed if inputs changed)
GET /api/v1/labs/observations/<id>/interpretations          all stored versions, newest first
GET /api/v1/labs/observations/<id>/interpretations/<iid>/reproduce   re-run the engine on a stored record
GET /api/v1/labs/observations/<id>/card                     explanation card
GET /api/v1/labs/reports/<id>/cards                         cards for every confirmed result of a report
GET /api/v1/labs/reports/<id>/summary                       "understand your report" counts built from those cards
GET /api/v1/labs/trends                                     tests with confirmed results
GET /api/v1/labs/trends/<test_id>                           chronological series for one test
"""

from __future__ import annotations

from flask import current_app, jsonify

from ..api import bp, rate_limit
from ..core import audit
from ..core.authz import get_owned_or_404, require_user
from ..core.db import get_session, transaction
from ..core.errors import ApiError
from ..dataquality import service as dq
from ..labs import service as labs
from ..labs.models import LabObservation, LabReport
from . import service


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _user():
    user = require_user()
    labs.require_consents(get_session(), user.id)
    rate_limit("lab_interpret", user.id)
    return user


def _own_observation(obs_id: str) -> None:
    get_owned_or_404(LabObservation, obs_id)  # 404 + audit for another user's id


@bp.get("/labs/observations/<obs_id>/interpretation")
def lab_interpretation(obs_id: str):
    user = _user()
    _own_observation(obs_id)
    with transaction() as s:
        out = service.interpret_observation(s, _cfg(), user.id, obs_id)
    audit.record("lab.interpretation.view", actor_user_id=user.id, target_type="lab_observation", target_id=obs_id)
    return jsonify(out)


@bp.get("/labs/observations/<obs_id>/interpretations")
def lab_interpretation_history(obs_id: str):
    user = _user()
    _own_observation(obs_id)
    s = get_session()
    out = service.history(s, user.id, obs_id)
    s.rollback()
    return jsonify({"interpretations": out})


@bp.get("/labs/observations/<obs_id>/interpretations/<interp_id>/reproduce")
def lab_interpretation_reproduce(obs_id: str, interp_id: str):
    user = _user()
    _own_observation(obs_id)
    s = get_session()
    out = service.recompute(s, user.id, obs_id, interp_id)
    s.rollback()
    return jsonify(out)


@bp.get("/labs/observations/<obs_id>/card")
def lab_card(obs_id: str):
    user = _user()
    _own_observation(obs_id)
    with transaction() as s:
        out = service.card(s, _cfg(), user.id, obs_id)
    audit.record("lab.card.view", actor_user_id=user.id, target_type="lab_observation", target_id=obs_id)
    return jsonify(out)


@bp.get("/labs/reports/<report_id>/cards")
def lab_report_cards(report_id: str):
    user = _user()
    report = get_owned_or_404(LabReport, report_id)
    if report.status == "deleted":
        raise ApiError(404, "not_found", "Not found.")
    if report.status != "confirmed":
        raise ApiError(409, "report_not_confirmed", "Review and confirm this report before viewing explanations.")
    with transaction() as s:
        out = service.report_cards(s, _cfg(), user.id, report_id)
    audit.record(
        "lab.card.view",
        actor_user_id=user.id,
        target_type="lab_report",
        target_id=report_id,
        details={"count": len(out)},
    )
    return jsonify({"report_id": report_id, "cards": out})


@bp.get("/labs/trends")
def lab_trends():
    user = _user()
    s = get_session()
    out = service.trends_overview(s, user.id)
    s.rollback()
    return jsonify({"tests": out, "notice": service.TREND_NOTICE})


@bp.get("/labs/trends/<test_id>")
def lab_trend(test_id: str):
    user = _user()
    s = get_session()
    try:
        out = service.trend(s, user.id, test_id)
    finally:
        s.rollback()
    return jsonify(out)


@bp.get("/labs/reports/<report_id>/summary")
def lab_report_summary(report_id: str):
    user = _user()
    report = get_owned_or_404(LabReport, report_id)
    if report.status == "deleted":
        raise ApiError(404, "not_found", "Not found.")
    if report.status != "confirmed":
        raise ApiError(409, "report_not_confirmed", "Review and confirm this report before viewing its summary.")
    with transaction() as s:
        out = service.report_summary(s, _cfg(), user.id, s.get(LabReport, report_id))
    audit.record(
        "lab.summary.view",
        actor_user_id=user.id,
        target_type="lab_report",
        target_id=report_id,
        details={"count": out["totals"]["observations"]},
    )
    return jsonify(out)


@bp.get("/data-quality/trends/<test_id>")
def dq_trend(test_id: str):
    """The same trend for the data quality page, which needs the reading consents only."""
    user = _user()
    s = get_session()
    if not dq.lab_consented(s, user.id):
        raise ApiError(403, "consent_required", "Consent is required.", missing_consents=list(dq.LAB_CONSENTS))
    return jsonify(service.trend(s, user.id, test_id))
