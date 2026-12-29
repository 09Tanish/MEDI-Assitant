"""
One lock in front of every route of the API (RB-3 / KL-164). It runs before the view, so a request that does not come from
the page meets it too. Every endpoint is in one class below; `tests/security/test_capability_access.py` fails when a new
route is not, and in production an unlisted route answers nothing (fail closed).

  ESSENTIAL    sign-in, account security, consent, privacy, deletion, export, incidents, system state. Never locked.
  OWN_RECORDS  a person sees, corrects, exports or deletes what is already stored about them. Never locked: this is
               access to existing records, without any medical reading of them.
  PUBLIC_INFO  fixed lists and the public release status. No personal data, no medical statement about a person.
  STAFF        governance work behind a staff role and the second sign-in step.
  capability   everything that produces, reads or explains health information. In production it is refused until all
               release gates of that capability have passed (assurance/gates.py).
  SELF         the routes that also recognise an emergency, and the medical texts. They stay reachable, because a message
               must always be checked for an emergency; what they may say is decided text by text in
               knowledge/content_policy.py. While the service is suspended only an emergency gets through.

This lock comes in addition to the checks inside the engines, the worker and the content policy; it replaces none.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

from flask import Flask, current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..core import recovery, release
from ..core.environment import is_production
from . import registry, suspension
from .gates import release_problem

log = logging.getLogger(__name__)
ESSENTIAL, OWN_RECORDS, PUBLIC_INFO, STAFF = "essential", "own_records", "public_info", "staff"
OPEN_CLASSES = (ESSENTIAL, OWN_RECORDS, PUBLIC_INFO, STAFF)
LABS, TRACKING, MEMORY = release.LABS, "health_tracking", "vita_conversation_memory"
MEDIBOT_MEMORY = "medibot_conversation_memory"          # SEP-5: its own gates; an approval for one opens nothing of the other
READING, SCORE, RISK = "lab_interpretation_rules", "vital_score", "health_risk_rules"
CARE, CARDIO, CHAT, ANSWERS = "preventive_program_matching", "cardiovascular_model_estimate", "medibot_general_chat", "knowledge_rag_answers"

_BY_CLASS = {
    ESSENTIAL: """health ready
        get_csrf register confirm_registration login logout me revoke_other_sessions change_password reset_request reset_password
        second_factor_state second_factor_verify second_factor_setup second_factor_setup_confirm second_factor_recovery_codes
        consent_purposes my_consents my_consent grant_consent withdraw_consent request_deletion my_deletions get_deletion cancel_deletion
        export_my_data my_audit_events report_incident my_incidents knowledge_health knowledge_ready
        pilot_status pilot_enrol pilot_withdraw""",
    OWN_RECORDS: """me_home me_trends get_profile put_profile delete_profile set_profile clear_profile settings
        list_conversations get_conv delete_conv delete_all export_conv
        list_reports get_report report_status cancel_processing report_file report_page_image observation_source_region
        report_observations report_revisions correct_observation correct_metadata delete_report confirmed_observations export_report
        dq_summary dq_observations dq_observation_history dq_amend dq_review dq_decide
        programs_enrollments programs_update_enrollment programs_delete_enrollment programs_progress
        vitals_list vitals_get vitals_correct vitals_delete
        health_lifestyle_list health_lifestyle_update health_lifestyle_delete health_history_list health_history_update
        health_history_delete health_family_history_list health_family_history_update health_family_history_delete
        goals_list goals_update goals_delete care_list care_update care_delete
        vita_conversations vita_conversation vita_rename vita_delete vita_delete_all""",
    PUBLIC_INFO: """lab_catalogue health_catalogue clinical_readiness cardio_models dq_units dq_terminology dq_references
        assurance_registry assurance_release_status assurance_dashboard""",
    LABS: "upload_report retry_processing add_observation check_unread_lines confirm_report",
    READING: """lab_interpretation lab_interpretation_history lab_interpretation_reproduce lab_card lab_report_cards lab_trends
        lab_trend lab_report_summary dq_trend compare_reports""",
    TRACKING: """health_completeness vitals_create vitals_import vitals_confirm vitals_trends vitals_calculations
        health_lifestyle_create health_history_create health_family_history_create goals_create goals_checkin care_create""",
    SCORE: "vital_score vital_score_history vital_score_domains vital_score_reproduce vital_score_readiness le8_inputs",
    RISK: "risks risks_readiness risks_history risk_evaluation risk_reproduce",
    CARE: """programs_catalogue programs_readiness programs_recommendations programs_reproduce programs_enroll
        programs_log_activity""",
    CARDIO: "cardio_assessment health_cvd_readiness",
    MEMORY: "vita_new_conversation",
    STAFF: """list_users grant_role reset_second_factor revoke_role list_audit_events research_overview
        document_intelligence_overview staff_workspace security_status service_suspension change_service_suspension""",
}
# Endpoint -> (the capability it belongs to, whether a pilot needs an enrolled participant for it)
SELF = {**{e: (CHAT, False) for e in ("chat", "symptom_check", "symptom_list", "content", "new_conversation")},
        **{e: (ANSWERS, False) for e in ("knowledge_ask", "knowledge_sources", "knowledge_source", "knowledge_chunk",
                                         "knowledge_categories", "knowledge_topics", "knowledge_topic", "body_systems",
                                         "body_system")},
        **{e: (ANSWERS, True) for e in ("vita_message", "vita_status", "vita_context", "vita_tools")}}
CLASS_OF = {name: cls for cls, names in _BY_CLASS.items() for name in names.split()}
PREFIX = "preventvital_api."
EMERGENCY_LINE = "If this is an emergency, call 112 now. If you think about ending your life, call Tele-MANAS 14416."
NOT_RELEASED = ("This function is not available. It has not been approved for use yet. Your own records are still there: you can "
                "see, export and delete them. " + EMERGENCY_LINE)
SUSPENDED = ("The service is paused for safety reasons. Your own records are still there: you can see, export and delete them. "
             + EMERGENCY_LINE)


def classify(endpoint: str) -> str | None:
    """The class or capability of an API endpoint; None when nobody has decided it."""
    name = endpoint.removeprefix(PREFIX)
    if name in SELF:
        return "self_limiting"
    # Staff routes say so in their name; the role check itself is on every one of them (tests/security/test_access_sweep.py).
    return CLASS_OF.get(name) or (STAFF if name.startswith("admin_") else None)


@release.answered_by
def capability_problem(s, cfg: dict, capability: str) -> str | None:
    """A recovery, suspension, then the release gates. Unreadable records count as closed in production."""
    try:
        if recovery.open_lock(s) is not None:       # the report worker asks here too
            return recovery.CODE
        if suspension.suspended(s, cfg, registry.get().application_of(capability)):
            return "service_suspended"
        return release_problem(s, cfg, capability)
    except Exception as exc:  # noqa: BLE001 - fail closed
        s.rollback()
        if not is_production(cfg):
            raise
        log.error("the release records could not be read (%s): %s is closed", type(exc).__name__, capability)
        return "release_status_unavailable"


def interpretation_allowed(s, cfg: dict) -> bool:
    return capability_problem(s, cfg, READING) is None


def _texts() -> list[str]:
    body = request.get_json(silent=True) if request.is_json else None
    found: list[str] = []

    def walk(v, depth=0):
        if isinstance(v, str) and v.strip():
            found.append(v[:2000])
        elif isinstance(v, (dict, list)) and depth < 4:
            for x in (v.values() if isinstance(v, dict) else v):
                walk(x, depth + 1)
    walk(body)
    return found[:20]


def _emergency(app: Flask) -> dict | None:
    """The emergency answer for something that was typed into a closed function, else None."""
    if request.endpoint == "symptom_check":
        symptoms = [x for x in _texts() if len(x) <= 100][:30]
        resp = app.extensions["medibot"].check_symptoms(symptoms, {"symptoms": [], "last_topic": None}, {}) if symptoms else {}
        return resp if resp.get("type") == "emergency" else None
    for text in _texts():
        d = app.extensions["medical_safety"].decide(text)
        if d.status == "emergency":
            return d.response
    return None


def _refuse(app: Flask, code: str, capability: str | None):
    status = 503 if code in ("service_suspended", "release_status_unavailable", recovery.CODE) else 403
    out: dict = {"error": {"service_suspended": SUSPENDED, recovery.CODE: recovery.TEXT}.get(code, NOT_RELEASED), "code":
           "capability_not_released" if status == 403 and code != "pilot_participants_only" else code,
           "reason": code, "capability": capability}
    if request.method in ("POST", "PUT", "PATCH"):
        found = _emergency(app)
        if found:
            out["emergency"], out["error"] = found, found.get("text") or EMERGENCY_LINE
    resp = jsonify(out)
    resp.status_code = status
    resp.headers["Cache-Control"] = "no-store"
    return resp


# Further rules (session, cfg, capability, needs a participant) -> refusal code. They can only close; see pilot/service.py.
_rules: list[Callable[[Session, dict, str, bool], str | None]] = []


def on_access(fn):
    if fn not in _rules:
        _rules.append(fn)
    return fn


def _rule_problem(s: Session, cfg: dict, capability: str, participant: bool) -> str | None:
    return next((why for rule in _rules if (why := rule(s, cfg, capability, participant))), None)


IN_RECOVERY = ("health", "ready", "get_csrf", "_metrics")            # everything else is closed; ANONYMOUS answers emergencies only
ANONYMOUS = ("chat", "symptom_check")


def _recovery(app: Flask, name: str):
    """The refusal while a restored database is being checked (core/recovery.py), else None."""
    from ..core.db import get_session
    s = get_session()
    try:
        closed = recovery.locked(app, s)
        s.rollback()
    except SQLAlchemyError as exc:
        if not recovery.database_answers(s):
            return None         # no database: nothing can be shown from it, and the emergency answers need none
        log.error("the state of the recovery could not be read (%s): the service is closed", type(exc).__name__)
        closed = True
    if not closed or (name in ANONYMOUS and _emergency(app) is not None):
        return None
    return _refuse(app, recovery.CODE, None)


def check_request(app: Flask, endpoint: str | None = None):
    """None when the request may go on, else the refusal. `endpoint`: the route whose lock is asked about, for an answer that
    combines several (experience/combined.py); by default the one of this request."""
    endpoint = endpoint or request.endpoint
    if not request.path.startswith("/api/") or endpoint is None or request.method == "OPTIONS":
        return None
    from ..core.db import get_session
    cfg, name = app.extensions["preventvital"].cfg, endpoint.removeprefix(PREFIX)
    if name not in IN_RECOVERY:
        refused = _recovery(app, name)
        if refused is not None:
            return refused
    cls = classify(endpoint)
    if cls in OPEN_CLASSES:
        return None
    if cls is None:
        if not is_production(cfg):
            return None             # the test that every route is listed fails instead
        log.error("the API route %s has no access class: refused", endpoint)
        return _refuse(app, "route_not_classified", None)
    if cls == "self_limiting":
        capability, participant = SELF[name]
        try:
            s = get_session()
            stop = suspension.suspended(s, cfg, registry.get().application_of(capability))
            why = "service_suspended" if stop else _rule_problem(s, cfg, capability, participant)
            s.rollback()
        except Exception as exc:  # noqa: BLE001 - an emergency answer never depends on the database; content stays withheld
            log.error("the suspension state could not be read (%s)", type(exc).__name__)
            why = None
        if why is None or (request.method == "POST" and _emergency(app) is not None):
            return None
        return _refuse(app, why, capability)
    s = get_session()
    why = capability_problem(s, cfg, cls) or _rule_problem(s, cfg, cls, True)
    s.rollback()
    return _refuse(app, why, cls) if why else None


def init_access(app: Flask) -> None:
    @app.before_request
    def _capability_lock():
        return check_request(current_app)
