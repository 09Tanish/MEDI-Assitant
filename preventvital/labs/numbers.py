"""
Deterministic parsing of printed numbers, reference ranges and dates.

Values are kept as Decimal (never float) so the printed precision survives.
Dates on Indian reports are assumed day-first (DD/MM/YYYY); when both parts
could be a month the result carries `assumed_day_first=True` so the user is
asked to check it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

NUM = r"(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?|\.\d+)"
COMPARATORS = {"<": "<", "<=": "<=", "≤": "<=", ">": ">", ">=": ">=", "≥": ">="}

_VALUE_RE = re.compile(r"^(?P<cmp><=|>=|<|>|≤|≥)?\s*(?P<num>" + NUM + r")$")


class NumberError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedNumber:
    value: Decimal
    comparator: str | None = None        # "<", "<=", ">", ">=" when the report prints e.g. "<0.5"
    ambiguous_decimal: bool = False      # "6,2": read as 6.2 but needs checking


def parse_number(text: str) -> ParsedNumber:
    if not isinstance(text, str):
        raise NumberError("not text")
    t = text.strip().replace(" ", "")
    m = _VALUE_RE.match(t)
    if not m:
        raise NumberError("not a number")
    num, ambiguous = m.group("num"), False
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", num):
        num = num.replace(",", "")                   # thousands separators: 1,234.5
    elif "," in num:
        num, ambiguous = num.replace(",", "."), True  # decimal comma: 6,2
    try:
        value = Decimal(num)
    except InvalidOperation as exc:
        raise NumberError("not a number") from exc
    if not value.is_finite():
        raise NumberError("not finite")
    return ParsedNumber(value, COMPARATORS.get(m.group("cmp")) if m.group("cmp") else None, ambiguous)


def _dec(s: str) -> Decimal:
    return parse_number(s).value


_RANGE_BETWEEN = re.compile(r"(?P<lo>" + NUM + r")\s*(?:-|–|—|to)\s*(?P<hi>" + NUM + r")", re.I)
_RANGE_BOUND = re.compile(r"(?P<cmp><=|>=|<|>|≤|≥|up\s*to|upto|below|less\s+than|above|more\s+than|greater\s+than)\s*"
                          r"(?P<v>" + NUM + r")", re.I)
_UPPER_WORDS = {"up to": "<=", "upto": "<=", "below": "<", "less than": "<"}
_LOWER_WORDS = {"above": ">", "more than": ">", "greater than": ">"}


@dataclass(frozen=True)
class ParsedRange:
    text: str
    low: Decimal | None
    high: Decimal | None
    low_inclusive: bool = True
    high_inclusive: bool = True


def find_range(text: str) -> tuple[ParsedRange, tuple[int, int]] | None:
    """Find the first printed reference range in `text`; returns it and its span."""
    m = _RANGE_BETWEEN.search(text)
    if m:
        lo, hi = _dec(m.group("lo")), _dec(m.group("hi"))
        if lo <= hi:
            return ParsedRange(m.group(0).strip(), lo, hi), m.span()
    m = _RANGE_BOUND.search(text)
    if m:
        cmp = re.sub(r"\s+", " ", m.group("cmp").lower())
        v = _dec(m.group("v"))
        cmp = _UPPER_WORDS.get(cmp, _LOWER_WORDS.get(cmp, COMPARATORS.get(cmp, cmp)))
        if cmp in ("<", "<="):
            return ParsedRange(m.group(0).strip(), None, v, high_inclusive=cmp == "<="), m.span()
        return ParsedRange(m.group(0).strip(), v, None, low_inclusive=cmp == ">="), m.span()
    return None


def parse_range(text: str | None) -> ParsedRange | None:
    if not text or not text.strip():
        return None
    found = find_range(text)
    if not found:
        raise NumberError("unrecognised reference range")
    rng, (start, end) = found
    leftover = (text[:start] + text[end:]).strip(" ()[]")
    if re.search(r"\d", leftover):
        raise NumberError("unrecognised reference range")
    return rng


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                      "nov", "dec"], start=1)}
_DATE_NUMERIC = re.compile(r"\b(?P<a>\d{1,2})[/.\-](?P<b>\d{1,2})[/.\-](?P<y>\d{4}|\d{2})\b")
_DATE_ISO = re.compile(r"\b(?P<y>\d{4})-(?P<m>\d{1,2})-(?P<d>\d{1,2})\b")
_DATE_NAMED = re.compile(r"\b(?P<d>\d{1,2})(?:st|nd|rd|th)?[\s\-/.]*(?P<mon>[A-Za-z]{3,9})[\s\-/.,]*(?P<y>\d{4})\b")


@dataclass(frozen=True)
class ParsedDate:
    value: date
    assumed_day_first: bool = False


def _year(y: str) -> int:
    n = int(y)
    return n + 2000 if len(y) == 2 else n


def parse_date(text: str | None) -> ParsedDate | None:
    if not text:
        return None
    for regex in (_DATE_ISO, _DATE_NAMED, _DATE_NUMERIC):
        m = regex.search(text)
        if not m:
            continue
        try:
            if regex is _DATE_ISO:
                return ParsedDate(date(int(m["y"]), int(m["m"]), int(m["d"])))
            if regex is _DATE_NAMED:
                mon = MONTHS.get(m["mon"][:3].lower())
                if mon is None:
                    continue
                return ParsedDate(date(_year(m["y"]), mon, int(m["d"])))
            a, b = int(m["a"]), int(m["b"])
            return ParsedDate(date(_year(m["y"]), b, a), assumed_day_first=a <= 12 and b <= 12 and a != b)
        except ValueError:
            continue
    return None
