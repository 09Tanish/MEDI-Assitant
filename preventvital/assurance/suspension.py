"""
The emergency stop of the whole service (SG-8). Suspended means: nobody gets reading of reports, tracking, interpretation,
scores, conversations or medical texts. What stays: recognising an emergency and the 112 and Tele-MANAS contacts, sign-in and
account security, and a person's own records: to see, correct, export and delete them.

SEP-5: a stop names MediBot, PreventVital or both. "Both" is the first choice and the only one of the server setting. Each
application has its own state: the newest entry that names it or both.

One administrator or clinician can stop the service, at once and in every environment. Starting it again needs an
administrator who is not the person who stopped it, for each application that is started. Whoever runs the server can also stop it without the database:
PREVENTVITAL_SERVICE_SUSPENDED=1.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import ApiError
from ..core.models import ROLE_ADMIN, User
from .models import ServiceControl
from .registry import APPLICATIONS, BOTH


def _latest(s: Session, application: str) -> ServiceControl | None:
    return s.scalar(select(ServiceControl).where(ServiceControl.application.in_((application, BOTH)))
                    .order_by(ServiceControl.seq.desc()).limit(1))


def stopped(s: Session, cfg: dict) -> dict[str, bool]:
    """Raises when the record cannot be read; each caller decides what that means where it is."""
    if cfg.get("SERVICE_SUSPENDED"):
        return dict.fromkeys(APPLICATIONS, True)
    return {a: (row := _latest(s, a)) is not None and row.action != "resumed" for a in APPLICATIONS}


def suspended(s: Session, cfg: dict, application: str | None = None) -> bool:
    """Is this application stopped? For a shared or unknown one: is any of them, so that a doubt closes."""
    now = stopped(s, cfg)
    return now[application] if application in now else any(now.values())


def status(s: Session, cfg: dict) -> dict:
    now, row = stopped(s, cfg), s.scalar(select(ServiceControl).order_by(ServiceControl.seq.desc()).limit(1))
    return {"suspended": any(now.values()), "applications": now, "by_server_setting": bool(cfg.get("SERVICE_SUSPENDED")),
            "last": None if row is None else {"action": row.action, "application": row.application, "reason": row.reason,
                                              "actor_user_id": row.actor_user_id, "at": row.created_at.isoformat()}}


def _resume_problem(s: Session, actor: User, application: str) -> ApiError | None:
    rows = [_latest(s, a) for a in APPLICATIONS if application in (a, BOTH)]
    closing = [r for r in rows if r is not None and r.action == "suspended"]
    if not closing:
        return ApiError(409, "not_suspended", "The service is not suspended.")
    if ROLE_ADMIN not in actor.role_names:
        return ApiError(403, "forbidden", "Only an administrator can start the service again.")
    if any(r.actor_user_id == actor.id for r in closing):
        return ApiError(403, "second_person_required", "Another administrator has to start the service again.")
    return None


def change(s: Session, actor: User, action, reason: str, application: str = BOTH) -> ServiceControl:
    if action not in ("suspend", "resume"):
        raise ApiError(400, "invalid_field", "action must be suspend or resume.", fields=["action"])
    if application not in (*APPLICATIONS, BOTH):
        raise ApiError(400, "invalid_field", "application must be both, preventvital or medibot.", fields=["application"])
    if action == "resume" and (problem := _resume_problem(s, actor, application)):
        raise problem
    new = ServiceControl(action={"suspend": "suspended", "resume": "resumed"}[action], application=application, reason=reason,
                         actor_user_id=actor.id)
    s.add(new)
    s.flush()
    return new
