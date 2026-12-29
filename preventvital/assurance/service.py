"""
Incident reporting / triage and the clinician review portal (Phase 9B).

Incidents: any signed-in user can report a safety concern; an administrator triages it. Reporting and triage never
change a model, rule, prompt or index: corrective changes go through change control (tools/change_control.py).
There is no automatic retraining anywhere in PreventVital.

Review portal: administrators or clinicians open review items (governance content only: documents, claims,
emergency guidance, mappings, rules, scores, risk models, programs, illustrations, evaluation cases); clinicians
record independent decisions with a conflict-of-interest declaration. The item creator cannot review it; one decision
per reviewer per item version; conflicted decisions are kept but excluded from consensus. Every decision needs a verified
qualification. Which consensus approves stored content is decided in assurance/dual_review.py.
"""

from __future__ import annotations

import hashlib
import json
import re
from itertools import combinations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.db import utcnow
from ..core.errors import ApiError
from ..privacy.erasure import on_account_erasure
from . import dual_review
from . import registry as reg
from .models import (INCIDENT_CATEGORIES, INCIDENT_SEVERITIES, INCIDENT_STATUSES, REVIEW_DECISIONS, REVIEW_ITEM_TYPES,
                     IncidentReport, ReviewDecision, ReviewItem, ReviewItemEvent)
from .stats import cohen_kappa

ERASED_TEXT = "[description erased with the reporter's account]"
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE = re.compile(r"(?<!\d)(\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
_PATIENT_KEYS = {"user_id", "patient_id", "email", "phone", "mobile", "name_of_patient", "date_of_birth", "dob",
                 "aadhaar", "abha", "address"}


def _text(value, field: str, limit: int, required: bool = True) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ApiError(400, "invalid_field", f"{field} is required (at most {limit} characters).", fields=[field])
    return value.strip()


def required_text(value, field: str, limit: int) -> str:
    return _text(value, field, limit) or ""


def _choice(value, field: str, allowed: tuple[str, ...]) -> str:
    if value not in allowed:
        raise ApiError(400, "invalid_field", f"{field} must be one of: {', '.join(allowed)}.", fields=[field])
    return value


# ------------------------------------------------------------------ incidents
def incident_json(r: IncidentReport, *, staff: bool = False) -> dict:
    out = {"id": r.id, "category": r.category, "reported_severity": r.reported_severity, "status": r.status,
           "capability_id": r.capability_id, "application": reg.get().application_of(r.capability_id) or "not_stated",
           "description": r.description, "created_at": r.created_at.isoformat(),
           "updated_at": r.updated_at.isoformat()}
    if staff:
        out["triage"] = r.triage
        out["has_reporter"] = r.reporter_user_id is not None
    return out


def create_incident(s: Session, user_id: str, data: dict) -> IncidentReport:
    cap = data.get("capability_id")
    if cap is not None and cap not in reg.get().capabilities:
        raise ApiError(400, "invalid_field", "Unknown capability.", fields=["capability_id"])
    row = IncidentReport(reporter_user_id=user_id, capability_id=cap,
                         category=_choice(data.get("category"), "category", INCIDENT_CATEGORIES),
                         reported_severity=_choice(data.get("reported_severity", "unsure"), "reported_severity",
                                                   INCIDENT_SEVERITIES),
                         description=_text(data.get("description"), "description", 4000), status="new")
    s.add(row)
    s.flush()
    return row


def own_incidents(s: Session, user_id: str) -> list[IncidentReport]:
    return s.scalars(select(IncidentReport).where(IncidentReport.reporter_user_id == user_id)
                     .order_by(IncidentReport.created_at.desc())).all()


def all_incidents(s: Session, status: str | None = None) -> list[IncidentReport]:
    q = select(IncidentReport).order_by(IncidentReport.created_at.desc())
    if status:
        q = q.where(IncidentReport.status == _choice(status, "status", INCIDENT_STATUSES))
    return s.scalars(q).all()


def triage_incident(s: Session, incident_id: str, staff_user_id: str, data: dict) -> IncidentReport:
    row = s.get(IncidentReport, incident_id)
    if row is None:
        raise ApiError(404, "not_found", "Not found.")
    status = _choice(data.get("status"), "status", INCIDENT_STATUSES[1:])
    hazards = data.get("linked_hazards") or []
    known = {h["id"] for h in reg.get().hazards}
    if not isinstance(hazards, list) or any(h not in known for h in hazards):
        raise ApiError(400, "invalid_field", "linked_hazards must list hazard ids from the hazard register.",
                       fields=["linked_hazards"])
    entry = {"status": status, "note": _text(data.get("note"), "note", 4000), "linked_hazards": sorted(set(hazards)),
             "by": staff_user_id, "at": utcnow().isoformat()}
    history = list((row.triage or {}).get("history", []))
    history.append(entry)
    row.triage = {"history": history, "linked_hazards": sorted({h for e in history for h in e["linked_hazards"]})}
    row.status, row.triaged_by, row.updated_at = status, staff_user_id, utcnow()
    return row


def incident_counts(s: Session) -> dict:
    rows = s.execute(select(IncidentReport.category, IncidentReport.status, func.count())
                     .group_by(IncidentReport.category, IncidentReport.status)).all()
    out: dict = {"total": 0, "by_category": {}, "by_status": {}}
    for cat, st, n in rows:
        out["total"] += n
        out["by_category"][cat] = out["by_category"].get(cat, 0) + n
        out["by_status"][st] = out["by_status"].get(st, 0) + n
    return out


@on_account_erasure
def erase_incident_descriptions(s: Session, user_id: str) -> dict:
    """The reporter's free text may contain personal data: it is erased with the account. Category, severity and
    status stay as anonymous safety records [LEGAL: retention basis to be confirmed]."""
    rows = s.scalars(select(IncidentReport).where(IncidentReport.reporter_user_id == user_id)).all()
    for r in rows:
        r.description, r.reporter_user_id = ERASED_TEXT, None
    return {"incident_reports_anonymised": len(rows)}


# ------------------------------------------------------------------ review portal
def _checksum(content: dict) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _no_patient_data(content, path: str = "content") -> None:
    if isinstance(content, dict):
        for k, v in content.items():
            if str(k).lower() in _PATIENT_KEYS:
                raise ApiError(400, "patient_data_refused", "Review items carry governance content only; remove "
                                                            "patient identifiers.", fields=[f"{path}.{k}"])
            _no_patient_data(v, f"{path}.{k}")
    elif isinstance(content, list):
        for i, v in enumerate(content):
            _no_patient_data(v, f"{path}[{i}]")
    elif isinstance(content, str) and (_EMAIL.search(content) or _PHONE.search(content)):
        raise ApiError(400, "patient_data_refused", "Review items must not contain email addresses or phone numbers.",
                       fields=[path])


def create_review_item(s: Session, user_id: str, data: dict) -> ReviewItem:
    item_type = _choice(data.get("item_type"), "item_type", REVIEW_ITEM_TYPES)
    ref = _text(data.get("ref"), "ref", 200)
    content = data.get("content")
    if not isinstance(content, dict) or not content or len(json.dumps(content)) > 200_000:
        raise ApiError(400, "invalid_field", "content must be a non-empty JSON object (under 200 kB).",
                       fields=["content"])
    _no_patient_data(content)
    required = data.get("required_reviewers", 2)
    if not isinstance(required, int) or isinstance(required, bool) or not 2 <= required <= 10:
        raise ApiError(400, "invalid_field", "required_reviewers must be between 2 and 10.",
                       fields=["required_reviewers"])
    version = (s.scalar(select(func.max(ReviewItem.version)).where(ReviewItem.item_type == item_type,
                                                                   ReviewItem.ref == ref)) or 0) + 1
    row = ReviewItem(item_type=item_type, ref=ref, version=version, title=_text(data.get("title"), "title", 300),
                     content=content, content_checksum=_checksum(content), required_reviewers=required,
                     status="open", created_by=user_id)
    s.add(row)
    s.flush()
    return row


def decisions(s: Session, item_id: str) -> list[ReviewDecision]:
    return s.scalars(select(ReviewDecision).where(ReviewDecision.item_id == item_id)
                     .order_by(ReviewDecision.created_at)).all()


def consensus(item: ReviewItem, rows: list[ReviewDecision]) -> dict:
    independent = dual_review._counted(rows, item)
    reviews = [r for r in independent if r.kind == "review"]
    counts = {d: sum(1 for r in reviews if r.decision == d) for d in REVIEW_DECISIONS}
    n = len(reviews)
    result = dual_review.state(item, rows)
    st = {"needs_adjudication": "disagreement_needs_adjudication", "awaiting_reviews": "awaiting_reviews",
          "withdrawn": "withdrawn"}.get(result, f"agreed_{result}")
    return {"state": st, "independent_decisions": n, "conflicted_decisions": len(rows) - len(independent),
            "adjudicated": len(independent) > n,
            "required_reviewers": item.required_reviewers, "counts": counts,
            "percent_agreement": round(max(counts.values()) / n, 4) if n else None,
            "note": "A consensus is a record for the owning approval workflow; it releases nothing by itself."}


def item_json(item: ReviewItem, rows: list[ReviewDecision] | None = None, *, full: bool = False,
              viewer: str | None = None) -> dict:
    """Until the reviews are complete, nobody sees what a reviewer decided: only how many have (independent reviews).
    Afterwards the person who settles a disagreement needs to see both."""
    out = {"id": item.id, "item_type": item.item_type, "ref": item.ref, "version": item.version, "title": item.title,
           "status": item.status, "content_checksum": item.content_checksum, "approves_content": item.subject_kind is not None,
           "required_reviewers": item.required_reviewers, "created_at": item.created_at.isoformat()}
    # Counted reviews, not the state: an item closed or withdrawn before both reviews were in must not show the first one
    # to the person who may have to decide on the same content again (UX-10).
    hidden = bool(rows) and sum(1 for r in dual_review._counted(rows or [], item) if r.kind == "review") < max(
        dual_review.REQUIRED, item.required_reviewers)
    if rows is not None:
        agreed = out["consensus"] = consensus(item, rows)
        if hidden:
            agreed |= {"counts": {d: 0 for d in REVIEW_DECISIONS}, "percent_agreement": None}
    if full:
        out["content"] = item.content
        out["decisions_hidden"] = hidden
        out["decisions"] = [{"reviewer_name": r.reviewer_name, "qualification": r.qualification,
                             "decision": r.decision, "comments": r.comments, "coi_declared": r.coi_declared,
                             "coi_details": r.coi_details, "at": r.created_at.isoformat(), "kind": r.kind}
                            for r in (rows or []) if not hidden or r.reviewer_user_id == viewer]
    return out


def decide(s: Session, item_id: str, user_id: str, data: dict) -> ReviewDecision:
    """One decision of one person. Name and qualification come from the verified qualification, never from the form."""
    item = dual_review.lock_item(s, item_id)
    if item.status != "open":
        raise ApiError(409, "item_closed", "This review item is closed.")
    if item.created_by == user_id:
        raise ApiError(403, "self_review_forbidden", "You cannot review an item you submitted.")
    from .workflow import check_assignment  # Phase 18B: assignments restrict who may decide

    check_assignment(s, item, user_id)
    rows = decisions(s, item_id)
    if any(r.reviewer_user_id == user_id for r in rows):
        raise ApiError(409, "already_reviewed", "You have already recorded a decision for this item version.")
    cred = dual_review.reviewer_for(s, item, user_id, rows)
    coi = data.get("coi_declared")
    if not isinstance(coi, bool):
        raise ApiError(400, "coi_declaration_required", "Declare whether you have a conflict of interest.",
                       fields=["coi_declared"])
    details = _text(data.get("coi_details"), "coi_details", 2000, required=coi)
    if data.get("content_checksum") != item.content_checksum:
        raise ApiError(409, "content_changed", "The item content you reviewed is not the current content.")
    decision = _choice(data.get("decision"), "decision", REVIEW_DECISIONS)
    kind, slot = dual_review.prepare(s, item, rows, coi=coi)
    # The reason is also needed for a yes when the decision can release something, and always to settle a disagreement.
    reasoned = decision != "approve" or item.subject_kind is not None or kind == "adjudication"
    row = ReviewDecision(item_id=item_id, reviewer_user_id=user_id, reviewer_name=cred.full_name,
                         qualification=cred.qualification, decision=decision,
                         comments=_text(data.get("comments"), "comments", 5000, required=reasoned),
                         coi_declared=coi, coi_details=details, content_checksum=item.content_checksum,
                         kind=kind, slot=slot, credential_id=cred.id, identity_key=cred.identity_key)
    s.add(row)
    s.add(ReviewItemEvent(item_id=item_id, event="decided", actor_user_id=user_id, detail={"kind": kind, "counted": slot is not None}))
    dual_review._flush(s)
    dual_review.after_decision(s, item, [*rows, row], user_id)
    return row


def reviewer_agreement(s: Session, min_shared: int = 5) -> dict:
    """Pairwise raw agreement and Cohen's kappa for reviewer pairs with at least `min_shared` common items
    (non-conflicted decisions only). Reports only what was measured."""
    rows = s.scalars(select(ReviewDecision).where(ReviewDecision.coi_declared.is_(False), ReviewDecision.kind == "review")).all()
    by_reviewer: dict[str, dict[str, str]] = {}
    for r in rows:
        by_reviewer.setdefault(r.reviewer_user_id, {})[r.item_id] = r.decision
    pairs = []
    for a, b in combinations(sorted(by_reviewer), 2):
        shared = sorted(set(by_reviewer[a]) & set(by_reviewer[b]))
        if len(shared) >= min_shared:
            p = [(by_reviewer[a][i], by_reviewer[b][i]) for i in shared]
            pairs.append({"shared_items": len(shared), "raw_agreement": round(sum(x == y for x, y in p) / len(p), 4),
                          "cohen_kappa": cohen_kappa(p)})
    return {"reviewer_pairs_measured": len(pairs), "min_shared_items": min_shared, "pairs": pairs,
            "decisions_recorded": len(rows)}
