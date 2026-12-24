"""
Data erasure.

* Withdrawing `health_data_storage` deletes the stored health profile fields.
* Account deletion (DataDeletionRequest) erases the account: profile, sessions,
  reset tokens and roles are deleted; the user row is reduced to a
  pseudonymous tombstone (id + status + timestamps, no email or password) so
  consent records and audit events remain as evidence. Whether those records
  must be kept, and for how long, is a [LEGAL] decision documented in
  docs/security/DATA_PRIVACY.md.
* Future modules (lab reports, scores, memory ...) MUST register an
  `on_account_erasure` handler that deletes their rows and stored files.
"""
from __future__ import annotations

import logging
import os
import re
from datetime import timedelta
from pathlib import Path
from collections.abc import Callable

from flask import current_app, has_app_context
from sqlalchemy import delete, event, select
from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core.db import utcnow
from ..models import (AuthSession, DataDeletionRequest, PasswordResetToken, StaffRecoveryCode, StaffSecondFactor, User,
                      UserProfile, UserRole)

log = logging.getLogger(__name__)
LEDGER_NAME = ".erased-accounts"

AccountHandler = Callable[[Session, str], dict]
_account_handlers: list[AccountHandler] = []


def on_account_erasure(fn: AccountHandler) -> AccountHandler:
    if fn not in _account_handlers:
        _account_handlers.append(fn)
    return fn


@consent.on_withdraw("health_data_storage")
def erase_health_profile(s: Session, user_id: str) -> dict:
    profile = s.get(UserProfile, user_id)
    if profile is None or profile.health_data is None:
        return {"health_profile": 0}
    profile.health_data = None
    return {"health_profile": 1}


@on_account_erasure
def _erase_core(s: Session, user_id: str) -> dict:
    counts = {
        "profile": s.execute(delete(UserProfile).where(UserProfile.user_id == user_id)).rowcount,
        "sessions": s.execute(delete(AuthSession).where(AuthSession.user_id == user_id)).rowcount,
        "reset_tokens": s.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user_id)).rowcount,
        "second_factor": sum(s.execute(delete(m).where(m.user_id == user_id)).rowcount
                             for m in (StaffRecoveryCode, StaffSecondFactor)),
        "roles": s.execute(delete(UserRole).where(UserRole.user_id == user_id)).rowcount,
    }
    return counts


def erase_account(s: Session, user: User) -> dict:
    summary: dict = {}
    summary["withdrawn_purposes"] = consent.withdraw_all(s, user.id, reason="account_deletion")
    for handler in _account_handlers:
        summary.update(handler(s, user.id) or {})
    user.email = None
    user.password_hash = None
    user.status = "deleted"
    user.deleted_at = utcnow()
    s.expire(user, ["roles"])
    return summary


def schedule_deletion(s: Session, user: User, grace_seconds: int) -> DataDeletionRequest:
    existing = s.scalar(select(DataDeletionRequest).where(DataDeletionRequest.user_id == user.id,
                                                          DataDeletionRequest.status == "scheduled"))
    if existing is not None:
        return existing
    now = utcnow()
    req = DataDeletionRequest(user_id=user.id, scope="account", status="scheduled", requested_at=now,
                              scheduled_for=now + timedelta(seconds=max(0, grace_seconds)))
    s.add(req)
    s.flush()
    return req


def execute_deletion(s: Session, req: DataDeletionRequest) -> dict:
    user = s.get(User, req.user_id)
    summary = erase_account(s, user) if user is not None and user.status != "deleted" else {}
    req.status, req.completed_at = "completed", utcnow()
    _record_after_commit(s, req.user_id)
    req.summary = {k: v for k, v in summary.items() if isinstance(v, int)}
    return summary


def due_requests(s: Session) -> list[DataDeletionRequest]:
    return list(s.scalars(select(DataDeletionRequest).where(DataDeletionRequest.status == "scheduled",
                                                            DataDeletionRequest.scheduled_for <= utcnow())))


# ------------------------------------------------------------- erasures survive a restore (Phase 24)
# A backup taken before an erasure still holds the account. The pseudonymous ids of erased accounts are therefore kept
# in a small file next to the stored reports, outside the database, and `maintenance` erases them again after a restore.
def ledger_path() -> Path | None:
    directory = current_app.extensions["preventvital"].cfg.get("LAB_STORAGE_DIR") if has_app_context() else None
    return Path(directory) / LEDGER_NAME if directory else None


def _record_after_commit(s: Session, user_id: str) -> None:
    path = ledger_path()
    if path is None:
        return

    def _write(_s):
        try:
            from ..labs.files import EncryptedFileStore
            EncryptedFileStore(path.parent).ensure_initialized()
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a") as fh:
                fh.write(user_id + "\n")
                fh.flush()
                os.fsync(fh.fileno())
        except OSError:
            log.error("an erased account could not be written to the erasure ledger")

    event.listen(s, "after_commit", _write, once=True)


def ledger_ids() -> list[str]:
    path = ledger_path()
    if path is None or not path.exists():
        return []
    return sorted({x for x in path.read_text().split() if re.fullmatch(r"[0-9a-f]{32}", x)})


def reapply_ledger(s: Session) -> int:
    """Erase again every account that was erased before but is present, for example after restoring a backup."""
    n = 0
    for uid in ledger_ids():
        user = s.get(User, uid)
        if user is not None and user.status != "deleted":
            erase_account(s, user)
            n += 1
    return n
