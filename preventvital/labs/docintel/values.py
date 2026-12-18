"""
Result-cell parsing, numeric uncertainty and reference-interval structure (OCR-09, OCR-10).

Nothing here changes a printed number. Characters that OCR commonly confuses (O/0, I/l/1, S/5, B/8) are DETECTED and
the value is kept exactly as read so the existing validation blocks it until the patient checks it against the
report. A possible missing decimal point is detected by comparing the value with the laboratory's OWN printed
interval (a structural consistency check: no clinical threshold is used) and only flagged.
"""
from __future__ import annotations

import re
from decimal import Decimal

from ..numbers import NUM, NumberError, parse_number, parse_range
from ..parser import _MULTIPLIER

QUALITATIVE = re.compile(
    r"^(nil|negative|positive(\s*\(?\+{1,4}\)?)?|\+{1,4}|trace|absent|present|reactive|non[\s\-]*reactive|"
    r"detected|not\s*detected|normal|abnormal|clear|turbid|slightly\s*turbid|hazy|pale\s*yellow|straw|yellow|"
    r"dark\s*yellow|amber|colou?rless|occasional|few|plenty|numerous|\d{1,2}\s*-\s*\d{1,2})$", re.I)
_FLAG = {"h": "H", "l": "L", "high": "HIGH", "low": "LOW", "*": "*", "(h)": "H", "(l)": "L", "↑": "↑", "↓": "↓"}
_CONFUSABLE = re.compile(r"[OoIlSsBZ|]")
_VALUE = re.compile(r"^(?P<cmp><=|>=|<|>|≤|≥)?(?P<num>" + NUM + r")(?P<flag>[HL*])?$")
_SIGNED = re.compile(r"^[\-−–](?P<num>" + NUM + r")$")


def parse_result_cell(text: str) -> dict:
    """Split a result cell into value text, flag and issues. Returns the value exactly as printed."""
    # a leading label separator (":" or "|") belongs to the layout, not to the number
    t = " ".join((text or "").split()).lstrip(":|").strip()
    out = {"value_text": None, "flag_text": None, "qualitative": False, "issues": [], "unit_hint": None,
           "multiplier": None}
    if not t:
        out["issues"].append("empty_result")
        return out
    tokens = t.split(" ")
    # trailing flags: "6.1 H", "6.1 (H)", "6.1 High"
    while len(tokens) > 1 and tokens[-1].lower() in _FLAG:
        out["flag_text"] = _FLAG[tokens.pop().lower()]
    joined = " ".join(tokens)
    if QUALITATIVE.match(joined):
        out["value_text"], out["qualitative"] = joined, True
        return out
    if len(tokens) >= 2 and tokens[0] in ("<", ">", "<=", ">=", "≤", "≥"):
        tokens = [tokens[0] + tokens[1]] + tokens[2:]
    first = tokens[0]
    m = _VALUE.match(first)
    if m:
        out["value_text"] = (m.group("cmp") or "") + m.group("num")
        if m.group("flag"):
            out["flag_text"] = m.group("flag")
        rest = tokens[1:]
        # a power-of-ten multiplier after the value ("7.2 x10^3", "7.2 x 10^3") is never dropped: losing it is a
        # 10^n-fold error (Phase 9B rule, labs/parser.py); the caller keeps it in front of the unit
        if rest and _MULTIPLIER.match(rest[0]):
            out["multiplier"] = rest.pop(0)
        elif len(rest) > 1 and rest[0] in ("x", "X", "×", "*") and _MULTIPLIER.match(rest[1]):
            out["multiplier"] = "x" + rest[1]
            del rest[:2]
        if rest:
            out["unit_hint"] = " ".join(rest)
        return out
    if _SIGNED.match(first):
        out["value_text"] = first
        out["issues"].append("negative_value")
        return out
    out["value_text"] = joined
    if re.search(r"\d", joined) and _CONFUSABLE.search(joined):
        out["issues"].append("ocr_confusable_characters")
    elif re.search(r"\d", joined):
        out["issues"].append("unreadable_number")
    return out


def magnitude_check(value_text: str | None, range_text: str | None, *, ocr: bool = False) -> str | None:
    """'possible_magnitude_error' when moving the decimal point by one place would put a value that lies outside the
    laboratory's own simple printed interval inside it. Purely structural; nothing is changed.

    Native text layers do not drop decimal points, so there the value must also be >= 8x outside the interval. On
    OCR pages any out-of-interval value qualifies: on the dev split a dropped decimal ("45" for 4.5, interval
    3.5-7.2) was 6x outside and would otherwise have been accepted unflagged."""
    if not value_text or not range_text:
        return None
    try:
        pv = parse_number(value_text)
        rng = parse_range(range_text)
    except NumberError:
        return None
    if rng is None or pv.comparator:
        return None
    v, lo, hi = pv.value, rng.low, rng.high
    if v == 0:
        return None
    for factor in (Decimal(10), Decimal("0.1")):
        cand = v / factor
        inside = (lo is None or cand >= lo) and (hi is None or cand <= hi)
        outside = (hi is not None and v > hi) or (lo is not None and v < lo)
        far = outside if ocr else ((hi is not None and v > hi * 8) or (lo is not None and lo > 0 and v < lo / 8))
        if inside and far:
            return "possible_magnitude_error"
    return None


_RANGE_FOREIGN = re.compile(r"[^0-9A-Za-z .,:;<>=≤≥\-–/%()+]")   # "|", "!", "§", "~" ... never printed in intervals
_ORDINAL = re.compile(r"\b\d+(st|nd|rd|th)\b", re.I)
_RANGE_CONFUSABLE = re.compile(r"\d[A-Za-z§|()\[\]'’°*]|[A-Za-z§|()\[\]'’°*]\d"
                               r"|(?<![A-Za-z])[OoIlSsBZ]\.\d")   # "S.1" for 5.1, "O.8" for 0.8


def range_ocr_issues(range_text: str | None) -> list[str]:
    """OCR damage visible in a reference interval: a letter or symbol touching a digit ("S.1", "<4)", "4l") or
    unbalanced brackets. Ordinals ("1st Trimester") are allowed. Nothing is corrected."""
    if not range_text:
        return []
    t = _ORDINAL.sub(" ", range_text)
    if _RANGE_CONFUSABLE.search(t) or t.count("(") != t.count(")") or _RANGE_FOREIGN.search(t):
        return ["range_confusable_characters"]
    return []


_STRATA = re.compile(r"\b(?:[mf]\s*:|(?:male|female|men|women|child|children|adult|years?|yrs?|age|infant|newborn|"
                     r"trimester|pregnan\w*|follicular|luteal|post[\s\-]*menopaus\w*)\b)", re.I)
_CATEGORY = re.compile(r"\b(desirable|borderline|optimal|deficien\w*|insufficien\w*|sufficien\w*|toxic|"
                       r"normal|high\s*risk|low\s*risk|target|diabet\w*|pre[\s\-]*diabet\w*)\b", re.I)


def range_structure(range_text: str | None) -> dict:
    """Describe a printed interval without changing it. Only `simple` intervals are usable for comparisons."""
    if not range_text or not range_text.strip():
        return {"structure": "absent", "usable_for_comparison": False}
    t = range_text.strip()
    if QUALITATIVE.match(t):
        return {"structure": "qualitative", "usable_for_comparison": False}
    n_intervals = len(re.findall(NUM + r"\s*(?:-|–|to)\s*" + NUM, t)) + len(re.findall(r"[<>≤≥]\s*" + NUM, t))
    if _STRATA.search(t):
        return {"structure": "stratified", "usable_for_comparison": False,
                "note": "age, sex, pregnancy or other specific intervals: kept as printed, not compared"}
    if _CATEGORY.search(t) and n_intervals > 1:
        return {"structure": "categorical", "usable_for_comparison": False}
    try:
        r = parse_range(t)
    except NumberError:
        return {"structure": "unparsed", "usable_for_comparison": False}
    if r is None:
        return {"structure": "absent", "usable_for_comparison": False}
    one_sided = r.low is None or r.high is None
    return {"structure": "one_sided" if one_sided else "two_sided", "usable_for_comparison": True,
            "low_inclusive": r.low_inclusive, "high_inclusive": r.high_inclusive,
            "labelled": bool(_CATEGORY.search(t))}
