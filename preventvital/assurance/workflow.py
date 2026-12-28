"""
Phase 18B (I12): clinical evidence review workflow on top of the Phase 9B review portal.

The review portal (review_items / review_decisions) stays the single place where clinicians record decisions; this
module adds what an evidence review queue needs around it, without a second approval mechanism:

  reviewer credentials  a clinician's qualification, verified by a *different* administrator account, with scope
                        (which item types), an end date and the entry in the professional register; revocable. Without
                        one nobody decides on anything
  assignments           an administrator assigns open items to credentialed reviewers (never to the submitter);
                        once an item has assignments, only its assigned reviewers may decide on it
  events                append-only history (assigned, unassigned, retired, closed)
  workflow state        derived, never stored: Pending, Assigned, Under review, Approved, Revision required,
                        Rejected, Retired. "Approved" means the item's independent reviewers all approved the exact
                        content version (checksum); assurance/dual_review.py says whether it approves stored content:
                        release gates (assurance.gates) are still required for any capability release.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from ..core.db import utcnow
from ..core.errors import ApiError
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN, User
from .dual_review import forget, identity_key, same_person, usable_credential
from .models import (
    REVIEW_ITEM_TYPES,
    ReviewAssignment,
    ReviewDecision,
    ReviewerCredential,
    ReviewItem,
    ReviewItemEvent,
)
from .service import _text, consensus, decisions, required_text

WORKFLOW_STATES = ("pending", "assigned", "under_review", "approved", "revision_required", "rejected", "retired")


def _user(s, user_id: str) -> User:
    u = s.get(User, user_id)
    if u is None or u.status != "active":
        raise ApiError(404, "not_found", "No such active user.")
    return u


active_credential = usable_credential       # one rule: assurance/dual_review.py
MAX_VALID_DAYS = 366    # [CLINICAL][SPEC] an engineering limit: a qualification is looked up again at least once a year


def verify_credential(s, admin_user_id: str, data: dict) -> ReviewerCredential:
    reviewer_id = _text(data.get("user_id"), "user_id", 32)
    if reviewer_id == admin_user_id:
        raise ApiError(403, "self_verification_forbidden", "A reviewer's qualification must be verified by another "
                                                           "administrator.")
    if ROLE_ADMIN not in _user(s, admin_user_id).role_names:
        raise ApiError(403, "forbidden", "Only administrators verify reviewer qualifications.")
    if ROLE_CLINICIAN not in _user(s, reviewer_id).role_names:
        raise ApiError(400, "not_a_clinician", "Only clinician accounts can hold reviewer credentials.")
    scope = data.get("scope")
    if not isinstance(scope, list) or not scope or any(t not in REVIEW_ITEM_TYPES for t in scope):
        raise ApiError(400, "invalid_field", "scope must list the review item types that the qualification covers.",
                       fields=["scope"])
    today = utcnow().date()
    try:
        expires = date.fromisoformat(data.get("expires_on") or "")
    except (TypeError, ValueError):
        expires = None
    if expires is None or not today < expires <= today + timedelta(days=MAX_VALID_DAYS):
        raise ApiError(400, "invalid_field", "expires_on is required: YYYY-MM-DD, after today and within one year.",
                       fields=["expires_on"])
    body = required_text(data.get("registration_body"), "registration_body", 200)
    number = required_text(data.get("registration_number"), "registration_number", 100)
    if not any(ch.isdigit() for ch in number):
        raise ApiError(400, "invalid_field", "registration_number must be the number in the professional register.",
                       fields=["registration_number"])
    row = ReviewerCredential(user_id=reviewer_id, qualification=_text(data.get("qualification"), "qualification", 200),
                             registration_body=body, verification_ref=_text(data.get("verification_ref"), "verification_ref", 300),
                             scope=sorted(set(scope)), status="verified", verified_by=admin_user_id,
                             expires_on=expires.isoformat(), full_name=_text(data.get("full_name"), "full_name", 200),
                             identity_key=identity_key(body, number), number_key=identity_key("", number))
    for other in s.scalars(select(ReviewerCredential).where(ReviewerCredential.user_id != reviewer_id)):
        if same_person(row, other):
            raise ApiError(409, "identity_already_registered", "This professional registration belongs to another account. "
                                                               "One person reviews with one account.")
    s.add(row)
    s.flush()
    forget(s)
    return row


def revoke_credential(s, admin_user_id: str, credential_id: str, reason: str) -> ReviewerCredential:
    row = s.get(ReviewerCredential, credential_id)
    if row is None:
        raise ApiError(404, "not_found", "Not found.")
    row.status, row.revoked_reason = "revoked", _text(reason, "reason", 300)
    s.flush()
    forget(s)
    return row


def _event(s, item_id: str, event: str, actor: str, detail: dict | None = None) -> ReviewItemEvent:
    row = ReviewItemEvent(item_id=item_id, event=event, actor_user_id=actor, detail=detail or {})
    s.add(row)
    s.flush()
    return row


def assign(s, admin_user_id: str, item_id: str, reviewer_user_id: str) -> ReviewAssignment:
    item = s.get(ReviewItem, item_id)
    if item is None:
        raise ApiError(404, "not_found", "Not found.")
    if item.status != "open":
        raise ApiError(409, "item_closed", "Closed or retired items cannot be assigned.")
    if reviewer_user_id in (item.created_by, admin_user_id):
        raise ApiError(403, "self_review_forbidden", "Items cannot be assigned to their submitter or to the assigner.")
    if active_credential(s, reviewer_user_id, item.item_type) is None:
        raise ApiError(400, "credential_required", "The reviewer has no verified, unexpired qualification covering "
                                                   "this item type.")
    row = s.scalar(select(ReviewAssignment).where(ReviewAssignment.item_id == item_id,
                                                  ReviewAssignment.reviewer_user_id == reviewer_user_id))
    if row is None:
        row = ReviewAssignment(item_id=item_id, reviewer_user_id=reviewer_user_id, assigned_by=admin_user_id)
        s.add(row)
    row.active = True
    _event(s, item_id, "assigned", admin_user_id, {"reviewer_user_id": reviewer_user_id})
    s.flush()
    return row


def unassign(s, admin_user_id: str, item_id: str, reviewer_user_id: str) -> None:
    row = s.scalar(select(ReviewAssignment).where(ReviewAssignment.item_id == item_id,
                                                  ReviewAssignment.reviewer_user_id == reviewer_user_id))
    if row is None or not row.active:
        raise ApiError(404, "not_found", "No active assignment.")
    row.active = False
    _event(s, item_id, "unassigned", admin_user_id, {"reviewer_user_id": reviewer_user_id})


def retire(s, actor_user_id: str, item_id: str, reason: str) -> ReviewItem:
    item = s.get(ReviewItem, item_id)
    if item is None:
        raise ApiError(404, "not_found", "Not found.")
    item.status = "closed"
    if item.subject_kind is not None and item.revoked_at is None:       # a retired review no longer approves anything
        item.revoked_at, item.revoked_by = utcnow(), actor_user_id
        forget(s)
    _event(s, item_id, "retired", actor_user_id, {"reason": _text(reason, "reason", 500), "at": utcnow().isoformat()})
    return item


def check_assignment(s, item: ReviewItem, user_id: str) -> None:
    """Called by service.decide: once an item has assignments, only its assigned reviewers decide."""
    assigned = s.scalars(select(ReviewAssignment).where(ReviewAssignment.item_id == item.id,
                                                        ReviewAssignment.active.is_(True))).all()
    if assigned and user_id not in {a.reviewer_user_id for a in assigned}:
        raise ApiError(403, "not_assigned", "This item is assigned to other reviewers.")


def workflow_state(s, item: ReviewItem, rows: list[ReviewDecision] | None = None, *,
                   events: list[str] | None = None, assigned: bool | None = None) -> str:
    """`events` and `assigned`: what a list has already read for all its items; else read here."""
    if events is None:
        events = s.scalars(select(ReviewItemEvent.event).where(ReviewItemEvent.item_id == item.id)).all()
    if "retired" in events:
        return "retired"
    rows = rows if rows is not None else decisions(s, item.id)
    c = consensus(item, rows)["state"]
    if item.revoked_at is not None:
        return "retired"
    if c == "agreed_approve":
        return "approved"
    if c == "agreed_reject":
        return "rejected"
    if c == "agreed_changes_requested":
        return "revision_required"
    if rows:
        return "under_review"
    if assigned is None:
        assigned = bool(s.scalar(select(ReviewAssignment.id).where(ReviewAssignment.item_id == item.id,
                                                                   ReviewAssignment.active.is_(True))))
    return "assigned" if assigned else "pending"


def approved_review(s, item_type: str, ref: str) -> dict:
    """The approval object other workflows (guideline activation, quarantine release, snapshot activation) need.

    Only the latest version of (item_type, ref) counts; every counted decision must come from a reviewer with a
    verified credential at the time of the check."""
    item = s.scalar(select(ReviewItem).where(ReviewItem.item_type == item_type, ReviewItem.ref == ref)
                    .order_by(ReviewItem.version.desc()))
    if item is None:
        return {"approved": False, "review_ref": None, "reason": "no review item"}
    rows = decisions(s, item.id)
    state = workflow_state(s, item, rows)
    verified = [r for r in rows if r.decision == "approve" and not r.coi_declared and r.identity_key
                and active_credential(s, r.reviewer_user_id, item.item_type) is not None]
    ok = state == "approved" and len(verified) >= item.required_reviewers
    return {"approved": ok, "review_ref": f"{item.item_type}:{item.ref}:v{item.version}",
            "reviewers": sorted(r.reviewer_user_id for r in verified), "state": state,
            "content_checksum": item.content_checksum,
            "reason": None if ok else "not approved by enough credentialed independent reviewers"}


def queue_stats(s) -> dict:
    items = s.scalars(select(ReviewItem)).all()
    by_state = {k: 0 for k in WORKFLOW_STATES}
    by_type: dict[str, dict[str, int]] = {}
    for it in items:
        st = workflow_state(s, it)
        by_state[st] += 1
        by_type.setdefault(it.item_type, {k: 0 for k in WORKFLOW_STATES})[st] += 1
    creds = s.scalars(select(ReviewerCredential).where(ReviewerCredential.status == "verified")).all()
    return {"items": len(items), "by_state": by_state, "by_type": by_type, "verified_reviewers": len(
        {c.user_id for c in creds}), "generated_at": utcnow().isoformat(),
        "note": "Counts from the live review queue. 'approved' records reviewer consensus on one content version; "
                "it does not release any capability (release gates remain required)."}


def _task_content(task: dict) -> dict:
    return {k: v for k, v in task.items() if k not in ("review_status", "priority")}


def enqueue_package_tasks(s, user_id: str, tasks: list[dict]) -> dict:
    """Load generated review-package tasks into the review queue, idempotently.

    A task whose latest review item already carries the same content checksum is skipped. When the task content has
    changed, a new item version is created and the older open version is retired as stale, so reviewers never decide
    on content that no longer matches the corpus. Nothing is approved here."""
    from .service import _checksum, create_review_item

    created, unchanged, superseded = 0, 0, 0
    for t in tasks:
        content = _task_content(t)
        item_type, ref = t["assurance_item_type"], t["task_id"][:200]
        latest = s.scalar(select(ReviewItem).where(ReviewItem.item_type == item_type, ReviewItem.ref == ref)
                          .order_by(ReviewItem.version.desc()).limit(1))
        if latest is not None and latest.content_checksum == _checksum(content):
            unchanged += 1
            continue
        if latest is not None and latest.status == "open":
            retire(s, user_id, latest.id, "stale: review package content changed")
            superseded += 1
        create_review_item(s, user_id, {"item_type": item_type, "ref": ref, "title": t["title"][:300] or ref,
                                        "content": content})
        created += 1
    return {"created": created, "unchanged": unchanged, "retired_as_stale": superseded}


def stale_items(s, tasks: list[dict]) -> list[dict]:
    """Open review items whose content no longer matches the current generated package (staleness detection)."""
    from .service import _checksum

    current = {(t["assurance_item_type"], t["task_id"][:200]): _checksum(_task_content(t)) for t in tasks}
    out = []
    for it in s.scalars(select(ReviewItem).where(ReviewItem.status == "open")).all():
        want = current.get((it.item_type, it.ref))
        if want is not None and want != it.content_checksum:
            out.append({"id": it.id, "item_type": it.item_type, "ref": it.ref, "version": it.version})
        elif want is None and ":" in it.ref and it.ref.split(":", 1)[0] in _PACKAGE_TASK_TYPES:
            out.append({"id": it.id, "item_type": it.item_type, "ref": it.ref, "version": it.version,
                        "reason": "task no longer in the package"})
    return out


_PACKAGE_TASK_TYPES = ("evidence_conflict", "source_document", "guideline_version", "terminology_term",
                       "regional_form", "illustration_mapping")
