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
_RC_REQUIRED = ("release", "status", "display_in_release", "primary_source", "checked_on", "checked_by")
# A machine lookup proves a code exists in a release; it is never a human verification (20B).
_AUTOMATED = re.compile(r"automat|tx\.fhir\.org|clinicaltables|script|lookup|claude|llm|bot", re.I)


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
            if _AUTOMATED.search(str(ev.get("verifier"))):
                raise MappingRegistryError(f"{tid}: an automated lookup is not a named human verifier")
        checks = [(m.get("loinc"), m.get("release_check"))] + [(c.get("loinc"), c.get("release_check"))
                                                               for c in m.get("candidates", [])]
        for code, rc in checks:
            if rc is None:
                continue
            gaps = [k for k in _RC_REQUIRED if not rc.get(k)]
            if gaps or not code:
                raise MappingRegistryError(f"{tid}: release_check for {code!r} incomplete {gaps}")
            if "human" in str(rc.get("checked_by")).lower() and "not" not in str(rc.get("checked_by")).lower():
                raise MappingRegistryError(f"{tid}: a release_check is an automated lookup, not a human review")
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
    def rc_status(m):
        rcs = [m.get("release_check")] + [c.get("release_check") for c in m.get("candidates", [])]
        rcs = [r for r in rcs if r]
        if not rcs:
            return "not_checked"
        if all(r["status"] == "ACTIVE" for r in rcs) and not any(r.get("differences_from_catalogue_description")
                                                                 and any(not d.startswith("display:") for d in
                                                                         r["differences_from_catalogue_description"])
                                                                 for r in rcs):
            return "exists_active_axes_match"
        return "exists_with_differences"
    return {"version": reg["version"], "status": reg["status"], "loinc_release_checked": reg["loinc_release_checked"],
            "counts": counts,
            "release_checked": sum(1 for m in reg["mappings"] if rc_status(m) != "not_checked"),
            "mappings": [{"test_id": m["test_id"], "name": m["catalogue_name"],
                                            "category": m["category"], "loinc": m.get("loinc"),
                                            "candidates": [c["loinc"] for c in m.get("candidates", [])],
                                            "release_check": rc_status(m),
                                            "open_questions": m.get("open_questions", [])} for m in reg["mappings"]]}
