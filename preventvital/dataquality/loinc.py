"""LOINC mapping assessment (Phase 20, DQ-04).

Reads `loinc_mappings.json`: each catalogue test's code is classified as verified_exact / candidate / ambiguous /
method_specific / unmapped with its evidence. Nothing here creates a code. The loader REFUSES a verified_exact entry
that lacks a LOINC release version, a named verifier, a date and an evidence source, so a mapping cannot verify
itself by editing one word. Engines keep using the existing gate (`require_verified_terminology` in the risk and
programs configuration), which stays closed while the catalogue review status is not APPROVED."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).with_name("loinc_mappings.json")
CATEGORIES = ("verified_exact", "candidate", "ambiguous", "method_specific", "unmapped")
_CODE = re.compile(r"^\d{1,7}-\d$")


class MappingRegistryError(ValueError):
    pass


def _check_digit_ok(code: str) -> bool:
    """LOINC's published mod-10 check digit. Catches typing errors only; it does not prove a code exists."""
    body, check = code.split("-")
    digits = [int(c) for c in body]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 0:
            d *= 2
            d = d - 9 if d > 9 else d
        total += d
    return (10 - total % 10) % 10 == int(check)


def validate(data: dict) -> dict:
    seen = set()
    for m in data.get("mappings", []):
        tid, cat = m.get("test_id"), m.get("category")
        if not tid or tid in seen:
            raise MappingRegistryError(f"missing or duplicate test_id: {tid!r}")
        seen.add(tid)
        if cat not in CATEGORIES:
            raise MappingRegistryError(f"{tid}: unknown category {cat!r}")
        codes = [m.get("loinc")] + [c.get("loinc") for c in m.get("candidates", [])]
        for code in filter(None, codes):
            if not _CODE.match(code) or not _check_digit_ok(code):
                raise MappingRegistryError(f"{tid}: {code!r} is not a well-formed LOINC code")
        if cat == "unmapped" and m.get("loinc"):
            raise MappingRegistryError(f"{tid}: unmapped entries carry no code")
        if cat in ("method_specific", "ambiguous") and m.get("loinc"):
            raise MappingRegistryError(f"{tid}: a {cat} entry must not pick one code")
        ev = m.get("evidence") or {}
        if cat == "verified_exact":
            missing = [k for k in ("verified_against_release", "verifier", "date", "source") if not ev.get(k)]
            if missing or not m.get("loinc"):
                raise MappingRegistryError(f"{tid}: verified_exact needs a code and evidence {missing}")
    return data


@lru_cache(maxsize=1)
def registry() -> dict:
    return validate(json.loads(PATH.read_text(encoding="utf-8")))


def mapping(test_id: str | None) -> dict:
    """The assessment for one catalogue test (or `unmapped` for an unknown one). Never invents a code."""
    for m in registry()["mappings"]:
        if m["test_id"] == test_id:
            return m
    return {"test_id": test_id, "category": "unmapped", "loinc": None, "evidence": None}


def is_verified(test_id: str | None) -> bool:
    return mapping(test_id)["category"] == "verified_exact"


def summary() -> dict:
    reg = registry()
    counts = {c: 0 for c in CATEGORIES}
    for m in reg["mappings"]:
        counts[m["category"]] += 1
    return {"version": reg["version"], "status": reg["status"], "loinc_release_checked": reg["loinc_release_checked"],
            "counts": counts, "mappings": [{"test_id": m["test_id"], "name": m["catalogue_name"],
                                            "category": m["category"], "loinc": m.get("loinc"),
                                            "candidates": [c["loinc"] for c in m.get("candidates", [])],
                                            "open_questions": m.get("open_questions", [])} for m in reg["mappings"]]}
