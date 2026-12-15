"""File bytes -> metadata + normalised result candidates + warnings (no database)."""
from __future__ import annotations

from dataclasses import dataclass, field

from .catalogue import get_catalogue
from .normalize import ObservationResult, cross_check, normalize, report_warnings
from .parser import ReportParser
from .schemas import ReportMetadata
from .textract import ExtractionFailed, extract_text

EXTRACTOR_VERSION = "labs-extract-0.1.0"


@dataclass
class ExtractionResult:
    metadata: ReportMetadata
    observations: list[ObservationResult]
    report_warnings: list[str]
    stats: dict = field(default_factory=dict)


def run_extraction(data: bytes, kind: str, cfg: dict) -> ExtractionResult:
    """Raises ExtractionFailed(code) when text or results cannot be reliably recovered."""
    text = extract_text(data, kind, cfg)
    metadata, raws = ReportParser(get_catalogue()).parse(text.lines)
    results = [normalize(r, low_confidence=cfg["LAB_LOW_CONFIDENCE"]) for r in raws]
    cross_check(results)
    if not results:
        raise ExtractionFailed("no_results_found")
    stats = {"pages": text.pages, "text_pages": text.text_pages, "ocr_pages": text.ocr_pages,
             "table_rows": text.table_rows, "lines": len(text.lines), "observations": len(results),
             "mean_ocr_confidence": round(sum(text.ocr_confidences) / len(text.ocr_confidences), 3)
             if text.ocr_confidences else None, "extractor_version": EXTRACTOR_VERSION}
    return ExtractionResult(metadata, results, report_warnings(metadata), stats)
