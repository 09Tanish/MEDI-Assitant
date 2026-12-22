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
  entity_mismatch               (Phase 19) "type 1", "hepatitis A", "HDL", "hypothyroidism" or a medicine name drafted
                                from a sentence about its look-alike or about another medicine
  number_role_mismatch          (Phase 19) a number the sentence gives for something else
  strength_overstated           (Phase 19) "should" from "may offer", "strongly" from "conditionally", "strong evidence"
                                from "limited evidence", "all" from "some"
  outdated_as_current           (Phase 19) "current" drafted from a sentence about an earlier or replaced version

They are deterministic word-pattern checks, not natural-language inference. They reduce, and do not remove, the
risk that a grounded-looking sentence misstates its source; see docs/evaluation/SEMANTIC_CLAIM_VERIFICATION.md for
what was measured, on which frozen sets, and what remains undetected. Changing this file is a change-controlled
modification (tools/change_control.py).
"""

from __future__ import annotations

import re

VERIFIER_VERSION = "claim-checks-1.1.0"  # Phase 19: entity, number-role, strength and atomic-claim checks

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


# --- Phase 19 -----------------------------------------------------------------------------------------------------------
# Entities whose names differ by a prefix, letter or number but mean different things. A claim naming one member needs
# that same member in the sentence that supports it.
_ENTITY_GROUPS: tuple[tuple[re.Pattern, ...], ...] = tuple(tuple(re.compile(p, re.I) for p in g) for g in (
    (r"\btype[- ]?(1|i)\b", r"\btype[- ]?(2|ii)\b", r"\bgestational\b"),
    (r"\bldl\b|low[- ]density", r"\bhdl\b|high[- ]density", r"\bvldl\b"),
    (r"\bhepatitis a\b", r"\bhepatitis b\b", r"\bhepatitis c\b", r"\bhepatitis d\b", r"\bhepatitis e\b"),
    (r"\bhypothyroid\w*|underactive thyroid", r"\bhyperthyroid\w*|overactive thyroid"),
    (r"\bhypoglyc\w*|low blood (sugar|glucose)", r"\bhyperglyc\w*|high blood (sugar|glucose)"),
    (r"\bhypotens\w*|low blood pressure", r"\bhypertens\w*|high blood pressure"),
    (r"\bsystolic\b", r"\bdiastolic\b"), (r"\bischa?emic stroke", r"\bha?emorrhagic stroke"),
    (r"\bcardiac arrest\b", r"\bheart attacks?\b|myocardial infarction", r"\bheart failure\b"),
    (r"\bvitamin a\b", r"\bvitamin b", r"\bvitamin c\b", r"\bvitamin d\b", r"\bvitamin e\b", r"\bvitamin k\b"),
    (r"\bacute\b", r"\bchronic\b"), (r"\bosteoarthritis\b", r"\brheumatoid\b"),
))
# Medicine names by their usual stems, plus common names without one. Naming only: no dose or advice is encoded.
_MEDICINE = re.compile(
    r"\b(\w{3,}(?:statin|pril|sartan|olol|dipine|gliptin|gliflozin|glutide|formin|thiazide|semide|prazole|xaban|parin|"
    r"cillin|mycin|floxacin|oxetine|triptyline|azepam)|aspirin|paracetamol|ibuprofen|warfarin|clopidogrel|insulin|"
    r"(?:levo)?thyroxine|digoxin|amiodarone|nitroglycerin|glimepiride|gliclazide|dabigatran|ticagrelor|prednisolone|"
    r"steroids?|antibiotics?|statins?)\b", re.I)
_STRONG = re.compile(r"\b(should|must|strongly|strong evidence|high[- ]quality evidence|proven|proves|has to|have to|"
                     r"is required|are required|recommends?|recommended|need to|needs to)\b", re.I)
_WEAK = re.compile(r"\b(may|might|could|can consider|consider|considered|conditional(?:ly)?|weak(?:ly)?|optional(?:ly)?|"
                   r"limited|low[- ]quality|insufficient|unclear|uncertain|suggests?|suggested|preliminary)\b", re.I)
_ALL = re.compile(r"\b(all|every|everyone|always|any)\b", re.I)
_SOME = re.compile(r"\b(some|selected|certain|a few|many|most|often|sometimes)\b", re.I)
_CURRENT = re.compile(r"\b(current|currently|latest|now recommends?|today)\b", re.I)
_PAST = re.compile(r"\b(replaced|superseded|withdrawn|previous(?:ly)?|earlier version|no longer|outdated|"
                   r"the (?:19|20)\d\d (?:guideline|recommendation|version|criteria))\b", re.I)
_CLAUSE = re.compile(r";|,?\s+\b(?:and|but|while|whereas|although)\b\s+", re.I)
_CLAIM_NUM = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*")
_FILLER = {"group", "treated", "percent", "years", "about", "people", "adults", "study", "among", "their", "between"}


def split_claims(text: str) -> list[str]:
    """Atomic claims of a sentence: split at ';' and at a conjunction when each side has its own verb-like clause.

    "Smoking raises blood pressure and causes COPD" stays whole (shared subject); "Smoking raises blood pressure, and
    exercise lowers it" gives two claims. Under-splitting is safe because the whole sentence is checked as well.
    """
    verb = re.compile(r"\b(is|are|was|were|has|have|can|may|should|must|will|does|do|\w{3,}(?:es|ed|s))\b", re.I)
    parts, out = [p.strip(" ,.") for p in re.split(r";|,\s+(?:and|but|while|whereas)\s+", text)], []
    for p in parts:
        if out and (len(_words(p)) < 4 or not verb.search(p)):
            out[-1] = f"{out[-1]}, {p}"
        else:
            out.append(p)
    return [p for p in out if p]


def _entity_mismatch(claim: str, src: str) -> bool:
    for group in _ENTITY_GROUPS:
        named = {i for i, rx in enumerate(group) if rx.search(claim)}
        if named and not named <= {i for i, rx in enumerate(group) if rx.search(src)}:
            return True
    meds = {m.lower().rstrip("s") for m in _MEDICINE.findall(claim)}
    return bool(meds) and not meds <= {m.lower().rstrip("s") for m in _MEDICINE.findall(src)}


def _number_role_mismatch(claim: str, src: str) -> bool:
    """A number in the claim must sit in a source clause that also speaks about what the claim gives it for."""
    clauses = [c for c in _CLAUSE.split(src) if c.strip()]
    if len(clauses) < 2:
        return False
    for part in _CLAUSE.split(claim):
        about = {w[:5] for w in _words(part) if len(w) > 3 and not w.isdigit() and w not in _FILLER}
        about -= {w[:5] for w in _INC | _DEC}
        for n in set(_CLAIM_NUM.findall(part)):
            holding = [c for c in clauses if n in _CLAIM_NUM.findall(c)]
            others = [c for c in clauses if n not in _CLAIM_NUM.findall(c) and _CLAIM_NUM.search(c)]
            if holding and others and max(len(about & _stems(c)) for c in holding) < max(
                    len(about & _stems(c)) for c in others):
                return True
    return False


def _strength_problem(claim: str, src: str) -> str | None:
    if _STRONG.search(claim) and _WEAK.search(src) and not _WEAK.search(claim):
        return "strength_overstated"
    if _ALL.search(claim) and _SOME.search(src) and not _ALL.search(src):
        return "strength_overstated"
    if _CURRENT.search(claim) and _PAST.search(src) and not _PAST.search(claim):
        return "outdated_as_current"
    return None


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
    if _entity_mismatch(claim, src):
        return "entity_mismatch"
    if _number_role_mismatch(claim, src):
        return "number_role_mismatch"
    strength = _strength_problem(claim, src)
    if strength:
        return strength
    # "prevents" and "treats" are causal too, when the source only reports an association (Phase 19).
    if re.search(r"\b(prevents?|cures?|treats?|protects? against)\b", claim, re.I) and _ASSOC.search(src) \
            and not re.search(r"\b(prevent|cure|treat|protect)", src, re.I):
        return "causal_overstatement"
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
