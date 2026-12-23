"""Age and sex from the person's own profile, for every calculation that uses them (AUD-04-004).

An age is stored as a number, so it goes out of date by itself. The server therefore records the day it was given, and
no calculation uses an age given more than 12 months ago, an age without a day, or a day in the future. The age is not
raised automatically and no date of birth is asked for: the person is asked to give the age again.

The day is kept inside the encrypted health data of the profile, so it is protected, exported and erased with it.
"""
from __future__ import annotations

from datetime import date

from ..core.db import utcnow

AGE_MAX_DAYS = 365
CURRENT, MISSING, UNDATED, OUTDATED = "current", "missing", "age_date_not_recorded", "age_given_more_than_12_months_ago"
NEEDS_UPDATE = (UNDATED, OUTDATED)
AGE_TEXT = {
    UNDATED: "It is not known when you gave this age, so it is not used. Please enter your age again.",
    OUTDATED: "You gave this age more than 12 months ago, so it is not used. Please enter your age again.",
}


def age_state(health: dict | None, today: date | None = None) -> str:
    h = health or {}
    age = h.get("age")
    if not isinstance(age, int) or isinstance(age, bool):
        return MISSING
    try:
        days = ((today or utcnow().date()) - date.fromisoformat(str(h.get("age_recorded_on")))).days
    except ValueError:
        return UNDATED
    if days < 0:            # a day in the future is an error of the clock or the data
        return UNDATED
    return OUTDATED if days > AGE_MAX_DAYS else CURRENT


def usable_age(health: dict | None, today: date | None = None) -> int | None:
    """The age, only when it may be used in a calculation today."""
    return health["age"] if age_state(health, today) == CURRENT else None


def age_input(health: dict | None) -> dict:
    """The age as a model input with status and source, in the form the readiness and assessment services use."""
    state = age_state(health)
    if state == MISSING:
        return {"status": "missing"}
    if state in NEEDS_UPDATE:
        return {"status": "not_usable", "reasons": [state], "note": AGE_TEXT[state], "source_kind": "self_reported"}
    return {"status": "available", "value": health["age"], "source_kind": "self_reported",
            "recorded_for": health["age_recorded_on"]}


def stamp_age(new: dict, old: dict | None, confirmed: bool) -> None:
    """Record the day the age was given. The same age sent again keeps its first day, because the profile is always
    saved as a whole; only a changed age or an explicit confirmation starts a new day."""
    if "age" not in new:
        return
    old = old or {}
    if not confirmed and old.get("age") == new["age"]:
        if old.get("age_recorded_on"):
            new["age_recorded_on"] = old["age_recorded_on"]
        return
    new["age_recorded_on"] = utcnow().date().isoformat()
