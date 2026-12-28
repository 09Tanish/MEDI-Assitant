"""
UX-06: the one visible state of a VITA answer, derived by fixed rules from the typed response. It only names what the
response already is; it never changes what is answered, refused or escalated.

    emergency   emergency or crisis help (checked first: nothing outranks it)
    refused     VITA will not answer this
    locked      what was asked for is switched off, not released or not allowed (records, consent, assessment)
    own_record  the person's own records are shown
    not_known   no source, or no record, holds an answer
    answered    answered from sources or from the application's own status
    None        a greeting or small talk: not a medical answer, so no state and no sources
"""

from __future__ import annotations

from .router import PERSONAL_MODES

STATES = ("answered", "own_record", "not_known", "refused", "emergency", "locked")
_RECORD_BLOCKS = ("personal_values", "history", "profile_gaps")


def answer_state(r: dict, *, closed: bool | None = None) -> str | None:
    """`closed`: the service's knowledge that what was asked for could not be opened (a data consent is missing, an
    assessment is not available). Unknown for an assessment (an older saved answer) counts as closed."""
    mode, status, blocks = r.get("mode"), r.get("status"), r.get("blocks") or []
    if mode == "emergency" or status == "emergency" or r.get("emergency"):
        return "emergency"
    if mode == "conversation":
        return None
    if mode == "refused" or status == "refused":
        return "refused"
    if status in ("personal_unavailable", "content_withheld") or any(
            (b.get("abstention") or {}).get("reason") == "content_not_released" for b in blocks):
        return "locked"
    if mode == "unavailable_assessment":
        return "answered" if closed is False else "locked"
    if mode in PERSONAL_MODES:
        if any(b.get("type") in _RECORD_BLOCKS for b in blocks):
            return "own_record"
        return "locked" if closed else "not_known"
    if status == "answered" and any(b.get("type") == "answer" and b.get("sentences") for b in blocks):
        return "answered"
    return "not_known"
