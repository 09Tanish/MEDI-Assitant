"""
Personal health data API (PR 9). Every route below needs a signed-in user and acts only on that user's records.

Public (no personal data):
GET    /api/v1/health/catalogue                      measurement kinds, units, methods, questions, consent purposes
Signed in:
GET    /api/v1/health/completeness                   what has been recorded (never a health measure)
GET    /api/v1/health/cvd-input-readiness            which WHO model inputs exist; computes no risk
Signed in + health_data_storage + health_tracking:
GET    /api/v1/health/vitals[?kind=&days=&include_superseded=1]
POST   /api/v1/health/vitals                         self-reported measurement
POST   /api/v1/health/vitals/import                  device export {"device", "readings"}: pending confirmation
GET    /api/v1/health/vitals/<id>                    the measurement, its correction chain and provenance events
POST   /api/v1/health/vitals/<id>/confirm            confirm an imported reading
POST   /api/v1/health/vitals/<id>/corrections        correct (new version; the original is kept as superseded)
DELETE /api/v1/health/vitals/<id>                    delete the measurement and all its versions
GET    /api/v1/health/trends?kind=&days=
GET    /api/v1/health/calculations                   BMI with formula version, inputs and limitations
GET|POST /api/v1/health/lifestyle   PATCH|DELETE /api/v1/health/lifestyle/<id>
GET|POST /api/v1/health/goals       PATCH|DELETE /api/v1/health/goals/<id>   POST /api/v1/health/goals/<id>/checkins
Signed in + health_data_storage + medical_history_storage:
GET|POST /api/v1/health/history          PATCH|DELETE /api/v1/health/history/<id>
GET|POST /api/v1/health/family-history   PATCH|DELETE /api/v1/health/family-history/<id>

Free text (notes, names) is checked with the existing emergency detection before anything else is returned; an
emergency card is added to the response. Numbers are never checked against thresholds (none are approved).
"""

from __future__ import annotations

from collections.abc import Callable

from flask import current_app, jsonify, request

from ..api import bp, client_ip, rate_limit
from ..consent.purposes import PURPOSES
from ..core import audit
from ..core.authz import require_user
from ..core.db import get_session, transaction
from ..core.errors import ApiError
from ..core.paging import Page
from . import catalogue as cat
from . import integration
from . import service as svc
from .models import HealthFamilyHistory, HealthGoal, HealthHistoryEntry, HealthLifestyleRecord, HealthObservation

EMERGENCY_REMINDER = ("Entering numbers here does not check for an emergency. If you have chest pain, severe "
                      "breathlessness, fainting, sudden weakness or confusion, call 112 now.")


def _user(purpose: str | None = None):
    user = require_user()
    rate_limit("health", user.id)
    if purpose:
        s = get_session()
        try:
            svc.require_consent(s, user.id, purpose)
        finally:
            s.rollback()
    return user


def _body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Request body must be a JSON object.")
    return data


def _texts(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [t for v in obj.values() for t in _texts(v)]
    if isinstance(obj, list):
        return [t for v in obj for t in _texts(v)]
    return []


def _emergency(data) -> dict | None:
    """Run the shared emergency-first check on free text the user typed. Never on numbers."""
    texts = [t for t in _texts(data) if len(t) > 3 and " " in t.strip()]
    for t in texts:
        d = current_app.extensions["medical_safety"].decide(t[:500])
        if d.status == "emergency":
            return d.response
    return None


def _respond(payload: dict, data, status: int = 200):
    em = _emergency(data)
    if em is not None:
        payload = {"emergency": em, **payload}
    return jsonify(payload), status


def _deny_if_other(model, obj_id: str, user) -> None:
    s = get_session()
    try:
        owner = svc.owner_of(s, model, obj_id)
    finally:
        s.rollback()
    if owner is not None and owner != user.id:
        audit.record("authz.cross_user_denied", "denied", actor_user_id=user.id, target_type=model.__tablename__,
                     target_id=obj_id)


def _guard(model, obj_id, user, fn):
    try:
        return fn()
    except ApiError as exc:
        if exc.status == 404:
            _deny_if_other(model, obj_id, user)
        raise


def _days():
    raw = request.args.get("days")
    if raw in (None, "", "all"):
        return None
    if not raw.isdigit() or not 1 <= int(raw) <= 3650:
        raise ApiError(400, "invalid_field", "days must be between 1 and 3650.", fields=["days"])
    return int(raw)


# ------------------------------------------------------------------------------------------------- public
@bp.get("/health/catalogue")
def health_catalogue():
    rate_limit("programs_public", client_ip())
    kinds = [{"kind": k.key, "label": k.label, "methods": list(k.methods), "context": {f: list(o) for f, o in
                                                                                       k.context.items()},
              "context_ints": {f: list(b) for f, b in k.context_ints.items()},
              "components": [{"key": c.key, "label": c.label, "canonical_unit": c.canonical_unit,
                              "units": list(c.units), "entry_limits": [str(c.entry_limits[0]), str(c.entry_limits[1])]}
                             for c in k.components]} for k in cat.KINDS.values()]
    return jsonify({
        "catalogue_version": cat.CATALOGUE_VERSION, "kinds": kinds,
        "entry_limits_note": "Entry limits only catch typing errors. They are not clinical thresholds and say "
                             "nothing about whether a value is healthy.",
        "lifestyle": {d: {f: list(spec) for f, spec in fields.items()} for d, fields in cat.LIFESTYLE.items()},
        "lifestyle_notice": cat.LIFESTYLE_NOTICE,
        "history": {c: {f: list(spec) for f, spec in fields.items()} for c, fields in cat.HISTORY.items()},
        "history_label": cat.HISTORY_LABEL,
        "family": {f: list(spec) for f, spec in cat.FAMILY.items()},
        "premature_cvd_question": cat.PREMATURE_CVD_QUESTION, "premature_cvd_answers": list(cat.PREMATURE_CVD_ANSWERS),
        "goal_categories": list(cat.GOAL_CATEGORIES), "goal_metrics": {k: v[1] for k, v in cat.GOAL_METRICS.items()},
        "consent_purposes": [{"purpose": p, "notice_version": PURPOSES[p].version, "title": PURPOSES[p].title,
                              "notice": PURPOSES[p].notice, "requires": list(PURPOSES[p].requires)}
                             for p in ("health_data_storage", svc.TRACKING, svc.HISTORY)],
        "emergency_reminder": EMERGENCY_REMINDER,
    })


# ------------------------------------------------------------------------------------------------ overview
@bp.get("/health/completeness")
def health_completeness():
    user = _user()
    s = get_session()
    try:
        return jsonify(svc.completeness(s, user.id))
    finally:
        s.rollback()


@bp.get("/health/cvd-input-readiness")
def health_cvd_readiness():
    user = _user()
    s = get_session()
    try:
        out = integration.who_cvd_readiness(s, user.id)
    finally:
        s.rollback()
    return jsonify(out)


# ---------------------------------------------------------------------------------------------- vital signs
@bp.get("/health/vitals")
def vitals_list():
    user = _user(svc.TRACKING)
    kind = request.args.get("kind") or None
    days, page = _days(), Page.asked_for()
    s = get_session()
    try:
        from datetime import timedelta

        from ..core.db import utcnow
        since = utcnow() - timedelta(days=days) if days else None
        rows = svc.list_observations(s, user.id, kind=kind, include_superseded=request.args.get(
            "include_superseded") == "1", since=since, limit=100_000 if page.asked else 500)
        return jsonify({"observations": [svc.observation_json(o) for o in page.cut(rows)], "emergency_reminder":
                        EMERGENCY_REMINDER, **page.info()})
    finally:
        s.rollback()


@bp.post("/health/vitals")
def vitals_create():
    user = _user(svc.TRACKING)
    data = _body()
    with transaction() as s:
        obs = svc.create_observation(s, user.id, data)
        out = svc.observation_json(obs)
    audit.record("health.vital.create", actor_user_id=user.id, target_type="health_observation", target_id=obs.id,
                 details={"kind": obs.kind})
    return _respond({"observation": out, "emergency_reminder": EMERGENCY_REMINDER}, data.get("note"), 201)


@bp.post("/health/vitals/import")
def vitals_import():
    user = _user(svc.TRACKING)
    data = _body()
    with transaction() as s:
        rows = svc.import_device_readings(s, user.id, data)
        out = [svc.observation_json(o) for o in rows]
    audit.record("health.vital.import", actor_user_id=user.id, target_type="health_observation",
                 details={"count": len(out)})
    return _respond({"imported": out, "status": "pending_confirmation",
                     "message": "Imported readings are not used anywhere until you confirm each one."},
                    [r.get("note") for r in data.get("readings", []) if isinstance(r, dict)], 201)


@bp.get("/health/vitals/<obs_id>")
def vitals_get(obs_id):
    user = _user(svc.TRACKING)
    s = get_session()
    try:
        return jsonify(_guard(HealthObservation, obs_id, user, lambda: svc.provenance(s, user.id, obs_id)))
    finally:
        s.rollback()


@bp.post("/health/vitals/<obs_id>/confirm")
def vitals_confirm(obs_id):
    user = _user(svc.TRACKING)

    def run():
        with transaction() as s:
            return svc.observation_json(svc.confirm_observation(s, user.id, obs_id))
    out = _guard(HealthObservation, obs_id, user, run)
    audit.record("health.vital.confirm", actor_user_id=user.id, target_type="health_observation", target_id=obs_id)
    return jsonify({"observation": out})


@bp.post("/health/vitals/<obs_id>/corrections")
def vitals_correct(obs_id):
    user = _user(svc.TRACKING)
    data = _body()

    def run():
        with transaction() as s:
            return svc.observation_json(svc.correct_observation(s, user.id, obs_id, data))
    out = _guard(HealthObservation, obs_id, user, run)
    audit.record("health.vital.correct", actor_user_id=user.id, target_type="health_observation", target_id=out["id"],
                 details={"kind": out["kind"]})
    return _respond({"observation": out}, [data.get("note"), data.get("reason")], 201)


@bp.delete("/health/vitals/<obs_id>")
def vitals_delete(obs_id):
    user = _user(svc.TRACKING)

    def run():
        with transaction() as s:
            return svc.delete_observation(s, user.id, obs_id)
    n = _guard(HealthObservation, obs_id, user, run)
    audit.record("health.vital.delete", actor_user_id=user.id, target_type="health_observation", target_id=obs_id,
                 details={"count": n})
    return jsonify({"deleted": n})


@bp.get("/health/trends")
def vitals_trends():
    return trends_answer(request.args.get("kind", ""), _days, (request.args.get("source") or "")[:40] or None)


def trends_answer(kind: str, days: Callable[[], int | None], source: str | None = None):
    """The one way to a trend of readings, also for the combined answer (experience/combined.py): sign-in, limit, consent, data."""
    user = _user(svc.TRACKING)
    wanted = days()
    s = get_session()
    try:
        return jsonify(svc.trends(s, user.id, kind, wanted, source))
    finally:
        s.rollback()


@bp.get("/health/calculations")
def vitals_calculations():
    user = _user(svc.TRACKING)
    s = get_session()
    try:
        return jsonify({"calculations": svc.calculations(s, user.id)})
    finally:
        s.rollback()


# ---------------------------------------------------------------------------- lifestyle / history / family
def _crud(path: str, model, purpose: str, add, update, lister, to_json, audit_name: str):
    def list_view():
        user = _user(purpose)
        s = get_session()
        try:
            args = {"domain": request.args.get("domain") or None} if model is HealthLifestyleRecord else {}
            return jsonify({"entries": [to_json(r) for r in lister(s, user.id, **args)]})
        finally:
            s.rollback()

    def create_view():
        user = _user(purpose)
        data = _body()
        with transaction() as s:
            out = to_json(add(s, user.id, data))
        audit.record(f"health.{audit_name}.create", actor_user_id=user.id, target_type=model.__tablename__,
                     target_id=out["id"])
        return _respond({"entry": out}, data, 201)

    def update_view(obj_id):
        user = _user(purpose)
        data = _body()

        def run():
            with transaction() as s:
                return to_json(update(s, user.id, obj_id, data))
        out = _guard(model, obj_id, user, run)
        audit.record(f"health.{audit_name}.update", actor_user_id=user.id, target_type=model.__tablename__,
                     target_id=obj_id)
        return _respond({"entry": out}, data)

    def delete_view(obj_id):
        user = _user(purpose)

        def run():
            with transaction() as s:
                svc.delete_owned(s, model, user.id, obj_id, purpose)
        _guard(model, obj_id, user, run)
        audit.record(f"health.{audit_name}.delete", actor_user_id=user.id, target_type=model.__tablename__,
                     target_id=obj_id)
        return jsonify({"deleted": 1})

    name = audit_name.replace(".", "_")
    bp.add_url_rule(f"/health/{path}", f"health_{name}_list", list_view, methods=["GET"])
    bp.add_url_rule(f"/health/{path}", f"health_{name}_create", create_view, methods=["POST"])
    bp.add_url_rule(f"/health/{path}/<obj_id>", f"health_{name}_update", update_view, methods=["PATCH"])
    bp.add_url_rule(f"/health/{path}/<obj_id>", f"health_{name}_delete", delete_view, methods=["DELETE"])


_crud("lifestyle", HealthLifestyleRecord, svc.TRACKING, svc.add_lifestyle, svc.update_lifestyle, svc.list_lifestyle,
      svc.lifestyle_json, "lifestyle")
_crud("history", HealthHistoryEntry, svc.HISTORY, svc.add_history, svc.update_history, svc.list_history,
      svc.history_json, "history")
_crud("family-history", HealthFamilyHistory, svc.HISTORY, svc.add_family, svc.update_family, svc.list_family,
      svc.family_json, "family_history")


# ---------------------------------------------------------------------------------------------------- goals
@bp.get("/health/goals")
def goals_list():
    user = _user(svc.TRACKING)
    s = get_session()
    try:
        return jsonify({"goals": [svc.goal_json(s, g) for g in svc.list_goals(s, user.id)]})
    finally:
        s.rollback()


@bp.post("/health/goals")
def goals_create():
    user = _user(svc.TRACKING)
    data = _body()
    with transaction() as s:
        out = svc.goal_json(s, svc.add_goal(s, user.id, data))
    audit.record("health.goal.create", actor_user_id=user.id, target_type="health_goal", target_id=out["id"])
    return _respond({"goal": out}, [data.get("title"), data.get("note")], 201)


@bp.patch("/health/goals/<goal_id>")
def goals_update(goal_id):
    user = _user(svc.TRACKING)
    data = _body()

    def run():
        with transaction() as s:
            return svc.goal_json(s, svc.update_goal(s, user.id, goal_id, data))
    out = _guard(HealthGoal, goal_id, user, run)
    audit.record("health.goal.update", actor_user_id=user.id, target_type="health_goal", target_id=goal_id,
                 details={"status": out["status"]})
    return _respond({"goal": out}, [data.get("title"), data.get("note")])


@bp.delete("/health/goals/<goal_id>")
def goals_delete(goal_id):
    user = _user(svc.TRACKING)

    def run():
        with transaction() as s:
            svc.delete_owned(s, HealthGoal, user.id, goal_id, svc.TRACKING)
    _guard(HealthGoal, goal_id, user, run)
    audit.record("health.goal.delete", actor_user_id=user.id, target_type="health_goal", target_id=goal_id)
    return jsonify({"deleted": 1})


@bp.post("/health/goals/<goal_id>/checkins")
def goals_checkin(goal_id):
    user = _user(svc.TRACKING)
    data = _body()

    def run():
        with transaction() as s:
            svc.add_checkin(s, user.id, goal_id, data)
            return svc.goal_json(s, svc._get(s, HealthGoal, user.id, goal_id))
    out = _guard(HealthGoal, goal_id, user, run)
    audit.record("health.goal.checkin", actor_user_id=user.id, target_type="health_goal", target_id=goal_id)
    return _respond({"goal": out}, data.get("note"), 201)
