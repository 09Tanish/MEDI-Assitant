"""
Configurable laboratory test catalogue: canonical tests, synonyms, units, LOINC.

Mapping order for a printed test name:
  1. exact alias (case, spacing and punctuation ignored)     -> method "exact"
  2. OCR-tolerant alias (1/l/i/| and 0/o treated alike)      -> method "ocr_variant"
  3. every printed word explained by ONE test                -> method "words"
     ("Glycosylated Haemoglobin (HbA1c)", "25-OH Vitamin D (Total), Serum": two names of the same test, a specimen,
     a method; audit package 3, AUD-03-003). A word that is not explained refuses the match, so "Cholesterol/HDL
     Ratio", "Non-HDL Cholesterol" or "Haemoglobin F" can never match this way.
  4. close spelling (difflib ratio >= 0.90)                  -> method "fuzzy", only when the words differ in spelling:
     a different number ("Vitamin B1") or an additional word refuses it
Anything else stays UNMAPPED: it is kept for review but can never be scored.
Bare "Glucose" is deliberately not an alias (fasting vs random is unknown).

Conversion factors are not stored here or in catalogue.json: they are computed when the catalogue is loaded, from the
molar masses and the HbA1c equation in dataquality/analyte_conversions.json and from dataquality/unit_registry.json
(audit package 3, AUD-04-006: every factor is stored once).
"""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

CATALOGUE_PATH = Path(__file__).with_name("catalogue.json")
FUZZY_MIN_RATIO = 0.90
WORD_MIN_RATIO = 0.80


def name_key(text: str) -> str:
    text = text.lower().replace("haemo", "hemo").replace("µ", "u").replace("μ", "u")
    return re.sub(r"[^a-z0-9]", "", text)


def ocr_key(text: str) -> str:
    return name_key(text).translate(str.maketrans({"l": "1", "i": "1", "o": "0"}))


_WORD_RULES = [(re.compile(p, re.I), r) for p, r in (
    (r"[µμ]", "u"), (r"haemo", "hemo"), (r"hydroxy\s*vitamin", "hydroxy vitamin"),
    (r"\bd2\s*(?:\+|&|and|plus)\s*d3\b|\bd3\s*(?:\+|&|and|plus)\s*d2\b", " d total "),   # the sum is the total
    (r"(?<![\d,.])25\s*[-(]*\s*(?:oh|hydroxy)\b", " 25 oh "), (r"\bhydroxy\b", " oh "),
    (r"\b25 oh\s*[)\-]*\s*d\b", " 25 oh vitamin d "),
    (r"\bb\s*-?\s*12\b", " b12 "), (r"\bhb\s*-?\s*a\s*1\s*-?\s*c\b", " hba1c "), (r"\ba\s*1\s*-?\s*c\b", " a1c "),
    (r"\b(hdl|ldl)\s*-\s*c\b|\bc\s*-\s*(hdl|ldl)\b", r" \1\2 cholesterol "), (r"\bp\s*-?\s*5\s*'?\s*-?\s*p\b", " p5p "),
    (r"\bamino\s*-?\s*trans\s*-?\s*ferase\b", "aminotransferase"), (r"\btrans\s*-?\s*aminase\b", "transaminase"),
    (r"\boxal(?:o)?acetic\b", "oxaloacetic"))]
_WORD_SYNONYMS = {"chol": "cholesterol", "vit": "vitamin", "creat": "creatinine", "triglyceride": "triglycerides",
                  "jaffes": "jaffe"}


def name_words(text: str) -> list[str]:
    """Printed name as lower-case words in one spelling ("25(OH) Vitamin-D" -> 25 oh vitamin d)."""
    text = text.lower()
    for rx, new in _WORD_RULES:
        text = rx.sub(new, text)
    return [_WORD_SYNONYMS.get(w, w) for w in re.findall(r"[a-z0-9]+", text)]


def _digits(word: str) -> str:
    return re.sub(r"\D", "", word)


def _explained(words: frozenset, test: TestDefinition) -> tuple[float, str | None] | None:
    """(confidence, note) when names of `test` and words that do not change it account for every word, else None."""
    need = words - test.ignore
    hits = [(w, c, n) for w, c, n in test.phrases if w <= need]
    if not hits:
        return None
    covered = frozenset().union(*(w for w, _, _ in hits), *(w for w in test.also if w <= need))
    if covered != need:
        return None
    _, conf, note = max(hits, key=lambda h: h[1])
    return conf, note


def _conversion(test_id: str, unit: str, canonical: str, spec: dict) -> UnitConversion:
    """Factor from the single stored source named in the catalogue (AUD-04-006)."""
    if "factor" in spec:                    # only the identity (1) is written in the catalogue itself
        if Decimal(str(spec["factor"])) != 1:
            raise ValueError(f"{test_id}: a conversion factor may not be stored in the catalogue")
        return UnitConversion(Decimal(1), Decimal(0), spec.get("basis"))
    from ..dataquality.constants import factor
    f = factor(test_id, unit, canonical, spec["from"])
    return UnitConversion(f.slope, f.intercept, f.basis)


def unit_key(text: str) -> str:
    text = text.strip().lower().replace("µ", "u").replace("μ", "u").replace(" ", "")
    return text.rstrip(".")


@dataclass(frozen=True)
class UnitConversion:
    factor: Decimal
    offset: Decimal = Decimal(0)
    basis: str | None = None

    def apply(self, value: Decimal) -> Decimal:
        return value * self.factor + self.offset


@dataclass(frozen=True)
class TestDefinition:
    id: str
    name: str
    loinc: str | None
    loinc_display: str | None
    loinc_note: str | None
    canonical_unit: str
    units: dict[str, UnitConversion]
    aliases: tuple[str, ...] = field(default=())
    phrases: tuple[tuple[frozenset, float, str | None], ...] = field(default=())   # names of the test, as word sets
    also: tuple[frozenset, ...] = field(default=())        # names that only count beside a full name ("GHb")
    ignore: frozenset = field(default=frozenset())         # words that do not change what was measured, for this test


@dataclass(frozen=True)
class Mapping:
    test: TestDefinition | None
    confidence: float
    method: str          # exact | ocr_variant | words | fuzzy | user | none
    note: str | None = None


class Catalogue:
    def __init__(self, data: dict) -> None:
        self.version = data["version"]
        self.review = data["review"]
        self._unit_index: dict[str, str] = {}
        for canonical, spellings in data["units"].items():
            self._unit_index[unit_key(canonical)] = canonical
            for s in spellings:
                self._unit_index[unit_key(s)] = canonical
        self.tests: dict[str, TestDefinition] = {}
        self._exact: dict[str, tuple[str, float, str | None]] = {}
        self._ocr: dict[str, tuple[str, float, str | None]] = {}
        for t in data["tests"]:
            units = {u: _conversion(t["id"], u, t["canonical_unit"], c) for u, c in t["units"].items()}
            ignore = frozenset(w for text in [*(x for g in t.get("word_groups", ()) for x in data["word_groups"][g]),
                                              *t.get("words", ())] for w in name_words(text))
            phrases: dict[frozenset, tuple[float, str | None]] = {}
            aliases = []
            for a in t["aliases"] + [t["name"]]:
                alias, conf, note = (a, 1.0, None) if isinstance(a, str) else (a["alias"], a["confidence"], a.get("note"))
                aliases.append(alias)
                self._exact.setdefault(name_key(alias), (t["id"], conf, note))
                self._ocr.setdefault(ocr_key(alias), (t["id"], conf, note))
                words = frozenset(name_words(alias)) - ignore
                if words and conf > phrases.get(words, (0.0, None))[0]:
                    phrases[words] = (conf, note)
            self.tests[t["id"]] = TestDefinition(t["id"], t["name"], t.get("loinc"), t.get("loinc_display"),
                                                 t.get("loinc_note"), t["canonical_unit"], units, tuple(aliases),
                                                 tuple((w, c, n) for w, (c, n) in phrases.items()),
                                                 tuple(frozenset(name_words(x)) - ignore for x in t.get("also", ())), ignore)
        self._vocabulary = frozenset().union(*(w for t in self.tests.values() for w, _, _ in t.phrases))
        # Longest aliases first, for matching a name at the start of a line.
        self._prefix = sorted(((a, tid) for tid, t in self.tests.items() for a in t.aliases),
                              key=lambda x: -len(x[0]))
        self._anywhere = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(
            re.escape(a).replace(r"\ ", r"\s+") for a, _ in self._prefix) + r")(?![A-Za-z0-9])", re.I)

    # ----------------------------------------------------------------- units
    def resolve_unit(self, text: str | None) -> str | None:
        if not text:
            return None
        return self._unit_index.get(unit_key(text))

    # ----------------------------------------------------------------- names
    def lookup(self, printed: str | None) -> Mapping:
        if not printed or not printed.strip():
            return Mapping(None, 0.0, "none")
        key = name_key(printed)
        if key in self._exact:
            tid, conf, note = self._exact[key]
            return Mapping(self.tests[tid], conf, "exact", note)
        okey = ocr_key(printed)
        if okey in self._ocr:
            tid, conf, note = self._ocr[okey]
            return Mapping(self.tests[tid], round(conf * 0.9, 3), "ocr_variant", note)
        words = self._by_words(printed)
        if words:
            return words
        best = difflib.get_close_matches(key, list(self._exact), n=1, cutoff=FUZZY_MIN_RATIO)
        if best and len(key) >= 5:
            tid, conf, note = self._exact[best[0]]
            ratio = difflib.SequenceMatcher(None, key, best[0]).ratio()
            if not self._spelling_only(printed, self.tests[tid]):
                return Mapping(None, 0.0, "none")
            return Mapping(self.tests[tid], round(conf * ratio * 0.9, 3), "fuzzy", note)
        return Mapping(None, 0.0, "none")

    def _by_words(self, printed: str) -> Mapping | None:
        """One test whose names, specimen and method words explain every printed word, or None."""
        words = frozenset(name_words(printed))
        found = [(t, hit) for t in self.tests.values() if (hit := _explained(words, t))]
        if len(found) != 1:
            return None
        t, (conf, note) = found[0]
        return Mapping(t, conf, "words", note)

    def _spelling_only(self, printed: str, test: TestDefinition) -> bool:
        """A close match may differ from a name of the test in spelling, never by a number or by an additional or missing
        word: with each misspelt word replaced by the nearest known one, the whole name must be explained."""
        known = set(test.ignore).union(*(w for w, _, _ in test.phrases), *test.also)
        words = set()
        for w in name_words(printed):
            if w not in known:
                near = difflib.get_close_matches(w, [k for k in known if len(k) >= 4 and _digits(k) == _digits(w)], n=1,
                                                 cutoff=WORD_MIN_RATIO)
                if len(w) < 4 or w in self._vocabulary or not near:
                    return False
                w = near[0]
            words.add(w)
        return _explained(frozenset(words), test) is not None

    def match_prefix(self, line: str) -> tuple[str, str] | None:
        """If the line starts with a known alias (word-bounded), return (test_id, matched text)."""
        for alias, tid in self._prefix:
            m = re.match(r"\s*(" + re.escape(alias) + r")(?=$|[\s:])", line, flags=re.I)
            if m:
                return tid, m.group(1)
        return None

    def find_name(self, text: str) -> tuple[int, int] | None:
        """Span of the first known alias anywhere in `text` (word-bounded, longest first), or None."""
        m = self._anywhere.search(text)
        return m.span() if m else None

    def to_public(self) -> dict:
        return {"version": self.version, "review": self.review, "tests": [
            {"id": t.id, "name": t.name, "loinc": t.loinc, "loinc_display": t.loinc_display,
             "loinc_note": t.loinc_note, "canonical_unit": t.canonical_unit, "units": sorted(t.units),
             "aliases": list(t.aliases)} for t in self.tests.values()]}


@lru_cache(maxsize=1)
def get_catalogue() -> Catalogue:
    return Catalogue(json.loads(CATALOGUE_PATH.read_text(encoding="utf-8")))
