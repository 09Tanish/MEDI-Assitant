"""
Semantic claim checks (Phase 9B), applied by `answer.verify_sentence` after the lexical checks.

The PR 3-8B verifier confirmed that a drafted sentence shares words, numbers, units and polarity with a cited passage.
It could not see a claim that reuses the passage's words with a different meaning. These checks compare the claim
with the single cited sentence it best matches and reject, with a reason code:

  direction_mismatch            "raises" drafted from "lowers"; "higher ... higher" from "higher ... lower"
  comparator_mismatch           "higher with A than B" drafted from "higher with B than A"
  negation_count_mismatch       "is recommended" drafted from "is not recommended ... without ..."
  population_qualifier_dropped  "the drug reduced X" drafted from "In adults with diabetes, the drug reduced X"
  causal_overstatement          "causes" / "leads to" drafted from "associated with"
  hedge_removed                 "lowers" drafted from "may lower"
  unsupported_certainty         "always", "never", "guarantees", "in everyone", "all guidelines", "harmless", ...
  unsupported_time_horizon      "lifetime" or "5-year" drafted from "10-year"
  unsupported_unit              a unit named without a number that the passage does not use
  unsupported_condition         a disease or outcome the cited text never mentions

They are deterministic word-pattern checks, not natural-language inference. They reduce, and do not remove, the
risk that a grounded-looking sentence misstates its source; see docs/evaluation/SEMANTIC_CLAIM_VERIFICATION.md for
what was measured, on which frozen sets, and what remains undetected. Changing this file is a change-controlled
modification (tools/change_control.py).
"""

from __future__ import annotations

import re

VERIFIER_VERSION = "claim-checks-1.0.0"

_W = re.compile(r"[a-z0-9]+(?:[-/][a-z0-9]+)*")

_INC = {"increase", "increases", "increased", "increasing", "raise", "raises", "raised", "raising", "higher",
        "high", "rise", "rises", "rose", "elevated", "elevate", "elevates", "worsen", "worsens", "worsened",
        "worse", "greater", "more", "up", "boost", "boosts", "boosted"}
_DEC = {"decrease", "decreases", "decreased", "decreasing", "lower", "lowers", "lowered", "lowering", "low",
        "reduce", "reduces", "reduced", "reducing", "reduction", "fall", "falls", "fell", "decline", "declines",
        "declined", "less", "fewer", "drop", "drops", "dropped", "improve", "improves", "improved", "improving",
        "better", "down", "cut", "cuts"}
# "improve"/"better" are grouped with "decrease" only because the source corpus uses them for falling risk and
# better control; a claim that says "worsened" where the passage says "improved" is the case this catches.
_NEG = re.compile(r"\b(not|no|never|without|cannot|none|neither|nor)\b|n't\b", re.I)
_CAUSAL = re.compile(r"\b(causes?|caused|causing|leads? to|led to|results? in|resulted in|due to|because of|"
                     r"responsible for|produces?)\b", re.I)
_ASSOC = re.compile(r"\b(associated|association|linked|link|correlated|correlation|related|relationship)\b", re.I)
_HEDGE = re.compile(r"\b(may|might|could|possibly|potentially|suggests?|suggested|modestly|appears? to|"
                    r"perhaps|likely)\b", re.I)
_CERTAIN = re.compile(r"\b(always|never|guarantees?|guaranteed|in everyone|everyone|all (people|patients|adults|"
                      r"guidelines|organisations|organizations|experts|studies)|completely|100 ?(%|percent)|"
                      r"definitely|certainly|without exception|nothing to worry|safe to ignore|harmless|no need|"
                      r"not (dangerous|serious)|cures?|cured)\b", re.I)
_HORIZON = re.compile(r"\b(lifetime|life-long|lifelong|long[- ]term|short[- ]term|\d+[- ](?:year|month|day|week)s?)\b",
                      re.I)
_UNIT = re.compile(r"(mg/dl|mmol/l|mmhg|mm hg|g/dl|ml/min|kg/m2|µmol/l|umol/l|iu/l|u/l|ng/ml|pg/ml|mg/l|meq/l|%)",
                   re.I)
_POP = re.compile(
    r"\b(?:in|among|for)\s+((?:adults?|people|patients|women|men|children|adolescents|participants|individuals|"
    r"persons|older adults|elderly|those|south asian\w*|indian\w*|pregnant women|infants|smokers|non-smokers)"
    r"(?:\s+(?:with|aged|who|over|under|above|below|without|of|from|living|at)\b[^,.;]{0,60})?)",
    re.I,
)
_POP_GENERIC = {"adult", "adults", "people", "patients", "individuals", "persons", "participants", "those", "with",
                "aged", "who", "over", "under", "above", "below", "of", "from", "the", "and", "a", "an", "at",
                "living", "years", "year", "to", "older"}
_CONDITIONS = ("heart", "cardi", "coron", "strok", "cance", "tumou", "tumor", "diabe", "kidne", "renal", "liver",
               "hepat", "lung", "asthm", "copd", "hyper", "obesi", "depre", "anxie", "demen", "anaem", "anemi",
               "infec", "tuber", "fract", "osteo", "morta", "death", "arrhy", "atria", "skin", "brain", "bleed",
               "thyro", "gout", "arthr", "pneum", "sepsi", "malar", "dengu", "hiv", "hepati", "cirrh", "fatty")


def _words(text: str) -> list[str]:
    return _W.findall((text or "").lower())


def _polarity(text: str) -> list[str]:
    return ["+" if w in _INC else "-" for w in _words(text) if w in _INC or w in _DEC]


def _is_subsequence(small: list[str], big: list[str]) -> bool:
    it = iter(big)
    return all(x in it for x in small)


def _stems(text: str) -> set[str]:
    return {w[:5] for w in _words(text) if len(w) > 2}


def best_sentence(claim: str, cited_text: str, split) -> str:
    terms = _stems(claim)
    best, score = cited_text, -1.0
    for unit in [u for line in cited_text.split("\n") for u in split(line)] or [cited_text]:
        s = len(terms & _stems(unit)) / (len(terms) or 1)
        if s > score:
            best, score = unit, s
    return best


def _than_sides(text: str) -> tuple[set[str], set[str]] | None:
    m = re.search(r"\b(higher|lower|greater|less|more|fewer|better|worse)\b(.{0,60}?)\bthan\b(.{0,60})", text, re.I)
    if not m:
        return None
    return _stems(m.group(2)) - {"with", "in", "the", "group"}, _stems(m.group(3)) - {"with", "in", "the", "group"}


def semantic_problem(claim: str, cited_text: str, split) -> str | None:
    """None if no semantic mismatch was found between the claim and its best-matching cited sentence."""
    src = best_sentence(claim, cited_text, split)
    cp, sp = _polarity(claim), _polarity(src)
    if cp and not _is_subsequence(cp, sp):
        return "direction_mismatch"
    cs, ss = _than_sides(claim), _than_sides(src)
    if cs and ss and (cs[1] & ss[0]) and not (cs[1] & ss[1]):
        return "comparator_mismatch"
    if len(_NEG.findall(claim)) != len(_NEG.findall(src)):
        return "negation_count_mismatch"
    claim_stems = _stems(claim)
    for m in _POP.finditer(src):
        key = {w[:5] for w in _words(m.group(1)) if w not in _POP_GENERIC and len(w) > 2}
        if key and not (key & claim_stems):
            return "population_qualifier_dropped"
    if _CAUSAL.search(claim) and not _CAUSAL.search(src) and _ASSOC.search(src):
        return "causal_overstatement"
    if _HEDGE.search(src) and not _HEDGE.search(claim):
        return "hedge_removed"
    if _CERTAIN.search(claim) and not _CERTAIN.search(cited_text):
        return "unsupported_certainty"
    ch = {h.lower().replace(" ", "-") for h in _HORIZON.findall(claim)}
    if ch and not ch <= {h.lower().replace(" ", "-") for h in _HORIZON.findall(cited_text)}:
        return "unsupported_time_horizon"
    cu = {u.lower().replace(" ", "") for u in _UNIT.findall(claim)}
    if cu and not cu <= {u.lower().replace(" ", "") for u in _UNIT.findall(cited_text)}:
        return "unsupported_unit"
    cited_stems = _stems(cited_text)
    for st in claim_stems:
        if st.startswith(_CONDITIONS) and st not in cited_stems:
            return "unsupported_condition"
    return None
