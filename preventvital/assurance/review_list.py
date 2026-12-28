"""
The list of review items (OPT-01): filters, order, a title a person can recognise, and everything read once instead of
once per item. Who may ask is decided by the route; what an item shows is `service.item_json`, as before.

`display_title` is a title that the project already stores for what the item is about (the title of the article or of the
illustration). Where there is none it is the title of the item. Nothing is written or worded here.
"""
from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import ApiError
from ..core.models import Base
from . import service, workflow
from .models import REVIEW_ITEM_TYPES, ReviewAssignment, ReviewDecision, ReviewItem, ReviewItemEvent

ROOT = Path(__file__).resolve().parents[2]
SORTS = ("newest", "urgent")


@lru_cache(maxsize=1)
def _document_keys() -> dict[str, str]:
    """source id -> document key, from the committed classification of the sources."""
    p = ROOT / "knowledge" / "evidence" / "evidence_classification.json"
    records = json.loads(p.read_text(encoding="utf-8"))["records"] if p.is_file() else []
    return {r["source_id"]: r["doc_key"] for r in records if r.get("doc_key")}


@lru_cache(maxsize=1)
def _illustration_titles() -> dict[str, str]:
    p = ROOT / "assets" / "illustrations" / "sources.json"
    assets = json.loads(p.read_text(encoding="utf-8"))["assets"] if p.is_file() else []
    return {a["id"]: a["title"] for a in assets if a.get("title")}


def _ref(item: ReviewItem) -> str:
    """What the item is about: a queued package task names it in its content, another item in its ref."""
    value = item.content.get("ref") if isinstance(item.content, dict) else None
    return value if isinstance(value, str) else item.ref


def _topic(item: ReviewItem) -> str | None:
    value = item.content.get("task_type") if isinstance(item.content, dict) else None
    return value if isinstance(value, str) else None


def _urgent(item: ReviewItem) -> bool:
    """Only what is recorded on the item: guidance for emergencies, or a word that is used for them."""
    return item.item_type == "emergency_guidance" or (isinstance(item.content, dict) and item.content.get("emergency_term") is True)


def _display_titles(s: Session, items: list[ReviewItem]) -> dict[str, str]:
    keys = _document_keys()
    wanted = {i.id: keys[r] for i in items if _topic(i) == "source_document" and (r := _ref(i)) in keys}
    titles: dict[str, str] = {}
    if wanted:
        docs = Base.metadata.tables["knowledge_documents"].c     # by name: assurance does not depend on knowledge
        rows = s.execute(select(docs.doc_key, docs.title).where(docs.status == "active", docs.doc_key.in_(set(wanted.values()))))
        titles = {str(key): str(title) for key, title in rows}
    out = {i: titles[k] for i, k in wanted.items() if k in titles}
    pictures = _illustration_titles()
    out |= {i.id: pictures[r] for i in items if _topic(i) == "illustration_mapping" and (r := _ref(i)) in pictures}
    return out


def asked_filters(args) -> dict:
    out = {k: args.get(k) or None for k in ("state", "kind", "topic", "assigned", "q", "sort")}
    for name, allowed in (("state", workflow.WORKFLOW_STATES), ("kind", REVIEW_ITEM_TYPES), ("assigned", ("me",)),
                          ("sort", SORTS)):
        if out[name] is not None and out[name] not in allowed:
            raise ApiError(400, "invalid_field", f"Unknown value for '{name}'.", fields=[name], allowed=list(allowed))
    for name in ("topic", "q"):
        if len(out[name] or "") > 100:
            raise ApiError(400, "invalid_field", f"'{name}' is too long.", fields=[name])
    return out


def listing(s: Session, user_id: str, filters: dict, page) -> dict:
    items = list(s.scalars(select(ReviewItem).order_by(ReviewItem.created_at.desc(), ReviewItem.id)))
    rows: dict[str, list] = {}
    for d in s.scalars(select(ReviewDecision).order_by(ReviewDecision.created_at)):
        rows.setdefault(d.item_id, []).append(d)
    events: dict[str, list] = {}
    for item_id, event in s.execute(select(ReviewItemEvent.item_id, ReviewItemEvent.event)):
        events.setdefault(item_id, []).append(event)
    assigned: dict[str, set] = {}
    for item_id, reviewer in s.execute(select(ReviewAssignment.item_id, ReviewAssignment.reviewer_user_id)
                                       .where(ReviewAssignment.active.is_(True))):
        assigned.setdefault(item_id, set()).add(reviewer)
    states = {i.id: workflow.workflow_state(s, i, rows.get(i.id, []), events=events.get(i.id, []),
                                            assigned=i.id in assigned) for i in items}
    titles = _display_titles(s, items)
    facets = {"state": dict(Counter(states.values())), "kind": dict(Counter(i.item_type for i in items)),
              "topic": dict(Counter(t for i in items if (t := _topic(i))))}
    needle = (filters.get("q") or "").casefold()
    chosen = [i for i in items
              if (not filters.get("state") or states[i.id] == filters["state"])
              and (not filters.get("kind") or i.item_type == filters["kind"])
              and (not filters.get("topic") or _topic(i) == filters["topic"])
              and (not filters.get("assigned") or user_id in assigned.get(i.id, ()))
              and (not needle or needle in i.title.casefold() or needle in titles.get(i.id, "").casefold())]
    if filters.get("sort") == "urgent":
        chosen.sort(key=lambda i: not _urgent(i))       # stable: newest first within each of the two
    more = page.sized or any(filters.values())      # for callers that ask as before, the answer is what it was
    out = [service.item_json(i, rows.get(i.id, [])) | ({
        "display_title": titles.get(i.id, i.title), "workflow_state": states[i.id], "topic": _topic(i),
        "urgent": _urgent(i), "assigned_to_me": user_id in assigned.get(i.id, ())} if more else {}) for i in page.cut(chosen)]
    return {"items": out, **page.info(), **({"facets": facets} if more else {})}
