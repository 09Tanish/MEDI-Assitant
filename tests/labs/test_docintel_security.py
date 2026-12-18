"""Phase 21 document-processing security (OCR-18): hostile or broken inputs fail closed, quickly and quietly."""
from __future__ import annotations

import io
import logging

import pymupdf
import pytest
from PIL import Image

from preventvital.config import load_config
from preventvital.labs.docintel import render
from preventvital.labs.docintel.pipeline import analyse_document
from preventvital.labs.files import UploadRejected
from preventvital.labs.textract import ExtractionFailed

from .conftest import sample

CFG = load_config("testing")


@pytest.mark.parametrize("data", [b"%PDF-1.7\n" + b"\x00" * 64, b"%PDF-1.4\n1 0 obj << /Type /Catalog >>\n%%EOF",
                                  b"%PDF-" + b"A" * 5000])
def test_malformed_pdf_fails_closed(data):
    # upload validation rejects these first (tests/labs/test_files.py); this is the defence behind it
    with pytest.raises(ExtractionFailed) as exc:
        analyse_document(data, "pdf", CFG)
    assert exc.value.code == "text_unrecoverable"


def test_truncated_image_fails_closed():
    buf = io.BytesIO()
    Image.new("L", (800, 1000), 255).save(buf, "PNG")
    with pytest.raises(UploadRejected) as exc:
        analyse_document(buf.getvalue()[:200], "image", CFG)
    assert exc.value.code == "corrupt_file"


def test_render_rejects_bad_pages_and_regions():
    data, _ = sample("report_text_basic")
    with pytest.raises(render.RenderError):
        render.page_png(data, "pdf", 0, CFG)
    with pytest.raises(render.RenderError):
        render.page_png(data, "pdf", 99, CFG)
    with pytest.raises(render.RenderError):
        render.page_png(b"not a pdf", "pdf", 1, CFG)
    for bad in ([1, 2, 3], [float("nan"), 0, 10, 10], ["a", 0, 1, 1], [10, 10, 5, 5]):
        with pytest.raises(render.RenderError):
            render.region_png(data, "pdf", 1, bad, CFG)


def test_rendered_preview_size_is_bounded():
    doc = pymupdf.open()
    doc.new_page(width=14400, height=14400)              # 200 x 200 inch page
    png, info = render.page_png(doc.tobytes(), "pdf", 1, CFG)
    assert info["width"] <= render.PAGE_MAX_WIDTH and len(png) < 5_000_000


def test_no_report_content_in_logs(caplog):
    caplog.set_level(logging.DEBUG)
    data, _ = sample("report_text_basic")
    res = analyse_document(data, "pdf", CFG)
    assert res.extraction.observations
    for secret in ("HbA1c", "6.1", "Asha", "Sunrise", "mg/dL"):
        assert secret not in caplog.text


def test_analysis_record_holds_no_names_or_free_text():
    data, _ = sample("report_text_basic")
    res = analyse_document(data, "pdf", CFG)
    blob = repr(res.analysis)
    assert "Asha" not in blob and "Verma" not in blob          # patient identity is fingerprinted, never stored
