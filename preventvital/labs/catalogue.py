"""
Configurable laboratory test catalogue: canonical tests, synonyms, units, LOINC.

Mapping order for a printed test name:
  1. exact alias (case, spacing and punctuation ignored)     -> method "exact"
  2. OCR-tolerant alias (1/l/i/| and 0/o treated alike)      -> method "ocr_variant"
  3. close fuzzy match (difflib ratio >= 0.90)               -> method "fuzzy"
Anything else stays UNMAPPED: it is kept for review but can never be scored.
Bare "Glucose" is deliberately not an alias (fasting vs random is unknown).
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


def name_key(text: str) -> str:
    text = text.lower().replace("haemo", "hemo").replace("µ", "u").replace("μ", "u")
    return re.sub(r"[^a-z0-9]", "", text)


def ocr_key(text: str) -> str:
    return name_key(text).translate(str.maketrans({"l": "1", "i": "1", "o": "0"}))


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


@dataclass(frozen=True)
class Mapping:
    test: TestDefinition | None
    confidence: float
    method: str          # exact | ocr_variant | fuzzy | user | none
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
            units = {u: UnitConversion(Decimal(str(c["factor"])), Decimal(str(c.get("offset", 0))), c.get("basis"))
                     for u, c in t["units"].items()}
            aliases = []
            for a in t["aliases"] + [t["name"]]:
                alias, conf, note = (a, 1.0, None) if isinstance(a, str) else (a["alias"], a["confidence"], a.get("note"))
                aliases.append(alias)
                self._exact.setdefault(name_key(alias), (t["id"], conf, note))
                self._ocr.setdefault(ocr_key(alias), (t["id"], conf, note))
            self.tests[t["id"]] = TestDefinition(t["id"], t["name"], t.get("loinc"), t.get("loinc_display"),
                                                 t.get("loinc_note"), t["canonical_unit"], units, tuple(aliases))
        # Longest aliases first, for matching a name at the start of a line.
        self._prefix = sorted(((a, tid) for tid, t in self.tests.items() for a in t.aliases),
                              key=lambda x: -len(x[0]))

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
        best = difflib.get_close_matches(key, list(self._exact), n=1, cutoff=FUZZY_MIN_RATIO)
        if best and len(key) >= 5:
            tid, conf, note = self._exact[best[0]]
            ratio = difflib.SequenceMatcher(None, key, best[0]).ratio()
            return Mapping(self.tests[tid], round(conf * ratio * 0.9, 3), "fuzzy", note)
        return Mapping(None, 0.0, "none")

    def match_prefix(self, line: str) -> tuple[str, str] | None:
        """If the line starts with a known alias (word-bounded), return (test_id, matched text)."""
        for alias, tid in self._prefix:
            m = re.match(r"\s*(" + re.escape(alias) + r")(?=$|[\s:])", line, flags=re.I)
            if m:
                return tid, m.group(1)
        return None

    def to_public(self) -> dict:
        return {"version": self.version, "review": self.review, "tests": [
            {"id": t.id, "name": t.name, "loinc": t.loinc, "loinc_display": t.loinc_display,
             "loinc_note": t.loinc_note, "canonical_unit": t.canonical_unit, "units": sorted(t.units),
             "aliases": list(t.aliases)} for t in self.tests.values()]}


@lru_cache(maxsize=1)
def get_catalogue() -> Catalogue:
    return Catalogue(json.loads(CATALOGUE_PATH.read_text(encoding="utf-8")))
