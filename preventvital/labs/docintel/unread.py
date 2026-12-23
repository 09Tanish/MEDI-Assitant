"""
Lines the reader did not use (audit package 3, AUD-03-001).

The reader keeps the rows it understands. Until this module existed, a result it did not understand disappeared
without a sign. Here every visual line of the document is compared with the rows that were extracted, and each line
that still holds something that could be a result is reported with its page, its text and its position, so the person
can compare it with the report and add what is missing.

This is a net, not a reader: it never proposes a value, a test or a unit. It prefers a needless line on the list over
a missing one. What it cannot see: a line that text recognition did not find at all, and text inside a picture on a
page that also has real text (such pictures are reported separately).
"""
from __future__ import annotations

import re

from ..catalogue import Catalogue
from ..numbers import NUM
from . import layout
from .engines import Word
from .values import QUALITATIVE, range_structure

UNREAD_VERSION = "labs-unread-1.0.1"
MAX_LINES = 150
PICTURE_MIN_AREA = 0.06          # of the page; logos, stamps, signatures and codes are usually smaller

NOT_READ, MORE_NUMBERS, TEXT_RESULT = "not_read", "more_than_one_number", "text_result"

_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
# Numbers that identify or date something. Each pattern needs its own label or shape: a bare number is never removed.
_NOT_RESULTS = [re.compile(p, re.I) for p in (
    r"\b\d{1,2}(?:st|nd|rd|th)?[\s\-/.]*" + _MON + r"[\s\-/.,]*\d{2,4}\b", r"\b" + _MON + r"\s+\d{1,2},?\s+\d{4}\b",
    r"\b\d{1,4}[/\-.]\d{1,2}[/\-.]\d{2,4}\b", r"\b\d{1,2}[:.]\d{2}(?:[:.]\d{2})?\s*(?:am|pm|hrs?|ist)\b",
    r"\b\d{1,2}:\d{2}(?::\d{2})?\b", r"\bpage\s*(?:no\.?)?\s*[:\-]?\s*\d+(?:\s*(?:of|/)\s*\d+)?",
    r"\b(?:ph|tel|phone|mob|mobile|fax|call|whatsapp|helpline|toll\s*free)\b[\s.:\-]*(?:no\.?)?[\s:.\-]*\+?[\d\s\-()/,]{6,}",
    r"(?<![\d.])\+?\d[\d\-]{9,}\d(?![\d.])", r"(?<![\d.])\+91[\s\-]?\d{5}[\s\-]?\d{5}\b",
    r"\b(?:reg(?:n|d|istration)?|cert(?:ificate)?|lic(?:ence|ense)?|lab|sample|bill|invoice|order|visit|patient|client|"
    r"barcode|bar\s*code|sr|serial|ref|report|accession|uhid|sin|srf|mrn|crn|cin|gstin|nabl|cap|iso|id|bed|ward|room)"
    r"\s*\.?\s*(?:no|id|number|code)?\s*[.:#\-]*\s*[A-Z]{0,6}[\-/]?\d[\w\-/]*",
    r"\bversion\s*[:\-]?\s*\d[\w.]*", r"\b(?:https?://|www\.)\S+", r"\S+@\S+",
    r"\b(?:pin(?:\s*code)?|zip)\s*[:\-]?\s*\d{6}\b", r"\b\d{1,3}\s*(?:years?|yrs?|y)\b\.?",
    # a span of time in a note ("repeat after 3 months"). Minutes and seconds stay: they are results (bleeding time)
    r"\b\d{1,3}\s*(?:months?|weeks?|days?|hours?)\b")]
_ADDRESS = re.compile(r"\b(road|rd|street|st|nagar|marg|lane|floor|near|opp(?:osite)?|plot|sector|colony|building|bldg|"
                      r"tower|complex|circle|chowk|dist(?:rict)?|taluk|village|p\.?o|block|phase|layout|main|cross)\b", re.I)
_PIN = re.compile(r"(?<![\d.])[1-9]\d{2}\s?\d{3}(?![\d.])")
_HOUSE = re.compile(r"(?:^|(?<=,))\s*(?:no\.?\s*)?\d{1,5}[A-Za-z]?\s*,(?=\s*[A-Za-z])|\b(?:sector|plot|block|phase|floor|road|"
                    r"cross|main)\s*(?:no\.?)?\s*[\-:]?\s*\d{1,4}\b", re.I)      # "9, Hill Road", "Sector 12"
_BETWEEN = re.compile(NUM + r"\s*(?:-|–|—|to)\s*" + NUM, re.I)
_COMPARED = re.compile(r"(?:<=|>=|<|>|≤|≥|\+/?-|±|up\s*to|upto|below|less\s+than|above|more\s+than|greater\s+than)\s*"
                       + NUM, re.I)
_CATEGORY = re.compile(r"\b(normal|desirable|optimal|borderline|high|low|very\s*high|deficien\w*|insufficien\w*|"
                       r"sufficien\w*|toxic\w*|pre[\s\-]*diabet\w*|diabet\w*|non[\s\-]*diabet\w*|risk|goal|target|"
                       r"trimester|cut[\s\-]*off|male|female|men|women|adults?|child(?:ren)?)\b", re.I)
_RANGE_LABEL = re.compile(r"\b(expected|usual|normal|bio(?:logical)?|ref(?:erence)?|range|interval|values?|healthy|limits?|"
                          r"between|from)\b", re.I)
_REMARK = re.compile(r"^\s*(note|notes|interpretation|comments?|remarks?|method(?:ology)?|technique|disclaimer|"
                     r"reported|registered|received|ref(?:erred)?\.?\s*by|dr\.|doctor|consultant|address|e-?mail|page|"
                     r"printed|signature|verified|approved|end\s+of\s+report)\b", re.I)
_TEXT_RESULT_AT_END = re.compile(r"[A-Za-z]{2,}.*\s(nil|negative|positive|trace|absent|present|(non[\s\-]*)?reactive|"
                                 r"(not\s+)?detected|\+{1,4})$", re.I)
_LEADER = re.compile(r"[.…_·•]{4,}")
_POWER_UNIT = re.compile(r"^[x*]?10.{0,2}\d{1,2}/", re.I)
_TRIM = "()[]{}|;:,=*\"'"
_LEADING_SERIAL = re.compile(r"^\s*\d{1,3}\s*[.)]?\s+(?=[A-Za-z(])")
_VALUE = re.compile(r"^(?:<=|>=|<|>|≤|≥)?(?P<num>" + NUM + r")(?P<rest>[A-Za-zµμ%/^0-9.*↑↓]*)$")


def split_leaders(words: list[Word]) -> list[Word]:
    """Remove dot leaders ("Glucose .......... 104") and separate a name and a value that a leader joins into one word.
    Only runs of four or more leader characters count, so a decimal point is never touched."""
    out: list[Word] = []
    for w in words:
        if not _LEADER.search(w.text):
            out.append(w)
            continue
        n, pos = max(len(w.text), 1), 0
        for part in _LEADER.split(w.text):
            start = w.text.index(part, pos) if part else pos
            pos = start + len(part)
            if part.strip():
                k = (w.x1 - w.x0) / n
                orig = w.orig
                if orig is not None:
                    ko = (orig[2] - orig[0]) / n
                    orig = (orig[0] + start * ko, orig[1], orig[0] + pos * ko, orig[3])
                out.append(Word(part, w.x0 + start * k, w.y0, w.x0 + pos * k, w.y1, w.conf, w.line_key, orig=orig))
    return out


def _without_identifiers(text: str) -> str:
    for rx in _NOT_RESULTS:
        text = rx.sub(" ", text)
    if _ADDRESS.search(text):
        text = _HOUSE.sub(" ", _PIN.sub(" ", text))
    return text


def standalone_numbers(text: str, cat: Catalogue) -> list[str]:
    """Number tokens that stand alone or touch a recognised unit or a flag ("131", "<0.5", "6.8%", "131mg/dl", "6.1H").
    Digits inside a word ("B12", "T3", "25-OH", "14/2") are not numbers."""
    out = []
    for tok in text.split():
        m = _VALUE.match(tok.strip(_TRIM).rstrip("."))
        if m and (not m["rest"] or m["rest"] in ("H", "L", "*", "↑", "↓") or cat.resolve_unit(m["rest"])):
            out.append(m["num"])
    return out


def _without_serial(text: str, cat: Catalogue) -> str:
    """Text without a row number in front ("1 Sodium 139 mmol/L", "3. Urea 24"). A number that is the only one on its
    line and has no full stop or bracket after it may be a value printed first ("139 mmol/L Sodium"), so it stays."""
    m = _LEADING_SERIAL.match(text)
    if not m:
        return text
    rest = text[m.end():]
    numbered = bool(re.search(r"[.)]\s*$", m.group(0))) and not cat.resolve_unit(rest.split()[0])
    return rest if numbered or standalone_numbers(rest, cat) else text


def _without_names(text: str, cat: Catalogue) -> tuple[str, bool]:
    """Text without the first catalogue name found in it, and whether there was one."""
    hit = cat.find_name(text)
    return (text[:hit[0]] + " " + text[hit[1]:], True) if hit else (text, False)


def why_unread(text: str, cat: Catalogue) -> str | None:
    """Reason to list a line that no extracted row uses, or None when nothing in it can be a result."""
    rest = _without_serial(_without_identifiers(_LEADER.sub(" ", text)), cat)
    rest, named = _without_names(rest, cat)
    tokens = [t.strip(_TRIM) for t in rest.split()]
    has_unit = any(cat.resolve_unit(t) for t in tokens if t)
    numbers = standalone_numbers(rest, cat)
    if not numbers:
        if (named or has_unit) and any(re.search(r"\d", t) and len(t) <= 8 for t in tokens):
            return NOT_READ                       # a damaged number ("2A", "l2.5") beside a known name or unit
        if _REMARK.match(text):
            return None
        if _BETWEEN.search(rest) and not _CATEGORY.search(rest) and not _is_interval_only(rest, cat):
            return NOT_READ                       # a result printed as an interval ("Pus cells 2-4 /hpf")
        phrases = [p.strip(_TRIM + " ") for p in re.split(r"\s{2,}|\t|\||:|;", rest) if p.strip(_TRIM + " ")]
        if any(QUALITATIVE.match(p) for p in phrases) and (named or len(phrases) > 1):
            return TEXT_RESULT
        if 2 <= len(tokens) <= 8 and _TEXT_RESULT_AT_END.search(" ".join(tokens)):
            return TEXT_RESULT
        return None
    if named or has_unit:
        only_limits = not standalone_numbers(_COMPARED.sub(" ", _BETWEEN.sub(" ", rest)), cat)
        if not (only_limits and not named and (_CATEGORY.search(rest) or _is_interval_only(rest, cat))):
            return NOT_READ
        return None
    if _REMARK.match(text):
        return None
    without_limits = _BETWEEN.sub(" ", rest)
    if not standalone_numbers(without_limits, cat):
        return None if _CATEGORY.search(rest) or _is_interval_only(rest, cat) else NOT_READ
    if _CATEGORY.search(rest) and not standalone_numbers(_COMPARED.sub(" ", without_limits), cat):
        return None                               # "Desirable: < 200; Borderline: 200-239": the laboratory's own limits
    return NOT_READ


def _is_interval_only(text: str, cat: Catalogue) -> bool:
    """An interval with nothing but range words and units around it ("Expected 13.0 - 17.0 g/dL")."""
    t = _RANGE_LABEL.sub(" ", _BETWEEN.sub(" ", text))
    words = [w.strip(_TRIM) for w in t.split()]
    return not any(re.search(r"[A-Za-z]{2}", w) and not cat.resolve_unit(w) for w in words)


def is_printed_limit(name: str, text: str, cat: Catalogue) -> bool:
    """A line of the laboratory's own limits ("Deficiency < 20 ng/mL", "Prediabetes 5.7 - 6.4 %"), not a result: the name
    is a category word and every number is a limit."""
    left = _RANGE_LABEL.sub(" ", _CATEGORY.sub(" ", name))
    if re.search(r"[A-Za-z]{2}", left) or not _CATEGORY.search(name):
        return False
    return not standalone_numbers(_COMPARED.sub(" ", _BETWEEN.sub(" ", _without_identifiers(text))), cat)


def leftover_in_range(range_text: str | None, cat: Catalogue) -> bool:
    """A number beside a complete interval in the range text: an earlier result, or a second result printed on the same
    line. A range that was only damaged ("Tas 56") is already flagged on its own row and is not listed again."""
    if not range_text or range_structure(range_text)["structure"] not in ("unparsed", "stratified", "categorical"):
        return False
    whole = _without_identifiers(range_text)
    t = _COMPARED.sub(" ", _BETWEEN.sub(" ", whole))
    return t != whole and bool(standalone_numbers(t, cat))


def extra_words(cells: dict[str, list[Word]], cat: Catalogue) -> list[Word]:
    """Words of an extracted table row that hold a number its value does not account for."""
    out: list[Word] = []
    numeric = lambda ws: [w for w in ws if standalone_numbers(w.text, cat)]   # noqa: E731
    result = cells.get("result", [])
    if len(numeric(result)) > 1 and not _BETWEEN.search(layout.join_words(result)):
        out += numeric(result)
    for col in ("unit", "flag"):          # "1043/uL" is a misread "10^3/uL", not a second value
        out += [w for w in numeric(cells.get(col, [])) if not _POWER_UNIT.match(w.text)]
    name = cells.get("name", [])
    left, _ = _without_names(_without_serial(layout.join_words(name), cat), cat)
    if standalone_numbers(_BETWEEN.sub(" ", left), cat):
        out += numeric(name)
    if leftover_in_range(layout.join_words(cells.get("range", []), gap_factor=99), cat):
        out += cells.get("range", [])
    return out


def pictures(page) -> list[dict]:
    """Pictures on a page whose text layer was used: whatever is printed inside them was not read."""
    area = page.rect.width * page.rect.height or 1
    out = []
    for info in page.get_image_info():
        x0, y0, x1, y1 = info["bbox"]
        if (x1 - x0) * (y1 - y0) / area >= PICTURE_MIN_AREA:
            out.append([round(v, 1) for v in (x0, y0, x1, y1)])
    return out


def report(entries: list[dict], picture_list: list[dict]) -> dict:
    lines = [{"id": f"u{i}", **e} for i, e in enumerate(entries[:MAX_LINES], start=1)]
    return {"version": UNREAD_VERSION, "lines": lines, "total": len(entries), "pictures": picture_list}
