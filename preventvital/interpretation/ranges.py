"""
Reference-interval parsing and interval arithmetic.

The laboratory's printed reference interval is parsed only when it is
unambiguous: a closed interval ("70 - 100", "3.5 to 5.0"), or a one-sided
limit ("< 200", "up to 40", "> 60", "≥ 40"), optionally with the result's
unit. Anything else is NOT guessed:
  * several intervals, or wording about sex, age, pregnancy, method, fasting
    state or risk categories ("Male: 13-17", "Desirable < 200") -> such ranges
    need an approved clinical rule, so the comparison is unknown
  * a unit in the range text that differs from the result's unit -> unknown
  * anything unparseable -> unknown
Qualitative results compare only recognised words ("negative", "positive" ...).

Values are Decimal throughout; no floating point is used for comparisons.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from ..labs.catalogue import get_catalogue
from ..labs.numbers import NumberError, find_range, parse_number

QUALITATIVE = {
    "negative": "negative",
    "neg": "negative",
    "nil": "negative",
    "absent": "negative",
    "not detected": "negative",
    "non reactive": "negative",
    "non-reactive": "negative",
    "nonreactive": "negative",
    "positive": "positive",
    "pos": "positive",
    "present": "positive",
    "detected": "positive",
    "reactive": "positive",
}
_CONTEXT_WORDS = re.compile(
    r"\b(male|female|men|women|boys?|girls?|child(ren)?|adults?|infants?|neonat\w*|newborns?|pregnan\w*|trimester|"
    r"years?|yrs?|age[ds]?|method|fasting|random|post[\s-]?prandial|pp|desirable|optimal|borderline|"
    r"high\s+risk|low\s+risk|risk|deficien\w*|insufficien\w*|sufficien\w*|toxic\w*|diabet\w*|pre-?diabet\w*|"
    r"normal|abnormal|critical|target)\b|\b[mf]\s*[:=]",
    re.I,
)


@dataclass(frozen=True)
class Interval:
    low: Decimal | None
    high: Decimal | None
    low_inclusive: bool = True
    high_inclusive: bool = True

    def to_json(self) -> dict:
        return {
            "low": None if self.low is None else str(self.low),
            "high": None if self.high is None else str(self.high),
            "low_inclusive": self.low_inclusive,
            "high_inclusive": self.high_inclusive,
        }


@dataclass(frozen=True)
class RangeParse:
    status: str  # numeric | qualitative | missing | context_specific | unit_mismatch | ambiguous
    interval: Interval | None = None
    qualitative: str | None = None
    unit_in_text: str | None = None
    text: str | None = None


def qualitative_value(text: str | None) -> str | None:
    if not text:
        return None
    return QUALITATIVE.get(re.sub(r"\s+", " ", text.strip().lower().strip(".")))


def parse_reference(text: str | None, value_unit: str | None) -> RangeParse:
    if text is None or not text.strip():
        return RangeParse("missing")
    raw = text.strip()
    qual = qualitative_value(raw)
    if qual:
        return RangeParse("qualitative", qualitative=qual, text=raw)
    if _CONTEXT_WORDS.search(raw):
        return RangeParse("context_specific", text=raw)
    found = find_range(raw)
    if not found:
        return RangeParse("ambiguous", text=raw)
    parsed, (start, end) = found
    leftover = (raw[:start] + " " + raw[end:]).strip(" ()[]:;,")
    if re.search(r"\d", leftover):
        return RangeParse("ambiguous", text=raw)  # more than one interval, or stray numbers
    unit_in_text = None
    if leftover:
        cat = get_catalogue()
        unit_in_text = cat.resolve_unit(leftover)
        if unit_in_text is None:
            return RangeParse("ambiguous", text=raw)  # words we do not understand
        if value_unit is None or cat.resolve_unit(value_unit) != unit_in_text:
            return RangeParse("unit_mismatch", unit_in_text=unit_in_text, text=raw)
    return RangeParse(
        "numeric",
        Interval(parsed.low, parsed.high, parsed.low_inclusive, parsed.high_inclusive),
        unit_in_text=unit_in_text,
        text=raw,
    )


def value_interval(value: str, comparator: str | None) -> Interval:
    """The set of values a printed result can stand for ("<0.5" is everything below 0.5)."""
    v = parse_number(value).value
    if comparator is None:
        return Interval(v, v, True, True)
    return {
        "<": Interval(None, v, True, False),
        "<=": Interval(None, v, True, True),
        ">": Interval(v, None, False, True),
        ">=": Interval(v, None, True, True),
    }[comparator]


def numeric_value(value: str | None) -> bool:
    if value is None:
        return False
    try:
        parse_number(value)
        return True
    except NumberError:
        return False


def entirely_below(v: Interval, r: Interval) -> bool:
    if r.low is None or v.high is None:
        return False
    return v.high < r.low or (v.high == r.low and not (v.high_inclusive and r.low_inclusive))


def entirely_above(v: Interval, r: Interval) -> bool:
    if r.high is None or v.low is None:
        return False
    return v.low > r.high or (v.low == r.high and not (v.low_inclusive and r.high_inclusive))


def contained(v: Interval, r: Interval) -> bool:
    if r.low is not None:
        if v.low is None or v.low < r.low or (v.low == r.low and v.low_inclusive and not r.low_inclusive):
            return False
    if r.high is not None:
        if v.high is None or v.high > r.high or (v.high == r.high and v.high_inclusive and not r.high_inclusive):
            return False
    return True


def compare(v: Interval, r: Interval) -> str:
    """within | below | above | straddles (a censored value that could be on either side)."""
    if contained(v, r):
        return "within"
    if entirely_below(v, r):
        return "below"
    if entirely_above(v, r):
        return "above"
    return "straddles"
