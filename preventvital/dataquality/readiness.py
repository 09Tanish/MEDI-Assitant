"""Readiness interface (DQ-13): may this confirmed result be used by this operation?

Readiness can only REMOVE an input or annotate it. It never adds an input, never approves a configuration and
never overrides a clinical release gate: every engine still applies its own consent, approval and configuration
checks first. Emergency detection does not go through this module at all (it runs first, on the raw message),
and laboratory critical notices are always computed over ALL confirmed results, before any readiness filter.

Reason codes (one or more per excluded input):
  eligible, missing_observation, unconfirmed, unknown_test_identity, unverified_unit_conversion,
  incompatible_method, conflicting_records, duplicate_record, excluded_by_user_review, insufficient_provenance,
  missing_consent, missing_clinical_approval
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..labs.catalogue import get_catalogue
from . import units as U

READINESS_VERSION = "dq-readiness-1.0.0"
OPERATIONS = {
    # operation: (filters inputs?, requires a verified unit relation to the catalogue canonical unit?)
    "lab_interpretation": (False, False),   # one result vs the range printed on ITS OWN report: annotate only
    "vital_score": (True, True),
    "health_risk": (True, True),
    "preventive_programs": (True, True),
    "vita_context": (False, False),         # the user's own records are shown with data-quality annotations
    "patient_analytics": (True, False),     # report statistics: duplicates counted once, conflicts flagged
    "trend_chart": (True, False),           # see compatibility.series
    "cardiovascular_model": (True, True),   # Phase 23: published-model inputs (registry models; none approved)
}
REASONS = ("eligible", "missing_observation", "unconfirmed", "unknown_test_identity", "unverified_unit_conversion",
           "incompatible_method", "conflicting_records", "duplicate_record", "excluded_by_user_review",
           "insufficient_provenance", "missing_consent", "missing_clinical_approval")


def unit_relation(test_id: str | None, unit: str | None) -> str:
    """How a confirmed result's unit relates to the catalogue's canonical unit for that test."""
    test = get_catalogue().tests.get(test_id or "")
    if test is None:
        return "unknown_test"
    if not unit:
        return "missing_unit"
    status, _, _ = U.classify_pair(unit, test.canonical_unit)
    if status in (U.IDENTICAL, U.CONVERTED):
        return "verified"
    cat_a, cat_b = get_catalogue().resolve_unit(unit), test.canonical_unit
    if cat_a == cat_b:
        return "verified"  # catalogue spelling of the same unit (e.g. mIU/L listed as a µIU/mL alias)
    return "unverified"


def assess_row(row: dict, operation: str, exclusions: dict[str, str]) -> list[str]:
    """Reason codes that make a confirmed_history row ineligible for `operation` (empty list = eligible)."""
    filters, needs_unit = OPERATIONS[operation]
    reasons: list[str] = []
    if not row.get("observation_id"):
        return ["missing_observation"]
    if not row.get("test_id"):
        reasons.append("unknown_test_identity")
    ex = exclusions.get(row["observation_id"])
    if ex:
        reasons.append(ex)
    if needs_unit and row.get("test_id") and unit_relation(row.get("test_id"), row.get("unit")) != "verified":
        reasons.append("unverified_unit_conversion")
    return reasons if filters else []


def filter_rows(s: Session, user_id: str, rows: list[dict], operation: str) -> tuple[list[dict], dict]:
    """Split engine input rows into (eligible rows, data-quality report). Rows are returned unchanged."""
    if operation not in OPERATIONS:
        raise ValueError(f"unknown operation {operation!r}")
    from . import service
    exclusions = service.groups_and_exclusions(s, user_id)[1] if rows else {}
    kept, excluded = [], []
    for r in rows:
        reasons = assess_row(r, operation, exclusions)
        if reasons:
            excluded.append({"observation_id": r.get("observation_id"), "test_id": r.get("test_id"),
                             "reasons": reasons})
        else:
            kept.append(r)
    report = {"interface_version": READINESS_VERSION, "operation": operation, "considered": len(rows),
              "eligible": len(kept), "excluded": excluded,
              "note": "Data quality decides only whether a confirmed result can be relied on; it says nothing "
                      "about health. Excluded results are kept and can be reviewed on the Data quality page."}
    return kept, report


def annotate(s: Session, user_id: str, rows: list[dict]) -> dict[str, dict]:
    """observation id -> {status, reasons} for display-only consumers (VITA, interpretation)."""
    from . import service
    exclusions = service.groups_and_exclusions(s, user_id)[1] if rows else {}
    out = {}
    for r in rows:
        oid = r.get("observation_id")
        reasons = []
        if oid in exclusions:
            reasons.append(exclusions[oid])
        if r.get("test_id") and unit_relation(r.get("test_id"), r.get("unit")) == "unverified":
            reasons.append("unit_differs_from_catalogue_unit_conversion_not_verified")
        out[oid] = {"status": "needs_review" if reasons else "no_issue_detected", "reasons": reasons}
    return out
