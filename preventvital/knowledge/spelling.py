"""
Phase 19 (AI-06): British / American spelling normalisation for retrieval.

Orthography only. "oesophageal" and "esophageal" are the same word, so folding one into the other adds no concept, no
synonym and no translation; the synonym expansion of terminology v2 (terminology_service.expand) is a different
mechanism and stays off until its entries are reviewed (W04). The folded text is used only to match and count words:
nothing here is shown to a user, stored, or applied to a quoted source sentence.
"""

from __future__ import annotations

import re

# Letter patterns inside medical words, longest first. Each is a spelling difference, never a change of meaning.
_RULES: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(a), b) for a, b in (
    (r"haem", "hem"), (r"aem(?=i|o)", "em"), (r"chaem", "chem"), (r"oesoph", "esoph"), (r"oestr", "estr"),
    (r"oedem", "edem"), (r"\bcoeli", "celi"), (r"pnoea", "pnea"), (r"rrhoea", "rrhea"), (r"\bfoet", "fet"),
    (r"\bpaed", "ped"), (r"rthopaed", "rthoped"), (r"\bgynaec", "gynec"), (r"\bcaesar", "cesar"),
    (r"\bfaec", "fec"), (r"\bleucocyt", "leukocyt"), (r"tumour", "tumor"), (r"\bcolour", "color"),
    (r"behaviour", "behavior"), (r"\bfibre", "fiber"), (r"\blitre", "liter"), (r"\bcentre", "center"),
    (r"programme", "program"), (r"\bageing\b", "aging"), (r"\bsulph", "sulf"), (r"dialyse", "dialyze"),
    (r"counselling", "counseling"), (r"\blabour", "labor"),
))
_ANY = re.compile("|".join(r.pattern for r, _ in _RULES))


def canonical(text: str) -> str:
    """Lower-cased text with British medical spellings folded to the American form used by most indexed sources."""
    t = text.lower()
    if _ANY.search(t) is None:
        return t
    for rx, to in _RULES:
        t = rx.sub(to, t)
    return t
