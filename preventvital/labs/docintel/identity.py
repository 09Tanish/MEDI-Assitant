"""
Biomarker identity classes over the existing catalogue (OCR-08).

The catalogue maps printed names to tests (exact alias, OCR variant, fuzzy). This module adds the distinctions that
must never be lost, found in the Phase 21 audit: fuzzy matching mapped "VLDL Cholesterol" to LDL, "Non-HDL
Cholesterol" to HDL and "Vitamin D3" to total 25-OH vitamin D. A qualifier printed in the name that the catalogue
alias does not contain blocks the mapping; the original wording is always kept.

Classes
  exact             catalogue alias matched exactly, or every printed word explained by one test (two names of the same
                    test, specimen, method), and no blocking qualifier
  candidate         matched approximately (OCR variant or fuzzy): needs review
  method_dependent  identity depends on a method printed in the name (e.g. LDL direct vs calculated)
  ambiguous         more than one catalogue test could be meant
  unsupported       not a catalogue test, or blocked by a qualifier: kept as printed, never scored
"""
from __future__ import annotations

import re

from ..catalogue import Mapping

# Words that change WHAT was measured. If one appears in the printed name but not in the matched alias,
# the mapping is refused (the test is kept as unsupported).
_BLOCKING = [
    (r"\bv\s*ldl\b|\bvldl\b", "vldl"), (r"\bnon[\s\-]*hdl\b", "non_hdl"), (r"\bratio\b", "ratio"),
    (r"\burine\b|\burinary\b|\bcsf\b|\bfluid\b|\bstool\b", "specimen"), (r"\brandom\b|\brbs\b", "random"),
    (r"\bpost\s*-?\s*prandial\b|\bpp\b|\bppbs\b", "post_prandial"), (r"\bfree\b|\bft[34]\b", "free"),
    (r"\bd2\b|\bd3\b|\b1,?25\b", "vitamin_d_fraction"), (r"\bclearance\b|\begfr\b", "clearance"),
    (r"\bidl\b", "idl"), (r"\bcreatine\b", "creatine"),
    (r"\bmean\s+corpuscular\b|\bmch\b|\bmchc\b", "red_cell_index"), (r"\bestimated\s+average\b|\beag\b", "derived"),
    (r"\bindirect\b|\bdirect\s+bilirubin\b|\bbilirubin\b", "bilirubin"), (r"\bmicro\s*albumin\b", "microalbumin"),
]
_METHOD_QUALIFIERS = {"ldl_cholesterol": [(r"\bdirect\b", "direct"), (r"\bcalculated\b|\bcalc\.?\b|\bfriedewald\b",
                                                                       "calculated")]}
METHOD_DEPENDENT = frozenset(_METHOD_QUALIFIERS)


_D2_PLUS_D3 = re.compile(r"\bd2\s*(?:\+|&|and|plus)\s*d3\b|\bd3\s*(?:\+|&|and|plus)\s*d2\b")   # the total, not a fraction


def _qualifiers(text: str) -> set[str]:
    t = _D2_PLUS_D3.sub(" ", text.lower())
    return {code for rx, code in _BLOCKING if re.search(rx, t)}


def classify(printed: str, mapping: Mapping) -> dict:
    """Return {'class', 'test_id' (possibly None), 'reason', 'method_qualifier'} for a catalogue mapping."""
    test = mapping.test
    if test is None:
        return {"class": "unsupported", "test_id": None, "reason": "not_in_catalogue"}
    printed_q = _qualifiers(printed)
    alias_q = set()
    for alias in test.aliases + (test.name,):
        alias_q |= _qualifiers(alias)
    blocked = printed_q - alias_q
    if blocked:
        return {"class": "unsupported", "test_id": None, "reason": "qualifier_not_in_catalogue:" +
                ",".join(sorted(blocked)), "blocked_test_id": test.id}
    if test.id in _METHOD_QUALIFIERS:
        found = [code for rx, code in _METHOD_QUALIFIERS[test.id] if re.search(rx, printed.lower())]
        return {"class": "method_dependent", "test_id": test.id, "reason": "method_determines_identity",
                "method_qualifier": found[0] if len(found) == 1 else None}
    if mapping.method in ("fuzzy", "ocr_variant"):
        return {"class": "candidate", "test_id": test.id, "reason": f"{mapping.method}_match"}
    return {"class": "exact", "test_id": test.id,
            "reason": "catalogue_words" if mapping.method == "words" else "catalogue_alias"}
