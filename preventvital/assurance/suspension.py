"""
The emergency stop of the whole service (SG-8). Suspended means: nobody gets reading of reports, tracking, interpretation,
scores, conversations or medical texts. What stays: recognising an emergency and the 112 and Tele-MANAS contacts, sign-in and
account security, and a person's own records: to see, correct, export and delete them.

One administrator or clinician can stop the service, at once and in every environment. Starting it again needs an
administrator who is not the person who stopped it. Whoever runs the server can also stop it without the database:
PREVENTVITAL_SERVICE_SUSPENDED=1.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import ApiError
from ..core.models import ROLE_ADMIN, User
from .models import ServiceControl


def _latest(s: Session) -> ServiceControl | None:
    return s.scalar(select(ServiceControl).order_by(ServiceControl.seq.desc()).limit(1))


def suspended(s: Session, cfg: dict) -> bool:
    """Raises when the record cannot be read; each caller decides what that means where it is."""
    if cfg.get("SERVICE_SUSPENDED"):
        return True
    row = _latest(s)
    return row is not None and row.action != "resumed"


def status(s: Session, cfg: dict) -> dict:
    row = _latest(s)
    return {"suspended": suspended(s, cfg), "by_server_setting": bool(cfg.get("SERVICE_SUSPENDED")),
            "last": None if row is None else {"action": row.action, "reason": row.reason, "actor_user_id": row.actor_user_id,
                                              "at": row.created_at.isoformat()}}


def change(s: Session, actor: User, action, reason: str) -> ServiceControl:
    if action not in ("suspend", "resume"):
        raise ApiError(400, "invalid_field", "action must be suspend or resume.", fields=["action"])
    row, done = _latest(s), {"suspend": "suspended", "resume": "resumed"}[action]
    if action == "resume":
        if row is None or row.action != "suspended":
            raise ApiError(409, "not_suspended", "The service is not suspended.")
        if ROLE_ADMIN not in actor.role_names:
            raise ApiError(403, "forbidden", "Only an administrator can start the service again.")
        if row.actor_user_id == actor.id:
            raise ApiError(403, "second_person_required", "Another administrator has to start the service again.")
    new = ServiceControl(action=done, reason=reason, actor_user_id=actor.id)
    s.add(new)
    s.flush()
    return new
