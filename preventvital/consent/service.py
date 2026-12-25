"""
Consent ledger: grant, withdraw, check.

Withdrawing a purpose also withdraws purposes that depend on it and runs the
registered withdrawal handlers, which delete the data that purpose covered
(e.g. withdrawing `health_data_storage` deletes the stored health profile).
Future modules register their own handlers with `on_withdraw`.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import utcnow
from ..core.errors import ApiError
from ..core.models import ConsentRecord
from .purposes import PURPOSES, dependents_of

WithdrawHandler = Callable[[Session, str], dict]
_handlers: dict[str, list[WithdrawHandler]] = defaultdict(list)
_notes: list[Callable[[Session, str, list[str]], None]] = []        # told after each withdrawal: (s, user, purposes)


def on_withdraw(purpose: str):
    def register(fn: WithdrawHandler) -> WithdrawHandler:
        if fn not in _handlers[purpose]:
            _handlers[purpose].append(fn)
        return fn
    return register


def after_withdrawal(fn: Callable[[Session, str, list[str]], None]):
    _notes.append(fn)
    return fn


def active_records(s: Session, user_id: str) -> dict[str, ConsentRecord]:
    rows = s.scalars(select(ConsentRecord).where(ConsentRecord.user_id == user_id,
                                                 ConsentRecord.status == "granted")).all()
    return {r.purpose: r for r in rows}


def has_consent(s: Session, user_id: str, purpose: str) -> bool:
    rec = active_records(s, user_id).get(purpose)
    return rec is not None and purpose in PURPOSES and rec.notice_version == PURPOSES[purpose].version


def grant(s: Session, user_id: str, purpose_key: str, notice_version, granted) -> tuple[ConsentRecord, bool]:
    """Record an explicit grant. Returns (record, created)."""
    if granted is not True:
        raise ApiError(400, "explicit_consent_required", "Consent must be given explicitly with \"granted\": true.")
    purpose = PURPOSES.get(purpose_key)
    if purpose is None:
        raise ApiError(404, "unknown_purpose", "Unknown consent purpose.")
    if not purpose.available:
        raise ApiError(403, "purpose_unavailable", purpose.unavailable_reason or "Not available.")
    if notice_version != purpose.version:
        raise ApiError(409, "notice_version_mismatch", "The consent notice has changed. Please review it again.",
                       current_version=purpose.version)
    missing = [r for r in purpose.requires if not has_consent(s, user_id, r)]
    if missing:
        raise ApiError(409, "prerequisite_consent_missing", "Another consent is needed first.", requires=missing)
    current = active_records(s, user_id).get(purpose_key)
    if current is not None and current.notice_version == purpose.version:
        return current, False
    if current is not None:
        current.status, current.withdrawn_at, current.withdrawal_reason = "superseded", utcnow(), "new_notice_version"
    rec = ConsentRecord(user_id=user_id, purpose=purpose_key, notice_version=purpose.version, status="granted")
    s.add(rec)
    return rec, True


def withdraw(s: Session, user_id: str, purpose_key: str, reason: str = "user_withdrawal") -> dict:
    """Withdraw a purpose and its dependents; erase covered data. Returns a summary."""
    if purpose_key not in PURPOSES:
        raise ApiError(404, "unknown_purpose", "Unknown consent purpose.")
    active = active_records(s, user_id)
    if purpose_key not in active:
        raise ApiError(404, "not_granted", "This consent is not currently given.")
    now = utcnow()
    withdrawn, erased = [], {}
    for key in [purpose_key] + dependents_of(purpose_key):
        rec = active.get(key)
        if rec is None:
            continue
        rec.status, rec.withdrawn_at, rec.withdrawal_reason = "withdrawn", now, reason
        withdrawn.append(key)
        for handler in _handlers.get(key, []):
            erased.update(handler(s, user_id) or {})
    for note in _notes:
        note(s, user_id, withdrawn)
    return {"withdrawn_purposes": withdrawn, "erased": erased}


def withdraw_all(s: Session, user_id: str, reason: str) -> list[str]:
    now = utcnow()
    keys = []
    for key, rec in active_records(s, user_id).items():
        rec.status, rec.withdrawn_at, rec.withdrawal_reason = "withdrawn", now, reason
        keys.append(key)
    return keys
