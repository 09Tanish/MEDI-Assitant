"""
The list of review items (OPT-01): filters, order, a title a person can recognise, and everything read once instead of
once per item. Who may ask is decided by the route; what an item shows is `service.item_json`, as before.

The heading, the topics and what counts as urgent come from `display`, for the list and for a single item alike.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import ApiError
from . import display, service, workflow
from .models import REVIEW_ITEM_TYPES, ReviewAssignment, ReviewDecision, ReviewItem, ReviewItemEvent

ROOT = Path(__file__).resolve().parents[2]
SORTS = ("newest", "urgent")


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
    shown = display.describe(s, items, user_id)
    facets = {"state": dict(Counter(states.values())), "kind": dict(Counter(i.item_type for i in items)),
              "topic": dict(Counter(t for i in items for t in shown[i.id]["topics"]))}
    needle = (filters.get("q") or "").casefold()
    chosen = [i for i in items
              if (not filters.get("state") or states[i.id] == filters["state"])
              and (not filters.get("kind") or filters["kind"] in (i.item_type, shown[i.id]["kind"]))
              and (not filters.get("topic") or filters["topic"] in shown[i.id]["topics"])
              and (not filters.get("assigned") or user_id in assigned.get(i.id, ()))
              and (not needle or needle in i.title.casefold() or needle in shown[i.id]["heading"].casefold())]
    if filters.get("sort") == "urgent":
        chosen.sort(key=lambda i: not shown[i.id]["urgent"])       # stable: newest first within each of the two
    more = page.sized or any(filters.values())      # for callers that ask as before, the answer is what it was
    out = [service.item_json(i, rows.get(i.id, [])) | shown[i.id] | ({"workflow_state": states[i.id]} if more else {})
           for i in page.cut(chosen)]
    return {"items": out, **page.info(), **({"facets": facets} if more else {})}
