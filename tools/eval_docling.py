"""
Phase 21B OCR comparison: Docling (layout + TableFormer table structure) as an alternative table reconstructor.

EVALUATION ONLY. Not used by the application and never installed by requirements*.txt. Runs locally; models come
from the local Hugging Face cache (HF_HUB_OFFLINE=1 at evaluation time). OCR inside Docling uses the local Tesseract
CLI, so differences against the default pipeline come from Docling's layout and table-structure models.

Docling returns table grids, not words, so rows are mapped to observations here: header cells are classified by
heading words (name / result / unit / reference / method / flag) and each body row becomes one raw observation,
validated by the same labs.normalize.normalize as the application. Docling reports no field confidence, so every
row is treated as needing review (as RapidOCR was in Phase 21).

    python tools/evaluate_phase21.py --docs DIR --pipeline docling --cases FILE
"""
from __future__ import annotations

import io
import re
from functools import lru_cache

_HEAD = [("name", re.compile(r"test|investigation|parameter|description|examination", re.I)),
         ("value", re.compile(r"result|value|observed", re.I)),
         ("unit", re.compile(r"unit", re.I)),
         ("range", re.compile(r"ref|interval|range|normal", re.I)),
         ("method", re.compile(r"method", re.I)),
         ("flag", re.compile(r"^\s*flag\s*$", re.I))]


@lru_cache(maxsize=1)
def _converter():
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, TesseractCliOcrOptions
    from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption
    opts = PdfPipelineOptions(do_ocr=True, do_table_structure=True,
                              ocr_options=TesseractCliOcrOptions(lang=["eng"], force_full_page_ocr=False))
    opts.table_structure_options.do_cell_matching = True
    import os
    if os.environ.get("DOCLING_ARTIFACTS_PATH"):      # pre-downloaded models: no network at evaluation time
        opts.artifacts_path = os.environ["DOCLING_ARTIFACTS_PATH"]
    return DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts),
                                             InputFormat.IMAGE: ImageFormatOption(pipeline_options=opts)})


def _columns(header: list[str]) -> dict[str, int]:
    cols: dict[str, int] = {}
    for i, h in enumerate(header):
        for role, rx in _HEAD:
            if role not in cols and rx.search(h or ""):
                cols[role] = i
                break
    return cols


def run_docling(data: bytes, name: str) -> dict:
    from docling.datamodel.base_models import DocumentStream

    from preventvital.labs.normalize import normalize
    from preventvital.labs.schemas import RawObservation
    out = {"class": None, "failed": None, "observations": [], "page_text": {}}
    try:
        doc = _converter().convert(DocumentStream(name=name, stream=io.BytesIO(data))).document
    except Exception as exc:  # noqa: BLE001 - evaluation: record the failure and continue
        out["failed"] = f"docling_error:{type(exc).__name__}"
        return out
    out["class"] = "docling"
    for item, _ in doc.iterate_items():
        text = getattr(item, "text", None)
        if text and getattr(item, "prov", None):
            out["page_text"].setdefault(item.prov[0].page_no, []).append(text)
    for table in doc.tables:
        grid = [[(c.text or "").strip() for c in row] for row in table.data.grid]
        if len(grid) < 2:
            continue
        cols = _columns(grid[0])
        if "name" not in cols or "value" not in cols:
            continue
        page = table.prov[0].page_no if table.prov else 1
        for row in grid[1:]:
            def cell(role, row=row, cols=cols):
                i = cols.get(role)
                return row[i] if i is not None and i < len(row) and row[i] else None
            if not cell("name") or not cell("value"):
                continue
            try:
                raw = RawObservation(printed_name=cell("name")[:200], value_text=(cell("value") or "")[:60] or None,
                                     unit_text=(cell("unit") or "")[:40] or None,
                                     reference_range_text=(cell("range") or "")[:120] or None,
                                     flag_text=(cell("flag") or "")[:20] or None, page=page, source="ocr",
                                     source_text=" | ".join(row)[:400], line_confidence=0.5)
            except Exception:  # noqa: BLE001 - a row the schema rejects is not an observation
                continue
            res = normalize(raw)
            out["observations"].append({
                "page": page, "name": raw.printed_name, "value": raw.value_text, "unit": raw.unit_text,
                "range": raw.reference_range_text, "flag": raw.flag_text, "method": cell("method"),
                "test_id": res.normalized.test_id, "needs_review": True})
    return out
