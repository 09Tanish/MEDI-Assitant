"""Care-plan notebook service: owner-scoped create, list, change, delete, and erasure."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..consent import service as consent
from ..core.db import utcnow
from ..core.errors import ApiError
from ..health.validation import bad, text
from ..privacy import ledger
from ..privacy.erasure import on_account_erasure
from .models import KINDS, STATUSES, CareItem

PURPOSE = "care_planning"
FIELDS = {"kind", "title", "due_at", "place", "notes", "status"}
MAX_ITEMS = 500
HORIZON = timedelta(days=5 * 366)
NOTE = ("Entries are your own notes. PreventVital does not send alerts and does not decide which check-ups you need. "
        "Follow the dates your doctor or clinic gave you.")


def require_consent(s: Session, user_id: str) -> None:
    for p in ("health_data_storage", PURPOSE):
        if not consent.has_consent(s, user_id, p):
            raise ApiError(403, "consent_required", "Your permission is needed for this.", purpose=p)


def _due(v) -> datetime:
    if not isinstance(v, str) or len(v) > 40:
        raise bad("due_at must be an ISO 8601 date-time.", "due_at")
    try:
        dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError as exc:
        raise bad("due_at must be an ISO 8601 date-time.", "due_at") from exc
    if dt.tzinfo is None:
        raise bad("due_at must include a time zone.", "due_at")
    try:
        dt = dt.astimezone(timezone.utc)
    except OverflowError as exc:
        raise bad("due_at is out of range.", "due_at") from exc
    now = utcnow()
    if not now - HORIZON <= dt <= now + HORIZON:
        raise bad("due_at must be within five years of today.", "due_at")
    return dt


def _clean(data: dict, *, partial: bool, kind: str | None = None) -> dict:
    unknown = set(data) - FIELDS
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown fields.", fields=sorted(unknown))
    out: dict = {}
    if not partial:
        if data.get("kind") not in KINDS:
            raise bad(f"kind must be one of: {', '.join(KINDS)}.", "kind")
        kind = out["kind"] = data["kind"]
    elif "kind" in data:
        raise bad("kind cannot be changed.", "kind")
    if not partial or "title" in data:
        out["title"] = text(data.get("title"), "title", 160)
        if not out["title"]:
            raise bad("title is required.", "title", code="missing_fields")
    for f, n in (("place", 160), ("notes", 1000)):
        if f in data:
            out[f] = text(data[f], f, n)
    if "status" in data:
        if data["status"] not in STATUSES:
            raise bad(f"status must be one of: {', '.join(STATUSES)}.", "status")
        out["status"] = data["status"]
    if data.get("due_at"):
        out["due_at"] = _due(data["due_at"])
    elif kind != "question" and (not partial or "due_at" in data):
        raise bad("due_at is required for an appointment or a reminder.", "due_at", code="missing_fields")
    elif "due_at" in data:
        out["due_at"] = None
    return out


def item_json(i: CareItem) -> dict:
    r = i.record or {}
    return {"id": i.id, "kind": i.kind, "status": i.status, "due_at": i.due_at.isoformat() if i.due_at else None,
            "title": r.get("title"), "place": r.get("place"), "notes": r.get("notes"),
            "past_due": bool(i.due_at and i.status == "planned" and i.due_at < utcnow()), "recorded_by": "you",
            "created_at": i.created_at.isoformat(), "updated_at": i.updated_at.isoformat()}


def _get(s: Session, user_id: str, item_id: str) -> CareItem:
    i = s.scalar(select(CareItem).where(CareItem.id == item_id, CareItem.user_id == user_id))
    if i is None:
        raise ApiError(404, "not_found", "Not found.")
    return i


def create(s: Session, user_id: str, data: dict) -> CareItem:
    c = _clean(data, partial=False)
    if s.scalar(select(func.count()).select_from(CareItem).where(CareItem.user_id == user_id)) >= MAX_ITEMS:
        raise ApiError(409, "limit_reached", f"You can keep at most {MAX_ITEMS} entries. Delete some first.")
    i = CareItem(user_id=user_id, kind=c["kind"], status=c.get("status", "planned"), due_at=c.get("due_at"),
                 record={k: c.get(k) for k in ("title", "place", "notes")})
    s.add(i)
    s.flush()
    return i


def update(s: Session, user_id: str, item_id: str, data: dict) -> CareItem:
    i = _get(s, user_id, item_id)
    c = _clean(data, partial=True, kind=i.kind)
    if not c:
        raise ApiError(400, "no_changes", "Nothing to change.")
    i.record = {**(i.record or {}), **{k: c[k] for k in ("title", "place", "notes") if k in c}}
    if "status" in c:
        i.status = c["status"]
    if "due_at" in c:
        i.due_at = c["due_at"]
    s.flush()
    return i


def remove(s: Session, user_id: str, item_id: str) -> None:
    item = _get(s, user_id, item_id)
    s.delete(item)
    ledger.record_after_commit(s, "care", [item.id])


ledger.simple("care", CareItem)


def listing(s: Session, user_id: str) -> list[CareItem]:
    return list(s.scalars(select(CareItem).where(CareItem.user_id == user_id)
                          .order_by(CareItem.due_at.is_(None), CareItem.due_at, CareItem.created_at)))


def upcoming(s: Session, user_id: str, limit: int = 5) -> list[dict]:
    rows = s.scalars(select(CareItem).where(CareItem.user_id == user_id, CareItem.status == "planned",
                                            CareItem.kind != "question", CareItem.due_at >= utcnow())
                     .order_by(CareItem.due_at).limit(limit))
    return [item_json(i) for i in rows]


def erase(s: Session, user_id: str) -> dict:
    n = s.execute(delete(CareItem).where(CareItem.user_id == user_id)).rowcount
    return {"care_items": n} if n else {}


consent.on_withdraw(PURPOSE)(erase)
consent.on_withdraw("health_data_storage")(erase)
on_account_erasure(erase)
