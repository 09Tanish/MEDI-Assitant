"""Measurement freshness research references (Phase 20B, DQ-10 / W16).

Loads governance/phase20b_freshness_research.json. The file holds cited monitoring intervals as RESEARCH ONLY: the
loader refuses any test that carries an age limit (`max_age_days`) or `approved: true` without a named approver,
and nothing here feeds `model.freshness()`, which decides `too_old` only from an approved consuming configuration.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "governance" / "phase20b_freshness_research.json"


class FreshnessPolicyError(ValueError):
    pass


def validate(data: dict) -> dict:
    approver = (data.get("approval") or {}).get("approver")
    for tid, t in data.get("tests", {}).items():
        if t.get("max_age_days") is not None or t.get("approved"):
            if not approver or not (data.get("approval") or {}).get("approved"):
                raise FreshnessPolicyError(f"{tid}: an age limit needs a named clinical approver")
        if t.get("see") and t["see"] not in data.get("groups", {}):
            raise FreshnessPolicyError(f"{tid}: unknown group {t['see']!r}")
        for r in t.get("references", []):
            if not r.get("url") or not (r.get("quote") or r.get("paraphrase")):
                raise FreshnessPolicyError(f"{tid}: a reference needs a url and its text")
    return data


@lru_cache(maxsize=1)
def policy() -> dict:
    return validate(json.loads(PATH.read_text(encoding="utf-8")))


def reference(test_id: str | None) -> dict:
    """Cited monitoring intervals for one test, for information only. Never an expiry."""
    p = policy()
    t = p["tests"].get(test_id or "")
    if t is None:
        return {"test_id": test_id, "max_age_days": None, "approved": False, "references": [],
                "use": "no_reference_recorded"}
    refs = list(t.get("references", []))
    if t.get("see"):
        refs += p["groups"][t["see"]]["references"]
    return {"test_id": test_id, "max_age_days": t.get("max_age_days"), "approved": bool(t.get("approved")),
            "references": refs, "use": "research_reference_only", "policy_version": p["version"]}
