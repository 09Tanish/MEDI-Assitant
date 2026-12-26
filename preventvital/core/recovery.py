"""
A restored database stays closed until a recovery is finished (Phase 17, DR-02).

`tools/backup.py restore` puts an open lock into the database before the data is usable. While a lock is open, only the
recognition of an emergency, the health checks and the protection token of the pages answer; nothing else, also not
sign-in or a person's own records. The report worker stands still. The steps that open it are in operations/recovery.py.

A database that was put back in another way (a copy of the host, a snapshot) carries no lock. It is recognised when the
copies of the audit seals outside the database are newer than the database itself, and is then locked as well.
"""
from __future__ import annotations

import logging
import time

from flask import Flask
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import audit_seal
from .db import independent_session
from .models import RecoveryLock

log = logging.getLogger("preventvital.security")
CODE = "recovery_in_progress"
TEXT = ("The service was restored from a backup and is being checked. Nobody can use it yet, and nothing was changed. "
        "If this is an emergency, call 112 now. If you think about ending your life, call Tele-MANAS 14416.")
LOOK_AGAIN_SECONDS = 600


def open_lock(s: Session) -> RecoveryLock | None:
    return s.scalar(select(RecoveryLock).where(RecoveryLock.released_at.is_(None)).order_by(RecoveryLock.seq).limit(1))


def detect(s: Session, cfg: dict) -> bool:
    """Lock a database that is older than what was written down outside it. True when a new lock was made."""
    if open_lock(s) is not None or audit_seal.compare_copies(s, cfg)["status"] != "missing":
        return False
    s.add(RecoveryLock(source="detected", details={"found": "audit_seal_copies_newer_than_database"}))
    log.error("security.alert recovery_open: this database is older than the records outside it; the service is closed")
    return True


def locked(app: Flask, s: Session) -> bool:
    """Raises when the state cannot be read."""
    ext = app.extensions["preventvital"]
    now = time.monotonic()
    if now >= app.extensions.get("pv_recovery_look", 0.0):
        with independent_session(ext.db) as own:
            detect(own, ext.cfg)
        app.extensions["pv_recovery_look"] = now + LOOK_AGAIN_SECONDS
    return open_lock(s) is not None


def database_answers(s: Session) -> bool:
    """After a failed question about the lock: is the database there at all?"""
    try:
        s.rollback()
        s.execute(select(1))
        return True
    except SQLAlchemyError:
        return False
    finally:
        s.rollback()
