"""Educational body explorer (Phase 22, UX-06).

Function text is quoted word for word from a stored source. A quote is returned only when that source is active, has a
review state this deployment may show, is not quarantined or retired, and still contains the exact words. Otherwise the
system says that no eligible source is available; nothing is written to fill the gap.

Grouping conditions and tests under a body system is navigation only. No patient record is read here, so no organ can be
marked as affected by a result.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.errors import ApiError
from . import anatomy

PATH = Path(__file__).with_name("body_systems.json")
NOTICE = ("General education about how the body works. It is not a picture of your body, a scan or a result, and it does "
          "not show whether anything is wrong with you.")


@lru_cache(maxsize=1)
def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def system_of(subject: str | None) -> dict | None:
    """The body system under which the page My Body lists this condition; navigation only, like the page itself."""
    from ..knowledge.passages import variants, words
    names = variants(words(subject)) if subject else set()
    for x in load()["systems"]:
        if any(frozenset(words(c.replace("_", " "))) in names for c in x["conditions"]):
            return {"id": x["id"], "name": x["name"], "map_region": x["map_region"], "illustrations": x["illustrations"][:1]}
    return None


def _norm(t: str) -> str:
    return " ".join(t.split())


def _eligible_docs(s: Session, keys: set[str]) -> dict:
    from ..knowledge.api import _visible_review_statuses
    from ..knowledge.eligibility import load_state
    from ..knowledge.models import KnowledgeDocument
    from ..knowledge.content_policy import released_documents
    from flask import current_app
    excluded = load_state().excluded
    rows = released_documents(s, current_app.extensions["preventvital"].cfg, s.scalars(select(KnowledgeDocument).where(KnowledgeDocument.doc_key.in_(keys),
                                                     KnowledgeDocument.status == "active",
                                                     KnowledgeDocument.review_status.in_(_visible_review_statuses()))))
    # Eligibility records use the corpus file id ("cdc_stroke_about"); documents use the key ("cdc/stroke-about").
    return {d.doc_key: d for d in rows
            if d.doc_key not in excluded and d.doc_key.replace("/", "_").replace("-", "_") not in excluded}


def _function(s: Session, items: list[dict]) -> list[dict]:
    from ..knowledge.models import KnowledgeChunk
    docs = _eligible_docs(s, {i["doc_key"] for i in items})
    out = []
    for i in items:
        d = docs.get(i["doc_key"])
        if d is None:
            continue
        texts = s.scalars(select(KnowledgeChunk).where(KnowledgeChunk.document_id == d.id).order_by(KnowledgeChunk.seq))
        hit = next((c for c in texts if _norm(i["quote"]) in _norm(c.text)), None)
        if hit is None:
            continue
        out.append({"quote": i["quote"], "source": {
            "doc_key": d.doc_key, "title": d.title, "organization": d.organization, "url": d.source_url,
            "publication_date": d.publication_date, "license": d.license, "review_status": d.review_status,
            "chunk_id": hit.id, "section": hit.section}})
    return out


def _anatomy(s: Session, system_id: str) -> dict | None:
    from flask import current_app
    d = anatomy.of(system_id, current_app.extensions["preventvital"].cfg["ILLUSTRATION_POLICY"])
    if d is None:
        return None
    quotes = [p["sentence"] for p in d["places"] if p["sentence"]]
    eligible = {(q["source"]["doc_key"], q["quote"]): q for q in _function(s, quotes)}
    places = []
    for p in d["places"]:
        q = p["sentence"]
        hit = eligible.get((q["doc_key"], q["quote"])) if q else None
        places.append({**{k: p[k] for k in ("id", "number", "name", "x", "y", "review_state")}, "sentence": hit,
                       "sentence_status": "available" if hit else "no_eligible_source" if q else "not_stored"})
    return {"drawing": d["drawing"], "places": places}


def systems() -> dict:
    d = load()
    return {"version": d["version"], "review_status": d["review"]["status"], "review_note": d["review"]["note"],
            "notice": NOTICE, "systems": [{k: x[k] for k in ("id", "name", "system", "map_region", "lab_tests")}
                                          for x in d["systems"]]}


def system(s: Session, system_id: str) -> dict:
    from ..health.catalogue import KINDS
    from ..knowledge.api import _profiles, _review_lookup, _visible_review_statuses
    from ..labs.catalogue import get_catalogue
    d = load()
    x = next((i for i in d["systems"] if i["id"] == system_id), None)
    if x is None:
        raise ApiError(404, "not_found", "Not found.")
    function = _function(s, x["function"])
    visible, review = set(_visible_review_statuses()), _review_lookup(s)
    profiles, _b = _profiles(s)
    conditions = []
    for cid in x["conditions"]:
        p = profiles[cid]
        n = sum(review.get(k) in visible for k in p["documents"])
        prevention = [v for v in p["dimensions"].get("prevention", {}).get("sources", [])
                      if review.get(v["doc_key"]) in visible]
        conditions.append({"condition_id": cid, "name": p["name"], "sources": n,
                           "prevention_sections": len(prevention)})
    cat = get_catalogue()
    return {"id": x["id"], "name": x["name"], "system": x["system"], "notice": NOTICE,
            "function": function,
            "anatomy": _anatomy(s, system_id),
            "function_status": "available" if function else "no_eligible_source",
            "conditions": conditions,
            "lab_tests": [{"test_id": t, "name": cat.tests[t].name} for t in x["lab_tests"]],
            "measurements": [{"kind": k, "label": KINDS[k].label} for k in x["vital_kinds"]],
            "illustrations": x["illustrations"], "vita_questions": x["vita_questions"],
            "grouping_review_status": d["review"]["status"]}
