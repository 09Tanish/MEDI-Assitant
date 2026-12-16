"""
Turn extracted text lines into report metadata and raw result candidates.

Purely deterministic pattern matching. A line becomes a result candidate when
it has a test name followed by a standalone value AND either a recognisable
unit, a printed reference range, or a catalogue test name. Everything read is
kept verbatim in `RawObservation`; interpretation happens elsewhere.
"""
from __future__ import annotations

import re

from .catalogue import Catalogue, get_catalogue
from .numbers import NUM, find_range, parse_date
from .schemas import RawObservation, ReportMetadata
from .textract import Line

# Phase 9B: a power-of-ten multiplier printed after the value ("7.2 x10^3 /uL"). It must stay with the unit: losing it
# is a 1000-fold error (found by the synthetic challenge set, tools/evaluate_lab_challenge.py).
_MULTIPLIER = re.compile(r"^(?:[x×X*]10(?:\^\d{1,2}|[³⁴⁵⁶⁹])|10\^\d{1,2})$")
_VALUE_TOKEN = re.compile(r"^(?P<cmp><=|>=|<|>|≤|≥)?(?P<num>" + NUM + r")(?P<flag>[HL\*])?$")
_FLAG_TOKENS = {"h": "H", "l": "L", "high": "HIGH", "low": "LOW", "*": "*", "↑": "↑", "↓": "↓", "abnormal": "ABNORMAL",
                "(h)": "H", "(l)": "L"}
_UNITISH = re.compile(r"^(?:%|[a-zA-Zµμ]{1,8}%|[a-zA-Zµμ0-9\^x\.]{1,12}/[a-zA-Zµμ0-9\.]{1,10})$")

_META = [
    ("age_sex", re.compile(r"^age\s*/\s*(?:sex|gender)\s*[:\-]?\s*(?P<age>\d{1,3})\s*(?:y(?:ears?|rs?)?\.?)?\s*[/,]\s*"
                           r"(?P<sex>male|female|other|m|f)\b", re.I)),
    ("sex_age", re.compile(r"^(?:sex|gender)\s*/\s*age\s*[:\-]?\s*(?P<sex>male|female|other|m|f)\s*[/,]\s*"
                           r"(?P<age>\d{1,3})", re.I)),
    ("age", re.compile(r"^age\s*[:\-]\s*(?P<age>\d{1,3})\b", re.I)),
    ("sex", re.compile(r"^(?:sex|gender)\s*[:\-]\s*(?P<sex>male|female|other|m|f)\b", re.I)),
    ("sample_date", re.compile(r"^(?:sample\s*(?:collected|collection|drawn|date)(?:\s*(?:on|date|at))?|collection\s*date|"
                               r"collected\s*on|date\s*of\s*collection|specimen\s*collected(?:\s*on)?|collected)"
                               r"\s*[:\-]\s*(?P<v>.+)$", re.I)),
    ("lab_name", re.compile(r"^(?:lab(?:oratory)?\s*name|laboratory)\s*[:\-]\s*(?P<v>.+)$", re.I)),
    ("patient_name", re.compile(r"^(?:patient(?:'s)?\s*name|name\s*of\s*(?:the\s*)?patient|patient|name)\s*[:\-]\s*"
                                r"(?P<v>.+)$", re.I)),
]
_SKIP = re.compile(r"^(?:reported|report\s*(?:date|status)|registered|received|ref(?:erred)?\.?\s*by|referring|doctor|"
                   r"consultant|dr\.|lab\s*(?:no|id)|uhid|patient\s*id|sample\s*(?:type|id|no)|specimen|barcode|page|"
                   r"phone|tel|mobile|address|email|method|note|interpretation|comments?|remarks?|end\s*of\s*report|"
                   r"printed|signature|verified|approved|pathologist|test\s*name|investigation|parameter)\b", re.I)
_LAB_HEADER = re.compile(r"\b(laborator(?:y|ies)|diagnostics?|pathology|path\s*labs?|labs)\b", re.I)
_HEADER_ROW = re.compile(r"\b(test|investigation|parameter)\b.*\b(result|value|observed)\b", re.I)
_SEX = {"m": "male", "male": "male", "f": "female", "female": "female", "other": "other"}


def _segments(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"\s{2,}|\t|\|", text) if s.strip()]


def _clean_name(name: str) -> str:
    return re.sub(r"[\s:.\-–]+$", "", re.sub(r"^[\s:.\-–•*]+", "", name)).strip()


class ReportParser:
    def __init__(self, catalogue: Catalogue | None = None) -> None:
        self.catalogue = catalogue or get_catalogue()

    # -------------------------------------------------------------- metadata
    def _metadata(self, lines: list[Line]) -> tuple[ReportMetadata, set[int]]:
        meta: dict = {}
        used: set[int] = set()
        for idx, line in enumerate(lines):
            hit = False
            for seg in _segments(line.text):
                for kind, regex in _META:
                    m = regex.match(seg)
                    if not m:
                        continue
                    hit = True
                    if kind in ("age_sex", "sex_age", "age") and "patient_age" not in meta:
                        meta["patient_age"] = int(m.group("age"))
                    if kind in ("age_sex", "sex_age", "sex") and "patient_sex" not in meta:
                        meta["patient_sex"] = _SEX[m.group("sex").lower()]
                    if kind == "sample_date" and "sample_date" not in meta:
                        parsed = parse_date(m.group("v"))
                        meta["sample_date_text"] = m.group("v").strip()[:80]
                        if parsed:
                            meta["sample_date"] = parsed.value
                            meta["sample_date_assumed_day_first"] = parsed.assumed_day_first
                    if kind == "lab_name" and "lab_name" not in meta:
                        meta["lab_name"] = m.group("v").strip()[:200]
                    if kind == "patient_name" and "patient_name" not in meta:
                        meta["patient_name"] = _segments(m.group("v"))[0][:200]
                    elif kind == "patient_name":  # Phase 9B: pages of different people merged into one file
                        other = _segments(m.group("v"))[0][:200]
                        if " ".join(other.lower().split()) != " ".join(meta["patient_name"].lower().split()):
                            meta["patient_names_differ"] = True
                    break
            if hit:
                used.add(idx)
        if "lab_name" not in meta:
            for idx, line in enumerate(lines[:6]):
                if line.page == 1 and _LAB_HEADER.search(line.text) and ":" not in line.text:
                    meta["lab_name"] = _segments(line.text)[0][:200]
                    used.add(idx)
                    break
        return ReportMetadata(**meta), used

    # ----------------------------------------------------------- results
    def _parse_result(self, line: Line) -> RawObservation | None:
        text = " ".join(line.text.replace("–", "-").replace("—", "-").split())
        if len(text) < 3 or _SKIP.match(text) or _HEADER_ROW.search(text):
            return None
        tokens = text.split(" ")
        prefix = self.catalogue.match_prefix(text)
        start = len(prefix[1].split(" ")) if prefix else 0
        value_idx, vm = None, None
        for i in range(start, len(tokens)):
            m = _VALUE_TOKEN.match(tokens[i])
            if m:
                value_idx, vm = i, m
                break
            if tokens[i] in ("<", ">", "<=", ">=") and i + 1 < len(tokens) and _VALUE_TOKEN.match(tokens[i + 1]):
                value_idx, vm = i + 1, _VALUE_TOKEN.match(tokens[i] + tokens[i + 1])
                break
            # A known test name directly followed by a garbled number (e.g. OCR read "2.1" as "2A"): keep the
            # garbled text as the value so validation blocks it, instead of picking up a later number such as
            # the reference range's lower bound.
            if prefix and i == start and re.search(r"\d", tokens[i]) and tokens[i] not in ("<", ">", "<=", ">="):
                value_idx = i
                break
        if value_idx is None:
            return None
        cmp_split = vm is not None and value_idx > 0 and tokens[value_idx - 1] in ("<", ">", "<=", ">=")
        name_end = value_idx - 1 if cmp_split else value_idx
        name = prefix[1] if prefix else _clean_name(" ".join(tokens[:name_end]))
        if prefix and name_end > start:  # extra words between alias and value (e.g. "Serum"), keep them
            name = _clean_name(" ".join(tokens[:name_end]))
        if len(re.findall(r"[A-Za-z]", name)) < 2:
            return None
        if vm is None:
            value_text, flag = tokens[value_idx], None
        else:
            value_text = (vm.group("cmp") or "") + vm.group("num")
            flag = vm.group("flag")
        rest_tokens = tokens[value_idx + 1:]
        multiplier = None
        if rest_tokens and _MULTIPLIER.match(rest_tokens[0]):
            multiplier = rest_tokens.pop(0)
        elif len(rest_tokens) > 1 and rest_tokens[0] in ("x", "X", "×", "*") and _MULTIPLIER.match(rest_tokens[1]):
            multiplier = "x" + rest_tokens[1]
            del rest_tokens[:2]

        unit = None
        flag_tokens, other = [], []
        for tok in rest_tokens:
            low = tok.lower()
            if low in _FLAG_TOKENS and flag is None and not flag_tokens:
                flag_tokens.append(_FLAG_TOKENS[low])
            elif unit is None and (self.catalogue.resolve_unit(tok) or _UNITISH.match(tok)) and not re.fullmatch(NUM, tok):
                unit = tok
            else:
                other.append(tok)
        if multiplier:  # never dropped: kept with the unit so the value is not shown 10^n times too small
            unit = multiplier + (unit or "")
        rest = " ".join(other)
        rng_text = None
        found = find_range(rest)
        if found:
            rng, (a, b) = found
            leftover = (rest[:a] + rest[b:]).strip(" ()[]")
            rng_text = rest[a:b].strip()
            if re.search(r"\d", leftover):
                rng_text = rest.strip(" ()[]")  # keep everything so validation reports it as unparseable
        elif re.search(r"\d", rest):
            rng_text = rest.strip(" ()[]")
        flag_text = flag or (flag_tokens[0] if flag_tokens else None)

        mapped = prefix is not None or self.catalogue.lookup(name).test is not None
        if not (unit or rng_text or mapped):
            return None
        return RawObservation(printed_name=name[:200], value_text=value_text[:60], unit_text=unit[:40] if unit else None,
                              reference_range_text=rng_text[:120] if rng_text else None, flag_text=flag_text,
                              page=line.page, source=line.source, source_text=line.text[:400],
                              line_confidence=line.confidence)

    def parse(self, lines: list[Line]) -> tuple[ReportMetadata, list[RawObservation]]:
        meta, used = self._metadata(lines)
        observations = []
        for idx, line in enumerate(lines):
            if idx in used:
                continue
            obs = self._parse_result(line)
            if obs is not None:
                observations.append(obs)
        return meta, observations
