"""
When a recorded clinical decision still counts (audit package 6, AUD-01-008). One rule for release gates and for the review
of a text: it was not made in the future, not before the thing it is about existed, and it is not older than allowed.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from .db import utcnow

CLOCK_TOLERANCE = timedelta(minutes=5)
DEFAULT_MAX_AGE_DAYS = 365  # [CLINICAL][SPEC] an engineering default; the review interval needs a clinical decision


def time_problem(decided_at: datetime | None, cfg: dict | None, *, not_before: datetime | None = None) -> str | None:
    """None, `invalid` or `expired`. A missing date is invalid."""
    now = utcnow()
    if decided_at is None or decided_at > now + CLOCK_TOLERANCE:
        return "invalid"
    if not_before is not None and decided_at < not_before - CLOCK_TOLERANCE:
        return "invalid"
    max_age = int((cfg or {}).get("CLINICAL_APPROVAL_MAX_AGE_DAYS", DEFAULT_MAX_AGE_DAYS))
    return "expired" if now - decided_at > timedelta(days=max_age) else None
