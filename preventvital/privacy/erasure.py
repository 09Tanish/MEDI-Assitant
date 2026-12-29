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
from datetime import timedelta
from collections.abc import Callable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core.db import utcnow
from ..core.models import (PUBLIC_REGISTRATION_ROLE, AuthSession, ConsentRecord, DataDeletionRequest, PasswordResetToken, Role,
                           StaffRecoveryCode, StaffSecondFactor, User, UserProfile, UserRole)
from . import ledger

log = logging.getLogger(__name__)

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


@consent.after_withdrawal
def _remember_withdrawal(s: Session, user_id: str, purposes: list[str]) -> None:
    """Every earlier version as well: in a backup the version that was replaced since then is still the granted one."""
    ledger.record_after_commit(s, "consent", s.scalars(select(ConsentRecord.id).where(
        ConsentRecord.user_id == user_id, ConsentRecord.purpose.in_(purposes))).all())


@ledger.after_restore("consent")
def _withdraw_again(s: Session, numbers: list[str]) -> int:
    """After a backup was restored: what was withdrawn since then is withdrawn again, with the data it covered."""
    n = 0
    for rec in ledger.present(s, ConsentRecord.id, numbers):
        if rec.status == "granted":
            n += len(consent.withdraw(s, rec.user_id, rec.purpose, "withdrawn_before_restore")["withdrawn_purposes"])
    return n


def delete_profile(s: Session, user_id: str) -> None:
    profile = s.get(UserProfile, user_id)
    if profile is not None:
        s.delete(profile)
        ledger.record_after_commit(s, "profile", [ledger.at_this_moment(user_id, utcnow())])


@ledger.after_restore("profile")
def _delete_profile_again(s: Session, numbers: list[str]) -> int:
    when = ledger.last_deleted("profile")
    back = [p for p in ledger.present(s, UserProfile.user_id, numbers) if p.created_at <= when[p.user_id]]
    for p in back:          # a profile made after the deletion is newer and stays
        s.delete(p)
    return len(back)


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
    ledger.record_after_commit(s, "account", [req.user_id])
    req.summary = {k: v for k, v in summary.items() if isinstance(v, int)}
    return summary


def due_requests(s: Session) -> list[DataDeletionRequest]:
    """Without the requests that the person took back: a restored backup still shows them as waiting."""
    taken_back = set(ledger.ids("cancel"))
    return [r for r in s.scalars(select(DataDeletionRequest).where(DataDeletionRequest.status == "scheduled",
                                                                   DataDeletionRequest.scheduled_for <= utcnow()))
            if r.id not in taken_back]


def cancel_deletion(s: Session, req: DataDeletionRequest) -> None:
    req.status = "cancelled"
    ledger.record_after_commit(s, "cancel", [req.id])


@ledger.after_restore("cancel")
def _cancel_again(s: Session, numbers: list[str]) -> int:
    rows = [r for r in ledger.present(s, DataDeletionRequest.id, numbers) if r.status == "scheduled"]
    for row in rows:
        row.status = "cancelled"
    return len(rows)


# ------------------------------------------------------------- erasures survive a restore (privacy/ledger.py)
def reapply_ledger(s: Session) -> int:
    """Erase again every account that was erased before but is present, for example after restoring a backup."""
    n = 0
    for uid in ledger.ids("account"):
        user = s.get(User, uid)
        if user is not None and user.status != "deleted":
            erase_account(s, user)
            n += 1
    return n


# --------------------------------------------------------------------------- old sign-in data in a backup (Phase 17)
# The entry is written at the moment of the change itself. Only what is clearly older than the entry is the old one.
CLEARLY = timedelta(seconds=1)


def _older(kind: str, number: str, when) -> bool:
    entry = ledger.last_deleted(kind).get(number)
    return entry is not None and when is not None and when < entry - CLEARLY


@ledger.after_restore("password")
def _old_passwords(s: Session, numbers: list[str]) -> int:
    """The password that a person replaced must not work again. They get a new one by "Forgot password"."""
    n = 0
    for user in ledger.present(s, User.id, numbers):
        if user.password_hash is not None and _older("password", user.id, user.password_changed_at or user.created_at):
            user.password_hash = None
            s.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
            n += 1
    return n


@ledger.after_restore("factor")
def _old_authenticators(s: Session, numbers: list[str]) -> int:
    """A replaced or lost authenticator app must not work again. An administrator hands out a new setup code."""
    n = 0
    for row in ledger.present(s, StaffSecondFactor.user_id, numbers):
        if _older("factor", row.user_id, row.confirmed_at):
            row.secret = row.pending_secret = row.confirmed_at = row.setup_code_hash = row.setup_expires_at = None
            s.execute(delete(StaffRecoveryCode).where(StaffRecoveryCode.user_id == row.user_id))
            s.execute(delete(AuthSession).where(AuthSession.user_id == row.user_id))
            n += 1
    return n


@ledger.after_restore("role")
def _old_roles(s: Session, numbers: list[str]) -> int:
    n, wanted = 0, set(numbers)
    for row, name in s.execute(select(UserRole, Role.name).join(Role, Role.id == UserRole.role_id)
                               .where(Role.name != PUBLIC_REGISTRATION_ROLE)).all():
        number = ledger.role_number(row.user_id, name)
        if number in wanted and _older("role", number, row.granted_at):
            s.delete(row)
            n += 1
    return n
