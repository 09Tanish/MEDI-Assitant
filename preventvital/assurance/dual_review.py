"""
Two independent clinical reviewers for one exact content (RB-2 / KL-161, KL-162).

A medical text or a clinical configuration is released in production only when a *finished dual review* of exactly that
content exists. This module is the only place that says whether it does. It adds no second portal: a review is a
`ReviewItem` with a `subject_*` link, and the decisions, credentials, assignments and events are those of the review portal.

What counts (`problem`):
  * the review was opened by the server from the stored content (never from text sent by a browser), for this kind, key,
    version and digest: any change of the content changes the digest and the approval is gone;
  * at least two decisions `approve` by two different people. Different means: different account AND different
    professional registration. Each had a verified qualification for the subject on that day, declared no conflict of
    interest, and that qualification has not been revoked since;
  * nobody who wrote, imported or submitted the content, or who verified the qualification of another reviewer of the
    same item, is among them;
  * the oldest counted decision is not older than CLINICAL_APPROVAL_MAX_AGE_DAYS, and the review was not revoked;
  * when reviewers disagreed, a third person with the same requirements settled it and wrote down why.

Nothing here has a switch, a role or a command that skips a step. A record made before this module has no subject link and
never counts. Missing or unreadable records mean "not approved". A finished review is still not a release: the clinical
release gates of the capability remain required.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, load_only

from ..core.approvals import time_problem
from ..core.db import utcnow
from ..core.environment import is_production
from ..core.errors import ApiError
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN, User
from .models import ReviewDecision, ReviewerCredential, ReviewItem, ReviewItemEvent

REQUIRED = 2
CACHE_SECONDS = 2.0         # within one database session, so that a page with many texts reads the records once
_CACHE = "pv_dual_reviews"


@dataclass(frozen=True)
class Subject:
    """One exact content that can be reviewed, read from the database by the module that owns it."""
    kind: str               # document | claim | clinical_rule | ...
    key: str
    version: int
    digest: str
    title: str
    content: dict
    authors: tuple[str, ...] = ()       # accounts that wrote, imported or submitted it


@dataclass(frozen=True)
class Kind:
    item_type: str          # the subject area a reviewer's qualification must cover (REVIEW_ITEM_TYPES)
    find: Callable[[Session, str, int | None], Subject | None]


KINDS: dict[str, Kind] = {}


def register(name: str, item_type: str, find: Callable[[Session, str, int | None], Subject | None]) -> None:
    KINDS[name] = Kind(item_type, find)


def digest_of(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ people
def _norm(text: str | None) -> str:
    return re.sub(r"[^0-9a-z]", "", (text or "").lower())


def identity_key(registration_body: str, registration_number: str) -> str:
    return hashlib.sha256(f"{_norm(registration_body)}|{_norm(registration_number)}".encode()).hexdigest()


def same_person(a: ReviewerCredential, b: ReviewerCredential) -> bool:
    """Two accounts of one person. A council written in two ways is caught by the number together with the name."""
    if a.user_id == b.user_id or (a.identity_key and a.identity_key == b.identity_key):
        return True
    return bool(a.number_key and a.number_key == b.number_key and _norm(a.full_name) == _norm(b.full_name))


def _expired_on(c: ReviewerCredential, day: str) -> bool:
    return not c.expires_on or c.expires_on < day


def usable_credential(s: Session, user_id: str, item_type: str) -> ReviewerCredential | None:
    """A verified qualification of an active clinician account for this subject area, with a recorded identity and an end."""
    user = s.get(User, user_id)
    if user is None or user.status != "active" or ROLE_CLINICIAN not in user.role_names:
        return None
    today = utcnow().date().isoformat()
    for c in s.scalars(select(ReviewerCredential).where(ReviewerCredential.user_id == user_id,
                                                        ReviewerCredential.status == "verified")
                       .order_by(ReviewerCredential.verified_at.desc())):
        # An empty scope is not "everything": the verifier has to say which subject areas the qualification covers.
        if c.identity_key and c.verified_by != user_id and not _expired_on(c, today) and item_type in (c.scope or []):
            return c
    return None


# ------------------------------------------------------------------------------------------------ state of one review
def _counted(rows: list[ReviewDecision], item: ReviewItem) -> list[ReviewDecision]:
    return [r for r in rows if r.slot is not None and not r.coi_declared and r.content_checksum == item.content_checksum]


def state(item: ReviewItem, rows: list[ReviewDecision]) -> str:
    """awaiting_reviews | needs_adjudication | approve | reject | changes_requested | withdrawn"""
    if item.revoked_at is not None:
        return "withdrawn"
    rows = _counted(rows, item)
    settled = [r for r in rows if r.kind == "adjudication"]
    reviews = [r for r in rows if r.kind == "review"]
    if len(reviews) < max(REQUIRED, item.required_reviewers):
        return "awaiting_reviews"
    votes = {r.decision for r in reviews}
    if len(votes) == 1:
        return votes.pop()
    return settled[0].decision if settled else "needs_adjudication"


def _approval_problem(item: ReviewItem, rows: list[ReviewDecision], creds: dict[str, ReviewerCredential],
                      cfg: dict) -> str | None:
    """Every rule again at the time of use, so that an altered or incomplete record does not count."""
    st = state(item, rows)
    if st != "approve":
        return {"withdrawn": "dual_approval_revoked", "needs_adjudication": "dual_approval_disputed"}.get(
            st, "dual_approval_incomplete" if st == "awaiting_reviews" else "dual_approval_rejected")
    rows, blocked = _counted(rows, item), {item.created_by, *(item.subject_authors or [])}
    used: list[ReviewerCredential] = []
    for r in rows:
        c = creds.get(r.credential_id or "")
        if c is None or c.user_id != r.reviewer_user_id or c.identity_key != r.identity_key or not r.identity_key:
            return "dual_approval_invalid"
        if c.status != "verified":
            return "reviewer_qualification_revoked"
        if _expired_on(c, r.created_at.date().isoformat()) or item.item_type not in (c.scope or []):
            return "dual_approval_invalid"
        if r.reviewer_user_id in blocked or any(same_person(c, o) for o in used):
            return "dual_approval_invalid"
        used.append(c)
    if {c.verified_by for c in used} & {c.user_id for c in used}:
        return "dual_approval_invalid"
    late = [time_problem(r.created_at, cfg, not_before=item.created_at) for r in rows]
    if "invalid" in late:
        return "dual_approval_invalid"
    return "dual_approval_expired" if "expired" in late else None


# ------------------------------------------------------------------------------------------------ use
def forget(s: Session) -> None:
    s.info.pop(_CACHE, None)


def _reviews(s: Session) -> dict:
    cached = s.info.get(_CACHE)
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    items = s.scalars(select(ReviewItem).options(load_only(
        ReviewItem.id, ReviewItem.item_type, ReviewItem.ref, ReviewItem.version, ReviewItem.content_checksum,
        ReviewItem.required_reviewers, ReviewItem.status, ReviewItem.created_by, ReviewItem.created_at, ReviewItem.subject_kind,
        ReviewItem.subject_key, ReviewItem.subject_version, ReviewItem.subject_digest, ReviewItem.subject_authors,
        ReviewItem.revoked_at)).where(ReviewItem.subject_kind.is_not(None)).order_by(ReviewItem.version.desc())).all()
    rows: dict[str, list[ReviewDecision]] = {}
    if items:
        for r in s.scalars(select(ReviewDecision).join(ReviewItem, ReviewItem.id == ReviewDecision.item_id)
                           .where(ReviewItem.subject_kind.is_not(None)).order_by(ReviewDecision.slot)):
            rows.setdefault(r.item_id, []).append(r)
    by_subject: dict[tuple, list[ReviewItem]] = {}
    for i in items:
        by_subject.setdefault((i.subject_kind, i.subject_key), []).append(i)
    out = {"items": by_subject, "rows": rows,
           "creds": {c.id: c for c in s.scalars(select(ReviewerCredential))} if items else {}}
    s.info[_CACHE] = (time.monotonic(), out)
    return out


def problem(s: Session | None, cfg: dict, kind: str, key: str, version: int, digest: str) -> str | None:
    """None when a finished dual review of exactly this content counts now; otherwise why not.

    The newest review of this content that reached a result decides. One that is still waiting does not end an earlier
    approval, so an approval can be renewed before it expires; a later rejection, dispute or withdrawal does end it."""
    if s is None or kind not in KINDS:
        return "dual_approval_unreadable"
    data = _reviews(s)
    of_subject = data["items"].get((kind, key), [])
    exact = [i for i in of_subject if (i.subject_version, i.subject_digest) == (version, digest)
             and i.item_type == KINDS[kind].item_type]
    if not exact:
        return "dual_approval_content_changed" if of_subject else "dual_approval_missing"
    for i in exact:
        why = _approval_problem(i, data["rows"].get(i.id, []), data["creds"], cfg)
        if why != "dual_approval_incomplete":
            return why
    return "dual_approval_incomplete"


# ------------------------------------------------------------------------------------------------ workflow
def _event(s: Session, item_id: str, name: str, actor: str, detail: dict | None = None) -> None:
    s.add(ReviewItemEvent(item_id=item_id, event=name, actor_user_id=actor, detail=detail or {}))


def _subject(s: Session, kind, key, version) -> Subject:
    if kind not in KINDS:
        raise ApiError(400, "invalid_field", "kind must be one of: " + ", ".join(sorted(KINDS)) + ".", fields=["kind"])
    if not isinstance(key, str) or not key or len(key) > 160:
        raise ApiError(400, "invalid_field", "key is required.", fields=["key"])
    if version is not None and (not isinstance(version, int) or isinstance(version, bool)):
        raise ApiError(400, "invalid_field", "version must be a whole number.", fields=["version"])
    sub = KINDS[kind].find(s, key, version)
    if sub is None:
        raise ApiError(404, "not_found", "There is no such content to review.")
    return sub


def open_review(s: Session, user_id: str, kind: str, key: str, version: int | None = None) -> ReviewItem:
    """Ask two reviewers for a decision on what is stored now. The person who asks cannot be one of them."""
    sub = _subject(s, kind, key, version)
    item_type, ref = KINDS[kind].item_type, f"{kind}/{key}"
    earlier = s.scalars(select(ReviewItem).where(ReviewItem.item_type == item_type, ReviewItem.ref == ref)
                        .order_by(ReviewItem.version.desc())).all()
    for i in earlier:
        if i.status != "open" or i.subject_kind is None:
            continue
        if (i.subject_version, i.subject_digest) == (sub.version, sub.digest):
            raise ApiError(409, "review_already_open", "A review of this content is already open.")
        i.status = "closed"
        _event(s, i.id, "superseded", user_id, {"reason": "the content changed"})
    row = ReviewItem(item_type=item_type, ref=ref, version=(earlier[0].version if earlier else 0) + 1, title=sub.title[:300],
                     content=sub.content, content_checksum=digest_of(sub.content), required_reviewers=REQUIRED, status="open",
                     created_by=user_id, subject_kind=kind, subject_key=key, subject_version=sub.version,
                     subject_digest=sub.digest, subject_authors=sorted({a for a in sub.authors if a}))
    s.add(row)
    _flush(s)
    _event(s, row.id, "submitted", user_id, {"subject_version": sub.version, "subject_digest": sub.digest})
    s.flush()
    return row


def _flush(s: Session) -> None:
    """Two people at the same moment: the database accepts one, and the other is asked to look again."""
    try:
        s.flush()
    except IntegrityError as exc:
        s.rollback()
        raise ApiError(409, "concurrent_change", "Somebody else recorded something for this item at the same time. "
                                                 "Load it again.") from exc
    finally:
        forget(s)


def lock_item(s: Session, item_id: str) -> ReviewItem:
    item = s.scalar(select(ReviewItem).where(ReviewItem.id == item_id).with_for_update().execution_options(populate_existing=True))
    if item is None:
        raise ApiError(404, "not_found", "Not found.")
    return item


def reviewer_for(s: Session, item: ReviewItem, user_id: str, rows: list[ReviewDecision]) -> ReviewerCredential:
    """The verified qualification with which this person may decide on this item, or a refusal."""
    if user_id == item.created_by or user_id in (item.subject_authors or []):
        raise ApiError(403, "self_review_forbidden", "You cannot review content that you wrote, imported or submitted.")
    cred = usable_credential(s, user_id, item.item_type)
    if cred is None:
        raise ApiError(403, "credential_required", "Your qualification is not verified for this subject area, or it has "
                                                   "expired. Another administrator has to verify it first.")
    others = [c for r in rows if r.credential_id and (c := s.get(ReviewerCredential, r.credential_id)) is not None]
    for a in {item.created_by, *(item.subject_authors or [])} - {None}:
        others += s.scalars(select(ReviewerCredential).where(ReviewerCredential.user_id == a)).all()
    if any(same_person(cred, o) for o in others):
        raise ApiError(403, "duplicate_reviewer", "The same person has already taken part in this item.")
    decided = [c for c in others if c.user_id in {r.reviewer_user_id for r in rows}]
    if any(c.verified_by == user_id or cred.verified_by == c.user_id for c in decided):
        raise ApiError(403, "reviewers_not_independent", "One of the reviewers verified the qualification of the other.")
    return cred


def prepare(s: Session, item: ReviewItem, rows: list[ReviewDecision], *, coi: bool) -> tuple[str, int | None]:
    """(kind of decision, place): the place is unique in the database, so that no third review can slip in."""
    if item.subject_kind is not None:
        sub = KINDS[item.subject_kind].find(s, item.subject_key or "", item.subject_version) if item.subject_kind in KINDS else None
        if sub is None or sub.digest != item.subject_digest:
            raise ApiError(409, "content_changed", "The content changed after this review was opened. Open a new review.")
    if coi:
        return "review", None          # kept as a record, never counted
    st = state(item, rows)
    if st == "awaiting_reviews":
        return "review", 1 + max((r.slot or 0 for r in rows), default=0)
    if st == "needs_adjudication":
        return "adjudication", 1 + max(r.slot or 0 for r in rows)
    raise ApiError(409, "review_finished", "This review already has its result.")


def after_decision(s: Session, item: ReviewItem, rows: list[ReviewDecision], actor: str) -> str:
    st = state(item, rows)
    if st == "needs_adjudication":
        _event(s, item.id, "disputed", actor)
    elif item.subject_kind is not None and st in ("approve", "reject", "changes_requested"):
        item.status = "closed"
        _event(s, item.id, "closed", actor, {"result": st})
    _flush(s)
    return st


def revoke(s: Session, actor: User, item_id: str, reason: str) -> ReviewItem:
    """Taking an approval back needs one person only: an administrator or a verified clinician."""
    item = lock_item(s, item_id)
    if item.subject_kind is None:
        raise ApiError(409, "not_a_content_review", "This item approves no content.")
    if ROLE_ADMIN not in actor.role_names and usable_credential(s, actor.id, item.item_type) is None:
        raise ApiError(403, "credential_required", "Your qualification is not verified for this subject area.")
    if item.revoked_at is not None:
        raise ApiError(409, "already_revoked", "This review was already withdrawn.")
    item.revoked_at, item.revoked_by, item.status = utcnow(), actor.id, "closed"
    _event(s, item.id, "revoked", actor.id, {"reason": reason})
    _flush(s)
    return item


def subject_status(s: Session, cfg: dict, kind: str, key: str, version: int | None = None) -> dict:
    sub = _subject(s, kind, key, version)
    forget(s)
    why = problem(s, cfg, kind, key, sub.version, sub.digest)
    items = _reviews(s)["items"].get((kind, key), [])
    return {"kind": kind, "key": key, "version": sub.version, "digest": sub.digest, "approved": why is None, "problem": why,
            "reviews": [{"id": i.id, "version": i.version, "subject_version": i.subject_version, "status": i.status,
                         "same_content": i.subject_digest == sub.digest} for i in items]}


def require(s: Session, cfg: dict, kind: str, key: str, version: int, digest: str) -> None:
    """Before an owning workflow marks something as approved in production."""
    forget(s)
    why = problem(s, cfg, kind, key, version, digest)
    if why:
        raise ApiError(409, why, "Two independent, verified reviewers have to approve exactly this content first.")


def publisher_name(s: Session, cfg: dict, user_id: str, item_type: str, typed: str) -> str:
    """Production records the verified name of the person who marks something as approved, never a typed one."""
    if not is_production(cfg):
        return typed
    cred = usable_credential(s, user_id, item_type)
    if cred is None:
        raise ApiError(403, "credential_required", "Your qualification is not verified for this subject area.")
    return f"{cred.full_name}, {cred.qualification}"[:200]


def history(s: Session, item_id: str) -> list[dict]:
    return [{"event": e.event, "actor_user_id": e.actor_user_id, "detail": e.detail, "at": e.created_at.isoformat()}
            for e in s.scalars(select(ReviewItemEvent).where(ReviewItemEvent.item_id == item_id)
                               .order_by(ReviewItemEvent.created_at, ReviewItemEvent.id))]


def counts(s: Session) -> dict:
    return {"content_reviews": s.scalar(select(func.count()).select_from(ReviewItem).where(ReviewItem.subject_kind.is_not(None)))}


# ------------------------------------------------------------------------------------------------ the record stays
class RecordIsFinal(RuntimeError):
    pass


def _final(_mapper, _connection, target) -> None:
    raise RecordIsFinal(f"{type(target).__name__} is history: add a new record instead of changing one")


for _model in (ReviewDecision, ReviewItemEvent):
    event.listen(_model, "before_update", _final)
    event.listen(_model, "before_delete", _final)
