"""
Symptom extraction and educational condition matching.

Symptoms are recognised from free text using the knowledge base's symptom
lexicon (with synonyms, lemmatisation, negation handling and typo-tolerant
fuzzy matching). Matching against conditions is purely descriptive: it shows
which knowledge-base conditions commonly include the reported symptoms. It
never produces a probability or a diagnosis.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from .nlp_processor import NLPProcessor, get_processor

MAX_RESULTS = 3


@dataclass
class SymptomExtraction:
    found: list[str] = field(default_factory=list)      # canonical ids, in order seen
    negated: list[str] = field(default_factory=list)    # symptoms the user said they do NOT have


@dataclass
class ConditionMatch:
    condition_id: str
    name: str
    matched: list[str]
    total_listed: int
    description: str
    when_to_seek_care: list[str]


class SymptomChecker:
    def __init__(self, kb: dict, nlp: NLPProcessor | None = None) -> None:
        self.kb = kb
        self.nlp = nlp or get_processor()
        self.lexicon: dict[str, list[str]] = kb["symptom_lexicon"]
        # phrase (normalised) -> canonical id ; longest phrases first.
        pairs = []
        for canon, phrases in self.lexicon.items():
            for p in set(phrases) | {canon.replace("_", " ")}:
                pairs.append((self.nlp.normalize(p), canon))
        pairs.sort(key=lambda x: -len(x[0]))
        self._phrases = pairs
        self._patterns = [(re.compile(r"\b" + re.escape(p) + r"\b"), c) for p, c in pairs]
        # Single-word lemmas for fuzzy (typo) matching.
        self._fuzzy_vocab = {p: c for p, c in pairs if " " not in p and len(p) >= 5}

    # ------------------------------------------------------------ extraction
    def label(self, canon: str) -> str:
        phrases = self.lexicon.get(canon)
        return (phrases[0] if phrases else canon.replace("_", " ")).capitalize()

    def extract(self, text: str) -> SymptomExtraction:
        result = SymptomExtraction()
        norm = self.nlp.normalize(text)
        work = norm
        for pattern, canon in self._patterns:
            for m in pattern.finditer(work):
                target = result.negated if self.nlp.is_negated(norm, m.start()) else result.found
                if canon not in result.found and canon not in result.negated:
                    target.append(canon)
            work = pattern.sub(lambda m: " " * len(m.group(0)), work)  # keep offsets aligned
        # Typo tolerance: compare leftover words against single-word symptom terms.
        for match in re.finditer(r"[a-z]{5,}", work):
            word = match.group(0)
            close = difflib.get_close_matches(word, self._fuzzy_vocab.keys(), n=1, cutoff=0.84)
            if close:
                canon = self._fuzzy_vocab[close[0]]
                if canon in result.found or canon in result.negated:
                    continue
                if self.nlp.is_negated(norm, match.start()):
                    result.negated.append(canon)
                else:
                    result.found.append(canon)
        return result

    def normalize_list(self, items: list[str]) -> SymptomExtraction:
        """Normalise a list of symptom strings (e.g. from the checker form)."""
        combined = SymptomExtraction()
        for item in items:
            if not isinstance(item, str) or not item.strip():
                continue
            if item in self.lexicon:  # already canonical id
                if item not in combined.found:
                    combined.found.append(item)
                continue
            ext = self.extract(item)
            for s in ext.found:
                if s not in combined.found:
                    combined.found.append(s)
        return combined

    # --------------------------------------------------------------- matching
    def match_conditions(self, symptoms: list[str], limit: int = MAX_RESULTS) -> list[ConditionMatch]:
        """Rank KB conditions by how many of the given symptoms they commonly include.

        Ranking = number of overlapping symptoms, then the share of the user's
        symptoms covered. This is an ordering for display only, not a likelihood.
        """
        sym = set(symptoms)
        if not sym:
            return []
        scored = []
        for c in self.kb["conditions"]:
            if c.get("exclude_from_symptom_matching"):
                continue
            listed = c["symptoms"]
            overlap = [s for s in listed if s in sym]
            if not overlap:
                continue
            # Require at least 2 overlaps when the user gave 3+ symptoms, to avoid noise.
            if len(sym) >= 3 and len(overlap) < 2:
                continue
            coverage = len(overlap) / len(sym)
            specificity = len(overlap) / len(listed)
            scored.append((len(overlap), coverage, specificity, c, overlap))
        scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        return [
            ConditionMatch(c["id"], c["name"], overlap, len(c["symptoms"]), c["description"], c["when_to_seek_care"])
            for _, _, _, c, overlap in scored[:limit]
        ]
