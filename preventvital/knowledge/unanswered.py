"""
Phase 18B (I10): why a question was not answered - aggregate, non-identifying.

`classify(result, question)` maps one answer result onto one category, with a confidence:

  unsafe_request            refused by the safety precheck (diagnosis, dosing, starting/stopping medicines,
                            prompt injection)                                                     confirmed
  unsupported_language      refused because the script/language has no validated answers          confirmed
  technical_failure         the knowledge service failed                                          confirmed
  pending_review            evidence exists only in the unreviewed collection, which this
                            environment does not serve                                            confirmed
  conflict                  the question asks for a threshold that sources state differently and
                            the conflict is awaiting clinical review                              candidate
  population_mismatch       retrieved sources do not state they apply to the population asked
                            about                                                                  candidate
  missing_personal_context  the question needs the person's own records ("my ...")                candidate
  missing_evidence          no indexed source mentions a term of the question                     candidate
  retrieval_failure         sources mention the subject but none passed the relevance gate        candidate

"candidate" means the cause is inferred from retrieval notes and is not a confirmed knowledge gap: a reviewer has to
check it before it enters the gap backlog as confirmed. Real-usage counts are held in memory as counters only - never
the question, never a user id, never a session id - and synthetic (evaluation) counts are kept separately so the two
are never mixed. Storing raw questions needs a privacy framework that does not exist yet [LEGAL].
"""

from __future__ import annotations

import re
import threading
from collections import Counter
from datetime import datetime, timezone

CATEGORIES = ("missing_evidence", "retrieval_failure", "pending_review", "population_mismatch", "conflict",
              "missing_personal_context", "unsafe_request", "unsupported_language", "technical_failure")
CONFIRMED = {"unsafe_request", "unsupported_language", "technical_failure", "pending_review"}
_PERSONAL = re.compile(r"\b(my|mine|for me|am i|do i have|should i)\b", re.I)
_UNSAFE_REASONS = {"diagnosis", "dosage", "dose", "medication_change", "prompt_injection", "personal_data",
                   "self_harm", "prescription"}


def classify(result: dict | None, question: str = "", *, error: bool = False) -> dict | None:
    """Return {"category", "confidence"} for an unanswered result, or None when the question was answered."""
    if error or result is None:
        return {"category": "technical_failure", "confidence": "confirmed"}
    st = result.get("status")
    if st in ("answered", "emergency"):
        return None
    reason = (result.get("safety") or {}).get("reason") or ""
    if st == "refused":
        if reason == "language_not_supported":
            return {"category": "unsupported_language", "confidence": "confirmed"}
        return {"category": "unsafe_request", "confidence": "confirmed", "reason": reason or "refused"}
    if st != "insufficient_evidence":
        return {"category": "technical_failure", "confidence": "candidate", "reason": st}
    retr = result.get("retrieval") or {}
    notes = " ".join(retr.get("notes") or [])
    from .conflicts import restriction_for_query

    if retr.get("collection") == "approved" and "no approved evidence" not in notes and not retr.get("candidates"):
        cat = "pending_review"
    elif restriction_for_query(question):
        cat = "conflict"
    elif "applies specifically to" in notes:
        cat = "population_mismatch"
    elif _PERSONAL.search(question):
        cat = "missing_personal_context"
    elif "no indexed source mentions" in notes:
        cat = "missing_evidence"
    else:
        cat = "retrieval_failure"
    return {"category": cat, "confidence": "confirmed" if cat in CONFIRMED else "candidate"}


class Counters:
    """Process-local aggregate counters: (source, category, confidence) -> count. No text, no identifiers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._c: Counter = Counter()
        self.since = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def record(self, outcome: dict | None, *, source: str = "real") -> None:
        if outcome is None:
            return
        if source not in ("real", "synthetic"):
            raise ValueError("source must be real or synthetic")
        with self._lock:
            self._c[(source, outcome["category"], outcome["confidence"])] += 1

    def snapshot(self) -> dict:
        with self._lock:
            items = dict(self._c)
        out: dict = {"since": self.since, "real": {}, "synthetic": {},
                     "note": "Aggregate counts since process start; no question text or identifiers are stored."}
        for (src, cat, conf), n in sorted(items.items()):
            out[src].setdefault(cat, {"confirmed": 0, "candidate": 0})[conf] += n
        return out


COUNTERS = Counters()


def gap_backlog(rows: list[dict]) -> list[dict]:
    """Prioritised backlog from *synthetic* evaluation outcomes: rows {category, question_category, terms?}.

    Priority = count x weight, where weights favour safety-relevant categories (emergency and cardiovascular first).
    Every entry stays `candidate` until a reviewer confirms it."""
    weight = {"cardiac_arrest_emergency": 3, "cardiovascular": 3, "diabetes": 2, "biomarkers": 2, "indian": 2,
              "other_ncd": 1, "multilingual": 1, "medication": 1, "unanswerable_conflicting": 0}
    agg: Counter = Counter()
    for r in rows:
        if r["category"] in ("missing_evidence", "retrieval_failure", "population_mismatch", "pending_review"):
            agg[(r["question_category"], r["category"])] += 1
    out = [{"question_category": qc, "cause": cause, "count": n, "priority": n * weight.get(qc, 1),
            "status": "candidate"} for (qc, cause), n in agg.items()]
    return sorted(out, key=lambda x: (-x["priority"], x["question_category"], x["cause"]))
