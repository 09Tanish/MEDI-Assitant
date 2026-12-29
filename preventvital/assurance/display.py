"""
What the review pages need to show and sort an item (UX-10): a heading that names the thing and not only its publisher,
the topics of its source, whether it concerns an emergency or a crisis, the source itself, and the viewer's own part.
Read from what is stored; nothing here decides, approves or changes anything, and no text is made up.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ReviewAssignment, ReviewDecision, ReviewItem

# Put first for the reviewer. The emergency topics are those of the review packages (tools/build_review_packages.py;
# tests/assurance/test_review_display.py keeps the two equal), with the general warning signs and suicide prevention.
# This orders a work list only: it is not an emergency rule and no answer to a patient depends on it.
URGENT_TOPICS = frozenset({
    "cardiac_arrest", "sudden_cardiac_arrest", "cpr", "dispatcher_cpr", "bystander_cpr", "heart_attack", "stroke", "aed",
    "defibrillator", "hypoglycemia", "pulmonary_embolism", "asthma", "acute_coronary_syndrome",
    "emergency_signs", "suicide_prevention",
})
_PLAIN = {"source_document": "Source", "guideline_version": "Guideline", "terminology_term": "Term",
          "regional_form": "Translation", "illustration_mapping": "Drawing", "evidence_conflict": "Sources differ"}
_SOURCE_FIELDS = ("source_id", "title", "organization", "publication_date", "retrieval_date", "guideline_version", "license")


_sources = None          # the knowledge module hands its register in; assurance does not import it (no cycle)


def on_sources(fn):
    global _sources
    _sources = fn
    return fn


def _words(value) -> str:
    return str(value or "").replace("_", " ").replace("-", " ").strip()


def _source_of(item: ReviewItem, content: dict, by_id: dict, by_doc: dict):
    if item.subject_kind == "document":
        return by_doc.get(item.subject_key)
    ref = content.get("source_id") or (content.get("ref") if content.get("task_type") in ("source_document", "guideline_version")
                                       else None)
    return by_id.get(ref) if isinstance(ref, str) else None


def _heading(item: ReviewItem, content: dict, source) -> str:
    kind, ref, title = content.get("task_type"), content.get("ref"), content.get("title") or item.title
    if item.subject_kind == "claim":
        return str(content.get("statement") or item.title)[:160]
    if kind == "source_document" and source is not None:
        return f"{source.title} ({source.organization})"       # the task's own title is only the publisher
    if kind == "regional_form" and isinstance(ref, str):
        return f"Translation: {ref.rsplit(':', 1)[-1]} for {title}"
    if kind == "illustration_mapping":
        return f"Drawing: {_words(ref)} ({_words(title)})"
    if kind in _PLAIN:
        return f"{_PLAIN[kind]}: {_words(title) if kind == 'evidence_conflict' else title}"
    return item.title


def _urgent(item: ReviewItem, content: dict, topics: list) -> bool:
    return bool(item.item_type == "emergency_guidance" or content.get("emergency_term") or content.get("emergency_relevant")
                or content.get("type") == "emergency_action" or URGENT_TOPICS.intersection(topics))


def describe(s: Session, items, viewer: str) -> dict[str, dict]:
    """item id -> the added fields of one item. One read of each table for the whole list."""
    by_id, by_doc = {}, {}
    for src in _sources(s) if _sources else ():
        by_id[src.source_id] = src
        if src.doc_key:
            by_doc[src.doc_key] = src
    decided = set(s.scalars(select(ReviewDecision.item_id).where(ReviewDecision.reviewer_user_id == viewer)))
    assigned = set(s.scalars(select(ReviewAssignment.item_id).where(ReviewAssignment.reviewer_user_id == viewer,
                                                                    ReviewAssignment.active.is_(True))))
    out = {}
    for item in items:
        content = item.content if isinstance(item.content, dict) else {}
        src = _source_of(item, content, by_id, by_doc)
        topics = sorted({str(t) for t in [*((src.topics if src else None) or []), content.get("topic")] if t})
        source = None
        if src is not None:
            source = {k: getattr(src, k) for k in _SOURCE_FIELDS}
            source["url"] = src.url if str(src.url or "").startswith(("https://", "http://")) else None
        out[item.id] = {"heading": _heading(item, content, src), "kind": content.get("task_type") or item.subject_kind or
                        item.item_type, "topics": topics, "urgent": _urgent(item, content, topics), "source": source,
                        "mine": {"decided": item.id in decided, "assigned": item.id in assigned}}
    return out
