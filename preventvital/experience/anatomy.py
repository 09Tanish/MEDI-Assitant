"""Anatomy register (UX-05, flat explorer): numbered places on the registered drawings.

A place has the name printed on its drawing, a position in percent of the drawing and at most one sentence quoted word for
word from a stored source; nothing is written for a place without one. No place has been checked by an anatomist. A place
that is not approved is delivered only where unreviewed drawings may be shown (ILLUSTRATION_POLICY, "off" in production);
its sentence additionally passes the same source eligibility as the other quotes. No patient record is read.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).with_name("anatomy.json")
STATES = ("unreviewed", "approved")
FIELDS = {"id", "number", "name", "x", "y", "sentence", "review_state", "reviewers"}


def _text(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def validate(data: dict, systems: list[dict]) -> dict:
    """Raise ValueError for a register that cannot be trusted; nothing is repaired or filled in."""
    drawings = {x["id"]: set(x["illustrations"]) for x in systems}
    seen: set[str] = set()
    ids: set[str] = set()
    for d in data["systems"]:
        sid = d.get("system_id")
        if sid not in drawings or sid in seen:
            raise ValueError(f"anatomy register: unknown or repeated body system {sid!r}")
        seen.add(sid)
        if d.get("drawing") not in drawings[sid]:  # only the registered, licensed drawings of that body system
            raise ValueError(f"anatomy register: {sid}: drawing is not one of this body system's drawings")
        if [p.get("number") for p in d["places"]] != list(range(1, len(d["places"]) + 1)) or not d["places"]:
            raise ValueError(f"anatomy register: {sid}: places must be numbered 1, 2, 3, ...")
        for p in d["places"]:
            if set(p) != FIELDS or not _text(p["id"]) or not _text(p["name"]) or p["id"] in ids:
                raise ValueError(f"anatomy register: {sid}: place {p.get('id')!r} is incomplete or repeated")
            ids.add(p["id"])
            if not all(isinstance(p[k], (int, float)) and 0 <= p[k] <= 100 for k in ("x", "y")):
                raise ValueError(f"anatomy register: {p['id']}: position must be percent of the drawing")
            q = p["sentence"]
            if q is not None and not (isinstance(q, dict) and set(q) == {"doc_key", "quote"} and all(map(_text, q.values()))):
                raise ValueError(f"anatomy register: {p['id']}: a sentence needs a quote and its doc_key")
            who = p["reviewers"]
            if p["review_state"] not in STATES or not isinstance(who, list) or not all(map(_text, who)) \
                    or (p["review_state"] == "approved" and not who):
                raise ValueError(f"anatomy register: {p['id']}: invalid review state")
    return data


@lru_cache(maxsize=1)
def load() -> dict:
    from . import body
    return validate(json.loads(PATH.read_text(encoding="utf-8")), body.load()["systems"])


def of(system_id: str, policy: str) -> dict | None:
    """The drawing and the places of a body system that this deployment may deliver, or None."""
    d = next((i for i in load()["systems"] if i["system_id"] == system_id), None)
    if d is None:
        return None
    places = [p for p in d["places"] if p["review_state"] == "approved" or policy == "research_labelled"]
    return {"drawing": d["drawing"], "places": places} if places else None
