"""
End-to-end document analysis with provenance (OCR-01 to OCR-13).

    analyse_document(data, kind, cfg) -> DocumentResult

Route: classify -> (native words | quality -> preprocess -> OCR words mapped back to the original) -> table
reconstruction (or the existing line parser) -> existing normalisation -> identity, value and interval checks ->
multi-page analysis -> field confidence. Every observation carries an `evidence` record: page, box in the original
document's coordinates, engine and versions, preprocessing record, confidence components and uncertain fields.

Raises labs.textract.ExtractionFailed(code) like the legacy extractor; the exception carries `doc_class`.
"""
from __future__ import annotations

import io
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

from .. import normalize as N
from ..catalogue import get_catalogue
from ..parser import ReportParser
from ..pipeline import ExtractionResult
from ..schemas import RawObservation
from ..textract import ExtractionFailed, Line
from . import (DOCINTEL_VERSION, classify, confidence, engines, identity, layout, pages, preprocess, quality, unread,
               values)
from .engines import Word

_MULTIPLIER_PREFIX = re.compile(r"^(?:[x×X*]\s?10(?:\^\d{1,2}|[³⁴⁵⁶⁹])|10\^\d{1,2})")
_SPECIMEN = re.compile(r"\b(serum|plasma|whole\s*blood|edta|urine|urinary|csf|stool|capillary|venous|fluoride)\b",
                       re.I)
_SPECIMEN_LINE = re.compile(r"(?:sample\s*type|specimen(?:\s*type)?)\s*[:\-]\s*(?P<v>[A-Za-z ,()/]+?)(?:\s{2,}|$)",
                            re.I)
_DATE_LIKE = re.compile(r"\d{1,4}[/\-.]\d{1,2}[/\-.]\d{2,4}")
_FASTING_LINE = re.compile(r"\bfasting(?:\s*status)?\s*[:\-]\s*(?P<v>[A-Za-z0-9 ()./]+?)(?:\s{2,}|$)", re.I)
_TIME = re.compile(r"\b\d{1,2}[:.]\d{2}\s*(?:am|pm|hrs?)?\b", re.I)


@dataclass
class DocumentResult:
    extraction: ExtractionResult
    evidence: list[dict]
    analysis: dict
    lines: list[Line] = field(default_factory=list)


class _Deadline:
    """Wall-clock limit for one document. Phase 21B: an optional `stop` callable (the asynchronous worker's
    cancellation probe, cfg["LAB_STOP_CHECK"]) is polled at most every `interval` seconds at the same points."""

    def __init__(self, seconds: float, stop=None, interval: float = 1.0):
        self.end = time.monotonic() + seconds
        self.stop, self.interval, self._next = stop, interval, 0.0

    def check(self) -> None:
        now = time.monotonic()
        if now > self.end:
            raise ExtractionFailed("processing_timeout")
        if self.stop is not None and now >= self._next:
            self._next = now + self.interval
            if self.stop():
                raise ExtractionFailed("cancelled")


def _fail(code: str, doc_class: str | None) -> ExtractionFailed:
    exc = ExtractionFailed(code)
    exc.doc_class = doc_class
    return exc


_METHOD_IN_NAME = re.compile(r"\bmethod(ology)?\b", re.I)

# warnings that exist only at extraction time (normalize() cannot recompute them from the raw text)
EXTRACTION_ONLY_WARNINGS = ("ocr_confusable_characters", "unreadable_number", "negative_value",
                            "possible_magnitude_error", "engine_disagreement", "table_association_uncertain",
                            "page_patient_mismatch", "range_confusable_characters", "identity_candidate")


def _ocr_page(gray: np.ndarray, profile: str, engine: str, cfg: dict, *, is_photo: bool, to_doc_scale: float,
              crosscheck: str | None) -> tuple[list[Word], dict, list[Word]]:
    q = quality.assess(gray, is_photo=is_photo)
    processed, t = preprocess.run(gray, profile, cfg)
    timeout = int(cfg.get("LAB_OCR_TIMEOUT_SECONDS", 60))
    try:
        raw_words = engines.run(engine, processed, timeout, cfg)
        cross_words = engines.run(crosscheck, processed, timeout, cfg) if crosscheck else []
    except engines.OCRTimeout as exc:
        raise ExtractionFailed("ocr_timeout") from exc
    except engines.EngineUnavailable as exc:   # never a download or a silent fallback to another engine
        raise ExtractionFailed("ocr_unavailable") from exc

    lin = t.matrix[:2, :2]
    proc_per_orig = float(np.sqrt(abs(np.linalg.det(lin)))) or 1.0   # processed pixels per original pixel
    k = to_doc_scale / proc_per_orig

    def back(ws: list[Word]) -> list[Word]:
        # layout coordinates: the corrected (deskewed / flattened) image, scaled to document units, so rows are
        # horizontal; provenance: the same box mapped through the inverse transform into the original document
        out = []
        for w in ws:
            x0, y0, x1, y1 = t.to_original((w.x0, w.y0, w.x1, w.y1))
            out.append(Word(w.text, w.x0 * k, w.y0 * k, w.x1 * k, w.y1 * k, w.conf, w.line_key,
                            orig=(x0 * to_doc_scale, y0 * to_doc_scale, x1 * to_doc_scale, y1 * to_doc_scale)))
        return out
    return back(raw_words), {"quality": q, "preprocess": t.record()}, back(cross_words)


def _engine_ok(engine: str) -> bool:
    base = "tesseract" if engine.startswith("tesseract") else ("paddleocr" if engine.startswith("paddleocr") else engine)
    return engines.ENGINES[base][0]()


def _num(text: str | None) -> str:
    return re.sub(r"[^0-9.<>]", "", text or "")


# Report-header labels: a line carrying one of these is patient/report metadata, never a result row, even when OCR
# merges two header fields onto one line ("Patient Name : ...   Age/Sex : 25 Y/F").
_META_LABEL = re.compile(r"\b(patient\s*name|age\s*/\s*(sex|gender)|(sex|gender)\s*/\s*age"
                         r"|sample\s*(collected|type|date|id)"
                         r"|lab\s*no|ref\.?\s*by|referred\s*by|report(ed)?\s*(date|on|id|no)|reported(?=\s*[:\-])|uhid"
                         r"|registered\s*on|collected(?=\s*[:\-])"
                         r"|tel|phone|mobile|e-?mail|www|website|fax)\b",
                         re.I)


# "Name : value unit (Ref: range) [H]" - one result per line, common in Indian package reports (OCR-07). Every
# part except the name and the value is optional; nothing absent is filled in.
_COLON_LINE = re.compile(
    r"^(?P<name>[A-Za-z(][^:]{1,80}?)\s*:\s*(?P<value>(?:[<>]=?\s*)?\d+(?:[.,]\d+)?)(?P<flagin>[HL](?![a-z]))?"
    r"\s*(?P<unit>(?![(\[])[^\s(\[]{1,20})?"
    r"\s*(?:\(\s*(?:bio\.?\s*)?ref(?:erence)?\.?(?:\s*(?:range|interval))?\s*[:\-]?\s*(?P<range>[^)]{1,60})\))?"
    r"\s*(?:\[\s*(?P<flag>[HL*]|high|low)\s*\])?\s*$", re.I)


_RANGE_WORD_AT_END = re.compile(r"\d.*\b(normal|ref(?:erence)?|range|interval|expected|desirable|limits?)\.?$", re.I)


def _parse_colon_line(ln: Line) -> RawObservation | None:
    text = " ".join(ln.text.replace("–", "-").replace("—", "-").split())
    m = _COLON_LINE.match(text)
    if not m or _META_LABEL.search(text):
        return None
    name = m["name"].strip(" .-")
    if "|" in name or name.count("(") != name.count(")") or _RANGE_WORD_AT_END.search(name):
        # Audit package 3 (AUD-03-001): the colon belongs to a printed interval, not to a name. "Glucose ... 104 mg/dL
        # (Normal: 70-100)" was read here as value 70 and then dropped; the line parser reads it correctly.
        return None
    if len(re.sub(r"[^A-Za-z]", "", name)) < 2:
        return None
    flag = m["flag"] or m["flagin"]
    return RawObservation(printed_name=name[:200], value_text=re.sub(r"\s+", "", m["value"])[:60],
                          unit_text=(m["unit"] or None) and m["unit"].rstrip(".,;")[:40],
                          reference_range_text=(m["range"] or None) and " ".join(m["range"].split())[:120],
                          flag_text=(flag or None) and flag.upper()[:20], page=ln.page,
                          source="ocr" if ln.source == "ocr" else "pdf_text", source_text=text[:400],
                          line_confidence=max(0.0, min(1.0, float(ln.confidence))))


class _Run:
    """One document on its way through the stages of `analyse_document`. Each stage reads and adds to this state."""

    def __init__(self, cfg: dict, engine: str, profile_scan: str, profile_photo: str, crosscheck: str | None) -> None:
        self.cfg, self.engine, self.crosscheck = cfg, engine, crosscheck
        self.profile_scan, self.profile_photo = profile_scan, profile_photo
        self.deadline = _Deadline(float(cfg.get("LAB_PROCESS_DEADLINE_SECONDS", 240)), cfg.get("LAB_STOP_CHECK"))
        self.started = time.perf_counter()
        self.now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.cat = get_catalogue()
        self.parser = ReportParser(self.cat)
        self.page_words: dict[int, list[Word]] = {}
        self.cross_words: dict[int, list[Word]] = {}
        self.page_meta: dict[int, dict] = {}
        self.analysis: dict = {"version": DOCINTEL_VERSION, "engine": None, "engine_version": None}
        self.picture_list: list[dict] = []      # pictures on pages whose text layer was used: their content is not read
        self.ocr_used = False
        self.lines: list[Line] = []
        self.line_words: list[list[Word]] = []
        self.table_rows: list[layout.TableRow] = []
        self.used_words: set[int] = set()
        self.header_rows_found = 0
        self.meta_obj, self.used_lines = self.parser._metadata([])
        self.specimen_page: dict[int, str] = {}
        self.fasting: dict | None = None
        self.results: list[N.ObservationResult] = []
        self.evidence: list[dict] = []
        self.read_words: set[int] = set()       # words of rows that became an observation
        self.unexplained: set[int] = set()      # words of those rows holding a number the observation does not explain
        self.listed: list[dict] = []            # lines that could hold a result and were not used

    # ------------------------------------------------------------------ pages -> words
    def read_pdf(self, data: bytes) -> None:
        import pymupdf
        try:
            opened = pymupdf.open(stream=data, filetype="pdf")
        except Exception as exc:  # noqa: BLE001 - malformed input fails closed with a controlled code
            raise _fail("text_unrecoverable", "unsupported") from exc
        with opened as doc:
            cls = classify.classify_pdf(doc)
            self.analysis["document"] = {"class": cls["class"], "pdf_kind": cls["pdf_kind"]}
            self.analysis["coordinate_space"] = "pdf_points"
            if cls["class"] == "unsupported":
                raise _fail("text_unrecoverable", "unsupported")
            for pinfo, page in zip(cls["pages"], doc):
                self.deadline.check()
                p = pinfo["page"]
                if pinfo["route"] == "blank":
                    self.page_meta[p] = {"route": "blank"}
                    continue
                if pinfo["route"] == "native_text":
                    self.page_words[p] = [Word(w[4], w[0], w[1], w[2], w[3], 1.0, (w[5], w[6]))
                                          for w in page.get_text("words")]
                    self.page_meta[p] = {"route": "native_text", "size": [page.rect.width, page.rect.height]}
                    self.picture_list += [{"page": p, "bbox": b} for b in unread.pictures(page)]
                    continue
                if not _engine_ok(self.engine):
                    raise _fail("ocr_unavailable", cls["class"])
                dpi = int(self.cfg.get("LAB_OCR_DPI", 300))
                w_in, h_in = page.rect.width / 72, page.rect.height / 72
                while dpi > 72 and (w_in * dpi) * (h_in * dpi) > self.cfg["LAB_MAX_IMAGE_PIXELS"]:
                    dpi -= 25
                pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
                gray = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy()
                words, meta, cw = _ocr_page(gray, self.profile_scan, self.engine, self.cfg, is_photo=False,
                                            to_doc_scale=72 / dpi, crosscheck=self.crosscheck)
                self.ocr_used = True
                self.page_words[p], self.cross_words[p] = words, cw
                self.page_meta[p] = {"route": "ocr", "render_dpi": dpi, "size": [page.rect.width, page.rect.height],
                                     **meta}

    def read_image(self, data: bytes) -> None:
        from PIL import ImageOps

        from ..files import open_image
        img = open_image(data, self.cfg)
        cls = classify.classify_image(img, data, "jpeg" if data[:3] == b"\xff\xd8\xff" else
                                      ("png" if data[:4] == b"\x89PNG" else "heic"))
        self.analysis["document"] = {"class": cls["class"], "features": cls["features"]}
        self.analysis["coordinate_space"] = "image_pixels_after_exif_orientation"
        if cls["class"] == "unsupported":
            raise _fail("not_a_document_image", "unsupported")
        if not _engine_ok(self.engine):
            raise _fail("ocr_unavailable", cls["class"])
        img = ImageOps.exif_transpose(img).convert("L")
        gray = np.asarray(img).copy()
        is_photo = cls["class"] == "mobile_photograph"
        if is_photo:
            pre_q = quality.assess(gray, is_photo=True)
            if set(pre_q["issues"]) & set(quality.REFUSE_ISSUES):
                self.analysis["pages"] = {1: {"route": "ocr", "quality": pre_q}}
                raise _fail("image_too_blurry", cls["class"])
        words, meta, cw = _ocr_page(gray, self.profile_photo if is_photo else self.profile_scan, self.engine, self.cfg,
                                    is_photo=is_photo, to_doc_scale=1.0, crosscheck=self.crosscheck)
        self.ocr_used = True
        self.page_words[1], self.cross_words[1] = words, cw
        self.page_meta[1] = {"route": "ocr", "size": [gray.shape[1], gray.shape[0]], **meta}

    # ------------------------------------------------------------------ layout -> rows, lines, table rows
    def build_lines(self) -> None:
        for p in sorted(self.page_words):
            self.page_words[p] = unread.split_leaders(self.page_words[p])
            rows, trs = layout.reconstruct(p, self.page_words[p])
            source = "ocr" if self.page_meta[p]["route"] == "ocr" else "pdf_text"
            self.header_rows_found += sum(1 for r in rows if layout.header_columns(r))
            for tr in trs:
                for w in tr.all_words():
                    self.used_words.add(id(w))
            self.table_rows.extend(trs)
            for r in rows:
                conf = 0.97 if source == "pdf_text" else round(min(sum(w.conf for w in r.words) / len(r.words), 0.97), 3)
                self.lines.append(Line(p, r.text, source, conf))
                self.line_words.append(r.words)
        self.meta_obj, self.used_lines = self.parser._metadata(self.lines)
        for ln in self.lines:
            m = _SPECIMEN_LINE.search(ln.text)
            if m and ln.page not in self.specimen_page:
                self.specimen_page[ln.page] = m["v"].strip()
            f = _FASTING_LINE.search(ln.text)
            if f and self.fasting is None:
                self.fasting = {"text": f["v"].strip(), "source": "extracted", "page": ln.page}

    # ------------------------------------------------------------------ rows -> observations
    def _engines_disagree(self, page: int, val_words: list[Word]) -> bool:
        """Engine cross-check on the value cell (OCR pages only)."""
        cw = self.cross_words.get(page) or []
        if not cw or not val_words:
            return False
        bx = layout.box_of(val_words)
        pad = (bx[3] - bx[1]) * 0.3
        near = [w for w in cw if w.x1 > bx[0] - pad and w.x0 < bx[2] + pad and w.y1 > bx[1] - pad
                and w.y0 < bx[3] + pad]
        other = _num(" ".join(w.text for w in sorted(near, key=lambda w: w.x0)))
        mine = _num(" ".join(w.text for w in val_words))
        return bool(other and mine and other != mine and not other.startswith(mine))

    def _evidence(self, raw: RawObservation, cells: dict[str, list[Word]], method_words: list[Word],
                  all_words: list[Word], **rest) -> dict:
        native = raw.source != "ocr"
        sp = _SPECIMEN.search(raw.printed_name)
        method_text = layout.join_words(cells.get("method", [])) or None
        if method_words:
            mm = layout._METHOD_LINE.match(layout.join_words(method_words))
            method_text = mm["m"].strip() if mm else method_text
        return {
            "version": DOCINTEL_VERSION, "page": raw.page, "bbox": layout.orig_box(all_words),
            "page_size": self.page_meta[raw.page].get("size"),
            "coordinate_space": self.analysis["coordinate_space"],
            "cells": {k: {"text": layout.join_words(v), "bbox": layout.orig_box(v)} for k, v in cells.items() if v},
            "route": self.page_meta[raw.page]["route"],
            "engine": "pdf_text_layer" if native else self.engine,
            "engine_version": "pymupdf" if native else engines.version_of(self.engine),
            "preprocess": None if native else {
                "version": preprocess.PREPROCESS_VERSION,
                "profile": self.page_meta[raw.page]["preprocess"]["steps"][0].get("profile")},
            "extracted_at": self.now,
            "method": {"text": method_text, "source": "extracted", "bbox": layout.orig_box(method_words)
                       if method_words else (layout.orig_box(cells["method"]) if cells.get("method") else None)}
            if method_text else {"text": None, "source": "not_printed"},
            "specimen": {"text": sp.group(0), "source": "extracted_from_name"} if sp else
            ({"text": self.specimen_page[raw.page], "source": "extracted_from_page"} if raw.page in self.specimen_page
             else {"text": None, "source": "not_printed"}),
            **rest,
        }

    def _add(self, raw: RawObservation, cells: dict[str, list[Word]], association: str, row_issues: list[str],
             method_words: list[Word], value_issue_codes: list[str], unit_hint: str | None, section: str | None) -> None:
        if _DATE_LIKE.fullmatch((raw.value_text or "") + (raw.unit_text or "")):
            return   # a date ("02" + "/02/2026"), never a laboratory value
        res = N.normalize(raw, self.cat, low_confidence=self.cfg.get("LAB_LOW_CONFIDENCE", 0.80))
        mapping = self.cat.lookup(raw.printed_name)
        ident = identity.classify(raw.printed_name, mapping)
        for code in value_issue_codes:
            if code not in res.warnings:
                res.warnings.append(code)
        mag = values.magnitude_check(raw.value_text, raw.reference_range_text, ocr=raw.source == "ocr")
        if mag:
            res.warnings.append(mag)
        if raw.source == "ocr":
            res.warnings.extend(c for c in values.range_ocr_issues(raw.reference_range_text) if c not in res.warnings)
        rinfo = values.range_structure(raw.reference_range_text)
        if _METHOD_IN_NAME.search(raw.printed_name):
            row_issues = [*row_issues, "method_text_in_name"]
        if association != "header_columns" or row_issues:
            res.warnings.append("table_association_uncertain")
        if ident["class"] == "candidate" and "fuzzy_mapping" not in res.warnings:
            res.warnings.append("identity_candidate")
        native = raw.source != "ocr"
        all_words = [w for ws in cells.values() for w in ws] + list(method_words)
        val_words = cells.get("result", [])
        if not native and self._engines_disagree(raw.page, val_words):
            res.warnings.append("engine_disagreement")
        unit_ok = "missing_unit" not in res.warnings and "unrecognized_unit" not in res.warnings and \
            "unit_not_expected_for_test" not in res.warnings
        conf = confidence.assess(native=native, value_words_conf=[w.conf for w in val_words],
                                 row_words_conf=[w.conf for w in all_words], identity=ident, warnings=res.warnings,
                                 association=association, row_issues=row_issues, unit_ok=unit_ok, range_info=rinfo,
                                 range_words_conf=[w.conf for w in cells.get("range", [])],
                                 unit_words_conf=[w.conf for w in cells.get("unit", [])], engine=self.engine)
        ev = self._evidence(raw, cells, method_words, all_words, association=association, row_issues=row_issues,
                            section=section, identity=ident, range_structure=rinfo, unit_hint=unit_hint, **conf)
        self.results.append(res)
        self.evidence.append(ev)
        self.read_words.update(id(w) for w in all_words)
        if association == "header_columns":
            self.unexplained.update(id(w) for w in unread.extra_words(cells, self.cat))
        elif unread.leftover_in_range(raw.reference_range_text, self.cat):
            self.unexplained.update(id(w) for w in all_words)

    def read_tables(self) -> None:
        for tr in self.table_rows:
            self.deadline.check()
            name = layout.join_words(tr.cells.get("name", []))
            cell = values.parse_result_cell(layout.join_words(tr.cells.get("result", [])))
            unit = layout.join_words(tr.cells.get("unit", [])) or None
            if not unit and cell["unit_hint"] and (self.cat.resolve_unit(cell["unit_hint"])
                                                   or _MULTIPLIER_PREFIX.match(cell["unit_hint"])):
                unit = cell["unit_hint"]   # "x10^3/uL" printed in the result cell keeps its multiplier
            if cell["multiplier"]:   # kept with the unit, as the legacy parser does ("x10^3/uL"); never converted
                unit = cell["multiplier"] + (unit or "")
            flag = layout.join_words(tr.cells.get("flag", [])) or cell["flag_text"]
            rng = layout.join_words(tr.cells.get("range", []), gap_factor=99) or None
            if not name or cell["value_text"] is None:
                continue
            if not (unit or rng or self.cat.lookup(name).test is not None):
                continue   # same rule as the legacy parser: an unmapped name with no unit and no range is not a result
            source = "ocr" if self.page_meta[tr.page]["route"] == "ocr" else "pdf_table"
            words = tr.all_words()
            conf = 0.97 if source != "ocr" else round(min(sum(w.conf for w in words) / max(len(words), 1), 0.97), 3)
            text = "  ".join(layout.join_words(v) for v in tr.cells.values() if v)
            raw = RawObservation(printed_name=" ".join(name.split())[:200], value_text=cell["value_text"][:60],
                                 unit_text=unit[:40] if unit else None,
                                 reference_range_text=" ".join(rng.split())[:120] if rng else None,
                                 flag_text=(flag or None) and flag[:20], page=tr.page, source=source,
                                 source_text=text[:400], line_confidence=conf)
            codes = [c for c in cell["issues"] if c in ("ocr_confusable_characters", "negative_value",
                                                         "unreadable_number")]
            if cell["qualitative"]:
                codes.append("qualitative_result")
            self._add(raw, tr.cells, "header_columns", tr.issues, tr.method_line, codes, cell["unit_hint"], tr.section)

    def read_lines(self) -> None:
        """Line-pattern fallback for rows outside reconstructed tables (e.g. "Haemoglobin : 13.4 g/dL (13-17)")."""
        for idx, (ln, ws) in enumerate(zip(self.lines, self.line_words)):
            if idx in self.used_lines or any(id(w) in self.used_words for w in ws):
                continue
            if (layout._END.search(ln.text) or _META_LABEL.search(ln.text)
                    or any(layout.header_columns(r) for r in [layout.Row(ws, 0, 1)])):
                continue
            raw = _parse_colon_line(ln) or self.parser._parse_result(ln)
            if raw is None or unread.is_printed_limit(raw.printed_name, ln.text, self.cat):
                continue
            interval = values.range_structure(raw.reference_range_text)["structure"] not in ("unparsed", "absent")
            if self.cat.lookup(raw.printed_name).test is None and not interval and \
                    not (raw.unit_text and self.cat.resolve_unit(raw.unit_text)):
                # an unmapped name needs a recognised unit or a printed interval to count as a result. Holdout
                # finding (docs/evaluation/PHASE21_OCR_BENCHMARK.md): invoice lines ("Consultation 1") and
                # prescription lines ("Tab Example 500") were otherwise offered as laboratory results.
                continue
            self._add(raw, {"name": ws}, "line_pattern", [], [], [], None, None)

    def list_unread(self) -> None:
        """AUD-03-001: every line that could hold a result and was not used is reported, never dropped."""
        listed = self.listed
        for idx, (ln, ws) in enumerate(zip(self.lines, self.line_words)):
            ids = {id(w) for w in ws}
            if ids & self.unexplained:
                why = unread.MORE_NUMBERS
            elif ids & self.read_words or idx in self.used_lines or layout.header_columns(layout.Row(ws, 0, 1)):
                continue
            else:
                why = unread.why_unread(ln.text, self.cat)
            if why:
                listed.append({"page": ln.page, "text": ln.text[:200], "bbox": layout.orig_box(ws), "reason": why})
        self.analysis["unread_lines"] = unread.report(listed, self.picture_list)

    # ------------------------------------------------------------------ checks across the document
    def nothing_found(self) -> ExtractionFailed:
        doc_class = self.analysis["document"]["class"]
        recovered = sum(len(x.text.replace(" ", "")) for x in self.lines)
        if recovered < classify.MIN_TEXT_CHARS:
            return _fail("text_unrecoverable", "unsupported" if doc_class != "mobile_photograph" else doc_class)
        self.analysis["document"]["class"] = "non_laboratory" if not self.header_rows_found else doc_class
        return _fail("no_results_found" if self.header_rows_found else "not_a_lab_report",
                     self.analysis["document"]["class"])

    def check_document(self) -> None:
        """Multi-page analysis, quarantine, duplicates and field confidence."""
        page_lines: dict[int, list[str]] = {p: [] for p in self.page_words}
        for ln in self.lines:
            page_lines[ln.page].append(ln.text)
        pa = pages.analyse(page_lines)
        self.analysis["page_analysis"] = pa
        dup_of = {pg["page"]: pg["duplicate_of"] for pg in pa["pages"] if "duplicate_of" in pg}
        for res, ev in zip(self.results, self.evidence):
            if ev["page"] in pa["quarantined_pages"]:
                res.warnings.append("page_patient_mismatch")
                ev["quarantined"] = True
                ev["uncertain_fields"] = sorted(set(ev["uncertain_fields"]) | {"row"})
                ev["required_fields"] = sorted(set(ev["required_fields"]) | {"row"})
                ev["needs_review"] = True
            if ev["page"] in dup_of:
                ev["duplicate_page_of"] = dup_of[ev["page"]]
        N.cross_check(self.results)
        for res, ev in zip(self.results, self.evidence):
            extra = {confidence.FIELD_OF_WARNING[w] for w in res.warnings if w in confidence.FIELD_OF_WARNING}
            ev["uncertain_fields"] = sorted(set(ev["uncertain_fields"]) | extra)
            required = {confidence.FIELD_OF_WARNING[w] for w in res.warnings if w in confidence.REQUIRED_WARNINGS}
            ev["required_fields"] = sorted(set(ev["required_fields"]) | required)
            # Phase 21B post-hold-out (v2 H040): rows on a page detected as a duplicate of another page were only
            # highlighted on text pages. The user must keep or exclude each such row before confirming. (Repeats and
            # conflicts within one report keep their Phase 20 handling: highlighted here, de-duplicated or excluded
            # from engines by the data-quality layer.)
            if ev.get("duplicate_page_of"):
                ev["required_fields"] = sorted(set(ev["required_fields"]) | {"row"})
                ev["uncertain_fields"] = sorted(set(ev["uncertain_fields"]) | {"row"})
            ev["needs_review"] = bool(ev["uncertain_fields"])
            # findings normalisation cannot recompute from the raw text; the service re-applies them until the user
            # corrects or verifies the field concerned
            ev["field_warnings"] = {w: confidence.FIELD_OF_WARNING.get(w, "row") for w in res.warnings
                                    if w in EXTRACTION_ONLY_WARNINGS}

    def finish(self) -> DocumentResult:
        pa = self.analysis["page_analysis"]
        report_warns = N.report_warnings(self.meta_obj)
        for f in pa["findings"]:
            if f not in report_warns:
                report_warns.append(f)
        q_issues = sorted({i for m in self.page_meta.values() for i in (m.get("quality") or {}).get("issues", [])})
        for i in q_issues:
            report_warns.append(f"image_{i}")
        if self.picture_list:
            report_warns.append("picture_not_read")
        self.analysis["report_warnings"] = [w for w in report_warns if w in pa["findings"] or w.startswith("image_")
                                            or w == "picture_not_read"]
        if self.listed:                         # open until the person has checked each line (labs.service)
            report_warns.append("unread_lines")
        self.analysis["fasting"] = self.fasting or {"text": None, "source": "not_printed"}
        at = _TIME.search(self.meta_obj.sample_date_text or "")
        self.analysis["collection_time"] = {"text": at.group(0), "source": "extracted"} if at else \
            {"text": None, "source": "not_printed"}
        self.analysis["quality_issues"] = q_issues
        self.analysis["elapsed_seconds"] = round(time.perf_counter() - self.started, 3)
        ocr_conf = [w.conf for p, ws in self.page_words.items() if self.page_meta[p]["route"] == "ocr" for w in ws]
        routes = [m["route"] for m in self.page_meta.values()]
        stats = {"pages": len(routes), "text_pages": routes.count("native_text"), "ocr_pages": routes.count("ocr"),
                 "table_rows": len(self.table_rows), "lines": len(self.lines), "observations": len(self.results),
                 "mean_ocr_confidence": round(sum(ocr_conf) / len(ocr_conf), 3) if ocr_conf else None,
                 "extractor_version": DOCINTEL_VERSION, "document_class": self.analysis["document"]["class"],
                 "needs_review": sum(1 for e in self.evidence if e["needs_review"]), "unread_lines": len(self.listed),
                 "elapsed_seconds": self.analysis["elapsed_seconds"], "engine": self.analysis["engine"]}
        if ocr_conf and not stats["text_pages"] and stats["mean_ocr_confidence"] < 0.40:
            raise _fail("text_unrecoverable", self.analysis["document"]["class"])
        return DocumentResult(ExtractionResult(self.meta_obj, self.results, report_warns, stats), self.evidence,
                              self.analysis, self.lines)


def analyse_document(data: bytes, kind: str, cfg: dict, *, engine: str | None = None,
                     profile_scan: str | None = None, profile_photo: str | None = None,
                     crosscheck: str | None = None) -> DocumentResult:
    engine = engine or cfg.get("LAB_OCR_ENGINE", "tesseract_psm4")
    profile_scan = profile_scan or cfg.get("LAB_PREPROCESS_SCAN", "scan")
    profile_photo = profile_photo or cfg.get("LAB_PREPROCESS_PHOTO", "photo")
    crosscheck = crosscheck if crosscheck is not None else cfg.get("LAB_OCR_CROSSCHECK")
    if crosscheck and not _engine_ok(crosscheck):
        crosscheck = None
    run = _Run(cfg, engine, profile_scan, profile_photo, crosscheck)
    if kind == "pdf":
        run.read_pdf(data)
    else:
        run.read_image(data)
    run.deadline.check()
    if run.ocr_used:
        run.analysis["engine"], run.analysis["engine_version"] = engine, engines.version_of(engine)
        if crosscheck:
            run.analysis["crosscheck_engine"] = {"engine": crosscheck, "version": engines.version_of(crosscheck)}
    run.analysis["pages"] = run.page_meta
    run.build_lines()
    run.read_tables()
    run.read_lines()
    run.list_unread()
    if not run.results:
        raise run.nothing_found()
    run.check_document()
    return run.finish()


_ = io
