"""
Everything the service holds about one person, in one file (SG-10). The person asks for it with their password; it is made
at that moment, sent once and not kept. It works in every state of the service, also when functions are locked or suspended.

* Records: what the person entered, uploaded, corrected or confirmed, complete.
* Computed by the service (interpretations, scores, risks, matching): that they exist, when, by which version. Their text is
  medical interpretation, so it is left out and the file says so. [LEGAL] whether that is enough needs a legal decision.
* Assistant replies in saved VITA conversations: under the same content policy as on the page.
* Never: password, session and reset digests, second-factor secrets, storage keys.
Every table with a personal link is listed here once; tests/security/test_data_export.py fails when a new one is not.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import utcnow
from ..core.models import Base

VERSION = "data-export-1.0.0"
RECORDS = ("user_profiles", "consent_records", "data_deletion_requests", "lab_reports", "lab_observations", "lab_revisions",
           "lab_amendments", "health_observations", "health_provenance_events", "health_lifestyle_records",
           "health_history_entries", "health_family_history", "health_goals", "health_goal_checkins", "care_items",
           "program_enrollments", "program_activity_records", "dq_review_items", "dq_review_decisions", "vita_conversations",
           "vita_messages", "pilot_participants", "user_roles", "incident_reports", "reviewer_credentials")
COMPUTED = ("health_calculations", "lab_interpretations", "vital_score_snapshots", "risk_evaluations", "program_evaluations",
            "lab_extraction_jobs")
LEFT_OUT = {
    "auth_sessions": "digests of sign-in sessions; the audit list below shows the sign-ins",
    "password_reset_tokens": "digests of reset links",
    "staff_second_factors": "secrets of the second sign-in step",
    "staff_recovery_codes": "digests of recovery codes",
    "health_calculation_inputs": "links between a calculation and the records it used",
    "vital_score_inputs": "links between a score and the records it used",
    "risk_evaluation_inputs": "links between an evaluation and the records it used",
    "program_evaluation_inputs": "links between an evaluation and the records it used",
}
HIDDEN = {"user_id", "reporter_user_id", "storage_key", "content_hmac", "upload_key_hmac", "identity_key", "number_key",
          "verified_by", "triage", "triaged_by", "actor_user_id", "created_by", "granted_by", "worker_id"}
COMPUTED_FIELDS = {"id", "kind", "status", "score_status", "formula_id", "formula_version", "engine_version", "extractor_version",
                   "synthetic", "calculated_at", "evaluated_at", "created_at", "finished_at", "report_id", "observation_id"}


def _models() -> dict[str, Any]:
    return {m.local_table.name: m.class_ for m in Base.registry.mappers}    # type: ignore[attr-defined]


def _json(value):
    return value.isoformat() if isinstance(value, (datetime, date)) else value


def _rows(s: Session, model, user_id: str, only: set[str] | None = None) -> list[dict]:
    owner = getattr(model, "user_id", None) or model.reporter_user_id
    cols = [c.key for c in model.__mapper__.column_attrs if c.key not in HIDDEN and (only is None or c.key in only)]
    found: Any = s.scalars(select(model).where(owner == user_id))
    return [{k: _json(getattr(r, k)) for k in cols} for r in found]


def collect(s: Session, cfg: dict, user) -> dict:
    from ..core.models import AuditEvent
    from ..knowledge import content_policy
    from ..labs.models import LabReport
    models = _models()
    out: dict[str, Any] = {"export_version": VERSION, "made_at": utcnow().isoformat(),
                           "account": {"id": user.id, "email": user.email, "created_at": _json(user.created_at)}}
    out["records"] = {t: _rows(s, models[t], user.id) for t in RECORDS}
    if content_policy.enforced(cfg):
        for m in out["records"]["vita_messages"]:
            if m["role"] != "user":
                m["content"] = {"withheld": content_policy.STORED_TEXT, "open_it_at": "/vita"}
    out["computed_by_the_service"] = {t: _rows(s, models[t], user.id, COMPUTED_FIELDS) for t in COMPUTED}
    reports: Any = s.scalars(select(LabReport).where(LabReport.user_id == user.id, LabReport.status != "deleted"))
    out["original_files"] = [{"report_id": r.id, "file_name": r.original_filename, "address": f"/api/v1/labs/reports/{r.id}/file"}
                             for r in reports]
    out["account_events"] = [{"at": _json(e.occurred_at), "action": e.action, "outcome": e.outcome} for e in s.scalars(
        select(AuditEvent).where(AuditEvent.actor_user_id == user.id).order_by(AuditEvent.occurred_at))]
    out["notes"] = ["Computed results are listed without their text, because it is medical interpretation.",
                    "Original report files are downloaded at the addresses above while you are signed in.",
                    "Chats without an account belong to the browser, not to this account. Export them in the chat itself.",
                    "Not included: " + "; ".join(f"{t} ({why})" for t, why in LEFT_OUT.items())]
    return out
