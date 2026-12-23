"""
Layout-aware reconstruction of laboratory tables from positioned words (OCR-05).

Input: the words of one page with boxes in one coordinate space (PDF points or image pixels).
Output: visual rows (for metadata and the line-based fallback parser) and `TableRow`s whose cells are assigned to
columns found from a printed header row ("Test Name | Result | Units | Bio. Ref. Interval | Method").

Association rules (never guessing a result for a biomarker):
  * a value belongs to the row whose vertical centre it shares, and to the column whose header it falls under;
  * a wrapped name or reference interval continues the row ABOVE only when that row is the immediately preceding
    visual row and the continuation has no value of its own;
  * a result cell with more than one number, a value without a name, or a row between two tables is marked
    `association_uncertain` and must be reviewed.
When no header row is found the page falls back to the existing line parser (labs.parser), and the association is
recorded as `line_pattern` (lower confidence).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from statistics import median

from .engines import Word

HEADER_PATTERNS = {
    "name": re.compile(r"^(test(\s*name|\s*description)?|investigations?|parameters?|examination|tests?)$", re.I),
    "result": re.compile(r"^(results?|observed\s*value|value|observation|your\s*value)$", re.I),
    "flag": re.compile(r"^(flag|status)$", re.I),
    "unit": re.compile(r"^(units?|uom)$", re.I),
    "range": re.compile(r"^(bio\.?\s*ref\.?(\s*(interval|range))?|biological\s*ref\w*\.?(\s*(interval|range))?"
                        r"|reference(\s*(range|interval|values?))?|ref\.?\s*(range|interval)|normal\s*(range|values?))$",
                        re.I),
    "method": re.compile(r"^(method|methodology|technique)$", re.I),
}
_NUMBER = re.compile(r"^[<>≤≥]?=?\d+(?:[.,]\d+)?[HL*]?$")
_END = re.compile(r"(end\s+of\s+(report|section)|\*{3}|page\s+\d+\s+of\s+\d+|signature|pathologist)", re.I)
_NOTE_LINE = re.compile(r"^\s*(notes?|interpretation|comments?|remarks?|disclaimer)\b", re.I)
_METHOD_LINE = re.compile(r"^\s*(method(?:ology)?|technique)\s*[:\-]\s*(?P<m>.+)$", re.I)


@dataclass
class Row:
    words: list[Word]
    yc: float
    h: float

    @property
    def text(self) -> str:
        return join_words(self.words)

    def box(self) -> list[float]:
        return box_of(self.words)


@dataclass
class TableRow:
    page: int
    cells: dict[str, list[Word]]
    association: str = "header_columns"         # header_columns | line_pattern
    issues: list[str] = field(default_factory=list)
    section: str | None = None
    method_line: list[Word] = field(default_factory=list)
    continuation_rows: int = 0

    def text(self, col: str) -> str:
        return join_words(self.cells.get(col, []))

    def all_words(self) -> list[Word]:
        out = [w for ws in self.cells.values() for w in ws]
        return out + list(self.method_line)


def box_of(words: list[Word]) -> list[float]:
    return [round(min(w.x0 for w in words), 2), round(min(w.y0 for w in words), 2),
            round(max(w.x1 for w in words), 2), round(max(w.y1 for w in words), 2)] if words else []


def orig_box(words: list[Word]) -> list[float]:
    """Enclosing box in original document coordinates (provenance), whatever space layout ran in."""
    if not words:
        return []
    boxes = [w.orig if w.orig is not None else (w.x0, w.y0, w.x1, w.y1) for w in words]
    return [round(min(b[0] for b in boxes), 2), round(min(b[1] for b in boxes), 2),
            round(max(b[2] for b in boxes), 2), round(max(b[3] for b in boxes), 2)]


def join_words(words: list[Word], gap_factor: float = 1.1) -> str:
    """Join words in reading order: visual lines top-to-bottom, words left-to-right within a line.

    A large horizontal gap becomes two spaces (column separator); a new visual line becomes one space.
    """
    if not words:
        return ""
    h = median([w.y1 - w.y0 for w in words]) or 1
    lines: list[list[Word]] = []
    for w in sorted(words, key=lambda w: ((w.y0 + w.y1) / 2, w.x0)):
        yc = (w.y0 + w.y1) / 2
        if lines and abs(yc - sum((x.y0 + x.y1) / 2 for x in lines[-1]) / len(lines[-1])) <= 0.45 * h:
            lines[-1].append(w)
        else:
            lines.append([w])
    parts = []
    for ln in lines:
        ln.sort(key=lambda w: w.x0)
        out = [ln[0].text]
        for a, b in zip(ln, ln[1:]):
            out.append("  " if b.x0 - a.x1 > gap_factor * h else " ")
            out.append(b.text)
        parts.append("".join(out).strip())
    return " ".join(parts).strip()


def group_rows(words: list[Word]) -> list[Row]:
    if not words:
        return []
    h = median([w.y1 - w.y0 for w in words]) or 1
    items = sorted(words, key=lambda w: ((w.y0 + w.y1) / 2, w.x0))
    rows: list[Row] = []
    for w in items:
        yc = (w.y0 + w.y1) / 2
        if rows and abs(rows[-1].yc - yc) <= 0.45 * h:
            r = rows[-1]
            r.words.append(w)
            r.yc = sum((x.y0 + x.y1) / 2 for x in r.words) / len(r.words)
        else:
            rows.append(Row([w], yc, h))
    for r in rows:
        r.words.sort(key=lambda w: w.x0)
    return rows


def phrases(row: Row, gap_factor: float = 1.1) -> list[list[Word]]:
    out: list[list[Word]] = []
    for w in row.words:
        if out and w.x0 - out[-1][-1].x1 <= gap_factor * row.h:
            out[-1].append(w)
        else:
            out.append([w])
    return out


def _segment_header(ph: list[Word]) -> list[tuple[str, float]] | None:
    """Split one phrase into consecutive header labels ("Bio. Ref. Interval Method" -> range, method).

    Every word must belong to a recognised label; otherwise the phrase is not a header phrase.
    """
    n = len(ph)
    best: list[list[tuple[str, float]] | None] = [None] * (n + 1)
    best[n] = []
    for i in range(n - 1, -1, -1):
        for j in range(n, i, -1):
            text = " ".join(w.text for w in ph[i:j]).strip(" :|")
            name = next((k for k, rx in HEADER_PATTERNS.items() if rx.search(text)), None)
            if name and best[j] is not None:
                best[i] = [(name, ph[i].x0)] + best[j]
                break
    return best[0]


def header_columns(row: Row) -> list[tuple[str, float]] | None:
    """Column labels of a table header row, as (column, left x). Every word of the row must belong to a recognised
    label; at most one leading unrecognised phrase (for example "S.No") is tolerated. Labels may be split by wide
    gaps ("Bio.   Ref.   Interval") or run together ("Bio. Ref. Interval Method")."""
    words = row.words
    if len(words) > 16:
        return None
    seg = _segment_header(words)
    if seg is None:
        first = phrases(row, gap_factor=0.9)[0]
        seg = _segment_header(words[len(first):]) if len(first) < len(words) else None
    if seg is None:
        return None
    names = [n for n, _ in seg]
    if len(set(names)) != len(names):
        return None
    if "name" in names and "result" in names and len(names) >= 3:
        return sorted(seg, key=lambda c: c[1])
    return None


def _assign(row: Row, cols: list[tuple[str, float]]) -> dict[str, list[Word]]:
    tol = 1.2 * row.h
    cells: dict[str, list[Word]] = {}
    bounds = [(name, x - tol) for name, x in cols]
    for w in row.words:
        col = bounds[0][0]
        for name, b in bounds:
            if w.x0 >= b:
                col = name
        cells.setdefault(col, []).append(w)
    return cells


def _is_section(row: Row, cells: dict) -> bool:
    letters = re.sub(r"[^A-Za-z]", "", row.text)
    return set(cells) == {"name"} and len(letters) >= 4 and letters.isupper()


def reconstruct(page: int, words: list[Word]) -> tuple[list[Row], list[TableRow]]:
    rows = group_rows(words)
    table_rows: list[TableRow] = []
    cols = None
    last: TableRow | None = None
    last_row_index = -10
    pending_name: list[Word] = []
    section = None
    for i, row in enumerate(rows):
        hc = header_columns(row)
        if hc:
            cols, last, pending_name = hc, None, []
            continue
        if cols is None:
            continue
        if _END.search(row.text):
            cols, last, pending_name = None, None, []
            continue
        if _NOTE_LINE.match(row.text):    # a note is not a row; its words were read as a name and a value before package 3
            last, pending_name = None, []
            continue
        m = _METHOD_LINE.match(row.text)
        if m and last is not None and i - last_row_index <= 2:
            last.method_line = list(row.words)
            last_row_index = i
            continue
        cells = _assign(row, cols)
        if _is_section(row, cells):
            section, last, pending_name = row.text.strip(), None, []
            continue
        result = cells.get("result", [])
        has_value = bool(result)
        name = cells.get("name", [])
        if not has_value:
            other = any(cells.get(c) for c in ("range", "unit", "method"))
            if last is not None and i - last_row_index == 1 and (name or other) and \
                    (rows[i].yc - rows[i - 1].yc) <= 1.9 * row.h:
                if name:
                    last.cells.setdefault("name", []).extend(name)        # wrapped test name
                for col in ("range", "unit", "method"):
                    if cells.get(col):
                        last.cells.setdefault(col, []).extend(cells[col])  # wrapped interval / method
                last.continuation_rows += 1
                last_row_index = i
            elif name:
                pending_name = list(name)
            continue
        tr = TableRow(page, cells, section=section)
        if not name:
            if pending_name:
                tr.cells["name"] = pending_name
            else:
                tr.issues.append("value_without_name")
        pending_name = []
        nums = [w for w in result if re.search(r"\d", w.text)]
        if len(nums) > 1 and not re.fullmatch(r"\d+\s*-\s*\d+", join_words(result)):
            tr.issues.append("multiple_numbers_in_result_cell")
        table_rows.append(tr)
        last, last_row_index = tr, i
    return rows, table_rows
