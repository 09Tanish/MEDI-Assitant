"""Phase 21 document-intelligence units (OCR-01..13). Synthetic inputs only; nothing here is a real report."""
from __future__ import annotations

import io

import numpy as np
import pymupdf
import pytest
from PIL import Image

from preventvital.config import load_config
from preventvital.labs.catalogue import get_catalogue
from preventvital.labs.docintel import classify, confidence, identity, layout, pages, preprocess, quality, values
from preventvital.labs.docintel.engines import Word
from preventvital.labs.docintel.pipeline import _DATE_LIKE, _META_LABEL, _parse_colon_line, analyse_document

from preventvital.labs.textract import ExtractionFailed, Line

from .conftest import needs_ocr, sample

CFG = load_config("testing")


def W(text, x0, y0, x1=None, y1=None, conf=0.99):
    return Word(text, x0, y0, x1 if x1 is not None else x0 + 8 * len(text), y1 if y1 is not None else y0 + 10, conf)


# ------------------------------------------------------------------ OCR-09 numbers: detect, never correct
@pytest.mark.parametrize("cell,value,flag", [("6.1 H", "6.1", "H"), (": 104", "104", None), ("| 4.5", "4.5", None),
                                             ("<150", "<150", None), ("13.4 (L)", "13.4", "L")])
def test_result_cell_keeps_value_exactly(cell, value, flag):
    out = values.parse_result_cell(cell)
    assert out["value_text"] == value and out["flag_text"] == flag


@pytest.mark.parametrize("cell", ["6.O", "1l.2", "S.4"])
def test_confusable_characters_are_flagged_and_kept(cell):
    out = values.parse_result_cell(cell)
    assert out["value_text"] == cell                        # never "corrected" to 6.0 / 11.2 / 5.4
    assert "ocr_confusable_characters" in out["issues"]


def test_negative_value_is_kept_with_its_sign():
    out = values.parse_result_cell("-2.5")
    assert out["value_text"].startswith(("-", "−")) and "negative_value" in out["issues"]


def test_qualitative_cells_are_not_numbers():
    assert values.parse_result_cell("Nil")["qualitative"] is True
    assert values.parse_result_cell("Positive (++)")["qualitative"] is True


def test_magnitude_check_flags_but_does_not_change():
    assert values.magnitude_check("45", "3.5 - 7.2", ocr=True) == "possible_magnitude_error"
    assert values.magnitude_check("45", "3.5 - 7.2", ocr=False) is None   # native text: needs >= 8x
    assert values.magnitude_check("72", "3.5 - 7.2", ocr=False) == "possible_magnitude_error"
    assert values.magnitude_check("5.1", "3.5 - 7.2", ocr=True) is None
    assert values.magnitude_check("45", None, ocr=True) is None            # no printed interval -> no opinion


@pytest.mark.parametrize("text,bad", [("<4)", True), ("| 17 - 43", True), ("3.5 - 7.2 !", True), ("S.1 - 7.2", True),
                                      ("3.5 - 7.2", False), ("< 200", False), ("1st Trimester: 0.1 - 2.5", False),
                                      (None, False)])
def test_range_ocr_issues(text, bad):
    assert bool(values.range_ocr_issues(text)) is bad


@pytest.mark.parametrize("text,structure,usable", [
    ("70 - 100", "two_sided", True), ("< 200", "one_sided", True), ("M: 13-17 F: 12-15", "stratified", False),
    (None, "absent", False),
    ("Nil", "qualitative", False), ("Desirable < 200 Borderline 200 - 239 High >= 240", "categorical", False)])
def test_range_structure_never_invents_an_interval(text, structure, usable):
    r = values.range_structure(text)
    assert r["structure"] == structure and r["usable_for_comparison"] is usable


# ------------------------------------------------------------------ OCR-08 identity
def test_identity_classes():
    cat = get_catalogue()
    assert identity.classify("HbA1c", cat.lookup("HbA1c"))["class"] == "exact"
    ldl = identity.classify("LDL Cholesterol (Direct)", cat.lookup("LDL Cholesterol"))
    assert ldl["class"] == "method_dependent" and ldl["method_qualifier"] == "direct"
    assert identity.classify("Apolipoprotein B", cat.lookup("Apolipoprotein B"))["class"] == "unsupported"


# ------------------------------------------------------------------ OCR-05 layout
def test_join_words_is_line_aware():
    words = [W("Ref.", 300, 0), W("Bio.", 260, 0), W("Interval", 340, 0), W("Method", 300, 14)]
    assert layout.join_words(words) == "Bio. Ref. Interval Method"


def test_header_segmentation_splits_glued_labels():
    row = layout.Row([W("Test", 10, 0), W("Name", 50, 0), W("Result", 200, 0), W("Units", 300, 0),
                      W("Bio.", 400, 0), W("Ref.", 440, 0), W("Interval", 480, 0)], 5, 10)
    labels = [c for c, _ in layout.header_columns(row)]
    assert labels == ["name", "result", "unit", "range"]


def test_header_requires_name_and_result():
    row = layout.Row([W("Units", 10, 0), W("Interval", 100, 0), W("Flag", 200, 0)], 5, 10)
    assert layout.header_columns(row) is None


def test_orig_box_reports_original_coordinates():
    w = Word("6.1", 100, 100, 130, 110, 0.9, orig=(50.0, 50.0, 65.0, 55.0))
    assert layout.orig_box([w]) == [50.0, 50.0, 65.0, 55.0]


# ------------------------------------------------------------------ colon lists / metadata (OCR-07)
def test_colon_line_parser():
    ln = Line(text="Haemoglobin : 13.4 g/dL (Ref: 13.0 - 17.0) [L]", page=1, source="pdf_text", confidence=0.97)
    raw = _parse_colon_line(ln)
    assert (raw.printed_name, raw.value_text, raw.unit_text, raw.reference_range_text) == \
        ("Haemoglobin", "13.4", "g/dL", "13.0 - 17.0")
    assert raw.flag_text.upper() == "L"
    line = Line(text="Patient Name : Test Person", page=1, source="pdf_text", confidence=0.97)
    assert _parse_colon_line(line) is None


@pytest.mark.parametrize("text", ["Reported: 02/02/2026", "Tel: 000-000", "Sample Collected: 01/01/2026",
                                  "Collected - 10:30"])
def test_metadata_lines_are_not_results(text):
    assert _META_LABEL.search(text)


def test_dates_are_not_values():
    assert _DATE_LIKE.fullmatch("02" + "/02/2026") and not _DATE_LIKE.fullmatch("6.1")


# ------------------------------------------------------------------ OCR-06 multi-page, mixed patients
def test_mixed_patient_page_is_quarantined_without_storing_names():
    out = pages.analyse({1: ["Patient Name: Person A", "HbA1c 6.1 %"], 2: ["Patient Name: Person B", "TSH 2.0"]})
    assert out["quarantined_pages"] == [2] and "page_patient_mismatch" in out["findings"]
    assert "Person" not in repr(out)                     # only keyed fingerprints are kept


def test_same_patient_pages_are_not_quarantined():
    out = pages.analyse({1: ["Patient Name: Person A"], 2: ["Patient Name: person a ", "Page 2 of 2"]})
    assert out["quarantined_pages"] == []


# ------------------------------------------------------------------ OCR-03 preprocessing
def _text_image(angle: float = 0.0) -> np.ndarray:
    import cv2
    img = np.full((900, 1200), 255, np.uint8)
    for i in range(12):
        cv2.putText(img, f"Haemoglobin {13 + i}.4 g/dL 13.0 - 17.0", (60, 80 + 60 * i), cv2.FONT_HERSHEY_SIMPLEX,
                    1.0, 0, 2)
    if angle:
        m = cv2.getRotationMatrix2D((600, 450), angle, 1.0)
        img = cv2.warpAffine(img, m, (1200, 900), borderValue=255)
    return img


def test_deskew_estimate_and_coordinate_mapping():
    img = _text_image(2.0)
    est = preprocess.estimate_skew(img)
    assert abs(abs(est) - 2.0) < 0.4
    t = preprocess.Transform(original_size=(1200, 900))
    out = preprocess.deskew(img, t)
    assert out.shape == img.shape and any(s["step"] == "deskew" for s in t.steps)
    # a box mapped back lands inside the original image and is recorded with its matrix
    box = t.to_original((100, 100, 300, 140))
    assert 0 <= box[0] < box[2] <= 1200 and 0 <= box[1] < box[3] <= 900
    assert "matrix" in next(s for s in t.steps if s["step"] == "deskew")


def test_remove_rules_keeps_decimal_points_and_minus_signs():
    import cv2
    img = np.full((300, 1200), 255, np.uint8)
    cv2.line(img, (20, 40), (1180, 40), 0, 2)            # table rule
    cv2.line(img, (20, 260), (1180, 260), 0, 2)
    cv2.putText(img, "4.5 - 7.2", (100, 150), cv2.FONT_HERSHEY_SIMPLEX, 1.4, 0, 2)
    t = preprocess.Transform(original_size=(1200, 300))
    out = preprocess.remove_rules(img, t)
    assert (out[40, 600] == 255) and (out[260, 600] == 255)                   # rules painted over
    text_region = (slice(110, 160), slice(90, 330))
    assert (out[text_region] == img[text_region]).all()                       # text pixels untouched


def _sheet(light=None, desk: int | None = None) -> np.ndarray:
    """A printed page, optionally under uneven light (share of light per point) and lying on a dark desk."""
    page = _text_image().astype(np.float32) * 0.96
    if desk is not None:
        big = np.full((1100, 1440), float(desk), np.float32)
        big[100:1000, 120:1320] = page
        page = big
    if light is not None:
        h, w = page.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        page = page * light(yy / h, xx / w)
    return np.clip(page, 0, 255).astype(np.uint8)


@pytest.mark.parametrize("name,light", [
    ("light falls off down the page", lambda y, x: 0.5 + 0.5 * y), ("across", lambda y, x: 1 - 0.5 * x),
    ("straight shadow", lambda y, x: np.where(y < 0.5, 0.55, 1.0))])
def test_the_bright_part_of_a_shaded_sheet_is_not_taken_for_the_page(name, light):
    """AUD-03-004: half of the page was cut away before reading, and nothing said so."""
    assert preprocess.find_document_quad(_sheet(light)) is None, name


@pytest.mark.parametrize("light", [None, lambda y, x: 0.6 + 0.4 * y, lambda y, x: np.where(x < 0.5, 0.62, 1.0)])
def test_a_sheet_on_a_dark_desk_is_found_whole(light):
    quad = preprocess.find_document_quad(_sheet(light, desk=70))
    assert quad is not None
    assert np.abs(quad - np.float32([[120, 100], [1320, 100], [1320, 1000], [120, 1000]])).max() < 12


def test_the_shadow_is_removed_before_the_angle_is_measured():
    for name in ("photo", "photo_otsu"):
        steps = preprocess.PROFILES[name]
        assert steps.index("document_boundary") < steps.index("flatten_illumination") < steps.index("deskew")
    slanted = lambda y, x: np.where(y + 0.12 * x < 0.55, 0.55, 1.0)   # noqa: E731
    _, t = preprocess.run(_sheet(slanted), "photo_otsu", CFG)
    assert next(s for s in t.steps if s["step"] == "deskew").get("result") == "not_needed"


def test_a_picture_with_a_shadow_is_a_photo_even_with_white_edges():
    spot = lambda y, x: 1 - 0.5 * np.exp(-(((x - 0.5) / 0.25) ** 2 + ((y - 0.5) / 0.25) ** 2))   # noqa: E731
    shaded, even = Image.fromarray(_sheet(spot)), Image.fromarray(_sheet())
    assert classify.classify_image(even, b"", "jpeg")["class"] == "scanned_image"
    assert classify.classify_image(shaded, b"", "jpeg")["class"] == "mobile_photograph"


def test_original_document_is_not_modified():
    img = _text_image(1.0)
    before = img.copy()
    preprocess.run(img, "scan_otsu", CFG)
    assert (img == before).all()


# ------------------------------------------------------------------ OCR-02 quality, OCR-01 classification
def test_blurred_photo_is_refused_on_quality():
    import cv2
    img = cv2.GaussianBlur(_text_image(), (31, 31), 12)
    q = quality.assess(img, is_photo=True)
    assert "blur" in q["issues"] and set(quality.REFUSE_ISSUES) & set(q["issues"])
    assert q["messages"]


def test_sharp_image_has_no_blur_issue():
    assert "blur" not in quality.assess(_text_image(), is_photo=False)["issues"]


def test_dark_non_document_image_is_unsupported():
    arr = np.random.default_rng(1).integers(0, 60, (800, 600), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "PNG")
    cls = classify.classify_image(Image.open(io.BytesIO(buf.getvalue())), buf.getvalue(), "png")
    assert cls["class"] == "unsupported"


def test_native_pdf_is_classified_and_never_ocrd():
    data, _ = sample("report_text_basic")
    res = analyse_document(data, "pdf", CFG)
    assert res.analysis["document"]["class"] == "native_text_pdf"
    assert all(ev["route"] == "native_text" for ev in res.evidence)
    assert all(ev["bbox"] and ev["page_size"] for ev in res.evidence)
    assert not any(ev["required_fields"] for ev in res.evidence)      # text layer: nothing extraction-uncertain


# ------------------------------------------------------------------ OCR-12 confidence never bypasses review
def _assess(**over):
    kw = dict(native=False, value_words_conf=[0.95], row_words_conf=[0.95], identity={"class": "exact"}, warnings=[],
              association="header_columns", row_issues=[], unit_ok=True, range_info={"usable_for_comparison": True})
    kw.update(over)
    return confidence.assess(**kw)


def test_confidence_components_and_required_fields():
    ok = _assess()
    assert ok["required_fields"] == [] and ok["calibrated"] is False
    assert set(ok["components"]) == {"text_recognition", "table_association", "identity", "numeric", "unit",
                                     "reference_interval"}
    assert "value" in _assess(value_words_conf=[0.5])["required_fields"]
    assert "row" in _assess(association="line_pattern")["required_fields"]
    assert "test" in _assess(identity={"class": "unsupported"})["required_fields"]
    assert "value" in _assess(warnings=["possible_magnitude_error"])["required_fields"]
    # a native text layer keeps the established rules: a missing unit is highlighted, not newly mandatory
    native = _assess(native=True, warnings=["missing_unit"], unit_ok=False)
    assert "unit" in native["uncertain_fields"] and native["required_fields"] == []
    # ... while on OCR an unrecognised unit or unreadable interval is a mandatory check (probably a misread)
    assert _assess(warnings=["unrecognized_unit"], unit_ok=False)["required_fields"] == ["unit"]
    assert _assess(warnings=["invalid_reference_range"])["required_fields"] == ["reference_range"]
    assert _assess(native=True, warnings=["unrecognized_unit"], unit_ok=False)["required_fields"] == []
    # W27: an interval that could not be read is a mandatory check on a text PDF too
    assert _assess(native=True, warnings=["invalid_reference_range"])["required_fields"] == ["reference_range"]


# ------------------------------------------------------------------ end to end on OCR (needs tesseract)
@needs_ocr
def test_scanned_report_records_ocr_provenance():
    data, ext = sample("report_scanned_vitamins")
    res = analyse_document(data, ext.lstrip("."), CFG)
    assert res.analysis["document"]["class"] in ("image_only_pdf", "scanned_image")
    assert res.evidence and all(ev["route"] == "ocr" and ev["bbox"] for ev in res.evidence)
    page = res.analysis["pages"][1]
    rec = page["preprocess"]
    assert rec["steps"] and all("step" in s for s in rec["steps"])
    assert len(rec["original_to_processed"]) == 3            # recorded 3x3 mapping back to the original
    assert "issues" in page["quality"]


def test_ocr_range_and_unit_confidence_make_fields_mandatory():
    # validation-split diagnosis: an interval read at word confidence 0.49 was shown with no mandatory check
    assert "reference_range" in _assess(range_words_conf=[0.49])["required_fields"]
    assert "unit" in _assess(unit_words_conf=[0.5])["required_fields"]
    assert _assess(range_words_conf=[0.97], unit_words_conf=[0.95])["required_fields"] == []
    assert _assess(native=True, range_words_conf=[0.1])["required_fields"] == []
    assert "value" in _assess(warnings=["low_confidence"])["required_fields"]
    assert _assess(native=True, warnings=["low_confidence"])["required_fields"] == []


def test_deadline_is_enforced():
    data, _ = sample("report_text_basic")
    with pytest.raises(ExtractionFailed) as exc:
        analyse_document(data, "pdf", {**CFG, "LAB_PROCESS_DEADLINE_SECONDS": -1})
    assert exc.value.code == "processing_timeout"


def test_letter_is_not_a_lab_report():
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 80), "A synthetic letter. It contains no laboratory results at all, only prose.")
    with pytest.raises(ExtractionFailed) as exc:
        analyse_document(doc.tobytes(), "pdf", CFG)
    assert exc.value.code == "not_a_lab_report"


@pytest.mark.parametrize("lines", [
    ["SYNTHETIC CLINIC - INVOICE", "Consultation      1      500.00", "Medicines      3      240.00",
     "GSTIN : 00 AAAAA0000A0Z0", "Total : 740.00"],
    ["SYNTHETIC PRESCRIPTION", "1. Tab Example 500 mg twice daily", "2. Syrup Sample 10 ml at night"],
])
def test_invoice_and_prescription_lines_are_not_results(lines):
    # holdout finding: unmapped line-pattern rows without a recognised unit or interval were offered as results
    doc = pymupdf.open()
    page = doc.new_page()
    for i, t in enumerate(lines):
        page.insert_text((50, 80 + 20 * i), t)
    with pytest.raises(ExtractionFailed) as exc:
        analyse_document(doc.tobytes(), "pdf", CFG)
    assert exc.value.code == "not_a_lab_report"


def test_unmapped_line_with_interval_is_still_kept():
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 80), "Synthetic Marker X : 5.2 mg/dL (1.0 - 3.0)")
    res = analyse_document(doc.tobytes(), "pdf", CFG)
    assert [o.raw.value_text for o in res.extraction.observations] == ["5.2"]


@pytest.mark.parametrize("cell,value,multiplier,hint", [
    ("7.2 x10^3", "7.2", "x10^3", None),
    ("7.2 x 10^3", "7.2", "x10^3", None),
    ("2.1 ×10⁵ /uL", "2.1", "×10⁵", "/uL"),
    ("7.2 x10^3/uL", "7.2", None, "x10^3/uL"),
    ("13.1", "13.1", None, None),
])
def test_power_of_ten_multiplier_is_never_dropped(cell, value, multiplier, hint):
    """Phase 9B rule kept in docintel: losing "x10^3" shows a value 1000 times too small."""
    out = values.parse_result_cell(cell)
    assert (out["value_text"], out["multiplier"], out["unit_hint"]) == (value, multiplier, hint)
