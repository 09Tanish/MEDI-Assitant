"""Text extraction, OCR, parsing and normalisation on synthetic reports (no database)."""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import pymupdf
import pytest

from preventvital.config import load_config
from preventvital.labs import textract
from preventvital.labs.catalogue import CATALOGUE_PATH, get_catalogue
from preventvital.labs.normalize import blocking, normalize
from preventvital.labs.numbers import NumberError, parse_date, parse_number, parse_range
from preventvital.labs.pipeline import run_extraction
from preventvital.labs.schemas import RawObservation
from preventvital.labs.textract import ExtractionFailed

from .conftest import needs_ocr, sample

CFG = load_config("testing")


def _run(name):
    data, ext = sample(name)
    return run_extraction(data, "pdf" if ext == ".pdf" else "image", CFG)


def _by_name(result):
    return {o.raw.printed_name: o for o in result.observations}


def _raw(**kw):
    base = dict(printed_name="HbA1c", value_text="6.1", unit_text="%", reference_range_text="4.0 - 5.6",
                flag_text=None, page=1, source="pdf_text", source_text="synthetic", line_confidence=0.97)
    base.update(kw)
    return RawObservation(**base)


# ------------------------------------------------------------------ native PDF
def test_text_pdf_extracts_values_metadata_and_provenance():
    r = _run("report_text_basic")
    assert r.stats["text_pages"] == 1 and r.stats["ocr_pages"] == 0
    assert r.metadata.lab_name == "Sunrise Diagnostics Laboratory"
    assert r.metadata.patient_name == "Asha Verma"
    assert (r.metadata.patient_age, r.metadata.patient_sex) == (46, "female")
    assert r.metadata.sample_date == date(2026, 3, 12) and r.metadata.sample_date_assumed_day_first
    assert "sample_date_day_first_assumed" in r.report_warnings
    obs = _by_name(r)
    assert len(obs) == 6
    hba1c = obs["HbA1c"]
    assert (hba1c.raw.value_text, hba1c.raw.unit_text, hba1c.raw.reference_range_text) == ("6.1", "%", "4.0 - 5.6")
    assert hba1c.raw.flag_text == "H" and hba1c.normalized.printed_flag == "high"
    assert hba1c.raw.page == 1 and "HbA1c" in hba1c.raw.source_text      # provenance
    assert hba1c.normalized.test_id == "hba1c" and hba1c.normalized.loinc == "4548-4"
    assert obs["Fasting Blood Sugar"].normalized.test_id == "glucose_fasting"
    assert obs["Total Cholesterol"].normalized.reference_range.high == "200"
    assert obs["HDL Cholesterol"].normalized.reference_range.low == "40"


def test_ruled_table_pdf_uses_table_extraction():
    r = _run("report_table_lft")
    assert r.stats["table_rows"] >= 5
    obs = _by_name(r)
    assert obs["SGPT (ALT)"].normalized.test_id == "alt"
    assert obs["SGOT (AST)"].normalized.test_id == "ast"
    assert obs["Serum Creatinine"].raw.value_text == "1.12"
    assert obs["Serum Creatinine"].raw.source == "pdf_table"
    assert r.metadata.sample_date == date(2026, 2, 28) and not r.metadata.sample_date_assumed_day_first


def test_unknown_parameter_is_kept_unmapped():
    ferritin = _by_name(_run("report_table_lft"))["Ferritin"]
    assert ferritin.normalized.test_id is None and ferritin.normalized.mapping_method == "none"
    assert "unmapped_test" in ferritin.warnings
    assert ferritin.raw.value_text == "85"


# --------------------------------------------------------------------- OCR
@needs_ocr
def test_scanned_pdf_page_is_detected_and_ocrd():
    r = _run("report_scanned_vitamins")
    assert r.stats["ocr_pages"] == 1 and r.stats["text_pages"] == 0
    assert r.stats["mean_ocr_confidence"] is not None
    obs = _by_name(r)
    vit_d = obs["Vitamin D (25-OH)"]
    assert vit_d.raw.source == "ocr" and vit_d.raw.value_text == "18.5"
    assert vit_d.normalized.test_id == "vitamin_d_25oh" and vit_d.normalized.printed_flag == "low"
    assert obs["Vitamin B12"].raw.value_text == "245"


@needs_ocr
def test_png_image_ocr_and_unit_conversion():
    obs = _by_name(_run("report_image_png"))
    glucose = obs["Fasting Plasma Glucose"]
    assert glucose.raw.value_text == "6.1" and glucose.raw.unit_text == "mmol/L"
    assert glucose.normalized.value == "6.1"                                  # as printed
    assert glucose.normalized.canonical_unit == "mg/dL"
    assert Decimal(glucose.normalized.canonical_value) == Decimal("109.9")   # 6.1 x 18.016, catalogue factor
    assert obs["Haemoglobin"].normalized.canonical_value == "14.2"


@needs_ocr
def test_jpeg_image_ocr_garbled_value_is_blocked_not_guessed():
    obs = _by_name(_run("report_image_jpeg"))
    assert obs["Haemoglobin"].raw.value_text == "11.8"
    tsh = obs.get("TSH")
    if tsh is not None and tsh.raw.value_text != "2.1":
        # When OCR garbles the value it must be kept as read and blocked, never replaced by another number.
        assert tsh.raw.value_text != "0.4"
        assert "invalid_number" in tsh.warnings and blocking(tsh.warnings)


@needs_ocr
def test_heic_photo_is_converted_and_read():
    obs = _by_name(_run("report_heic_lipids"))
    assert obs["Total Cholesterol"].raw.value_text == "5.2"
    assert obs["Triglycerides"].normalized.test_id == "triglycerides"


def test_missing_tesseract_gives_explicit_failure(monkeypatch):
    monkeypatch.setattr(textract, "tesseract_available", lambda: False)
    data, _ = sample("report_image_png")
    with pytest.raises(ExtractionFailed) as exc:
        run_extraction(data, "image", CFG)
    assert exc.value.code == "ocr_unavailable"


def test_blank_pdf_is_an_explicit_failure():
    doc = pymupdf.open()
    doc.new_page()
    with pytest.raises(ExtractionFailed) as exc:
        run_extraction(doc.tobytes(), "pdf", CFG)
    assert exc.value.code == "text_unrecoverable"


@pytest.mark.parametrize("extractor,code", [("docintel", "not_a_lab_report"), ("legacy", "no_results_found")])
def test_text_without_results_is_an_explicit_failure(extractor, code):
    # Phase 21: the document-intelligence extractor tells a letter (no result table at all) apart from a lab report
    # whose results could not be read ("no_results_found"); the legacy extractor keeps its single code.
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 80), "This synthetic page contains a letter and no laboratory results at all.")
    with pytest.raises(ExtractionFailed) as exc:
        run_extraction(doc.tobytes(), "pdf", {**CFG, "LAB_EXTRACTOR": extractor})
    assert exc.value.code == code


# --------------------------------------------------------- edge cases & rules
def test_edge_cases_decimals_comparators_conversion_and_conflicts():
    r = _run("report_edge_cases")
    assert "missing_sample_date" in r.report_warnings and blocking(r.report_warnings)
    rows = r.observations
    hba1c = [o for o in rows if o.normalized.test_id == "hba1c"]
    assert len(hba1c) == 2 and all("conflicting_values" in o.warnings for o in hba1c)
    mmol = next(o for o in hba1c if o.raw.unit_text == "mmol/mol")
    assert mmol.normalized.canonical_unit == "%" and mmol.normalized.canonical_value == "5.99"
    b12 = next(o for o in rows if o.normalized.test_id == "vitamin_b12")
    assert b12.normalized.comparator == "<" and b12.normalized.value == "150"
    tsh = next(o for o in rows if o.normalized.test_id == "tsh")
    assert "ambiguous_decimal" in tsh.warnings and tsh.normalized.value == "1.85"
    apob = next(o for o in rows if o.raw.printed_name == "Apolipoprotein B")
    assert "unmapped_test" in apob.warnings and "missing_reference_range" in apob.warnings
    # Bare "Glucose" is deliberately not mapped (fasting vs random is unknown) and, with no unit, not a result.
    assert not any(o.raw.printed_name.lower() == "glucose" for o in rows)


def test_missing_value_and_unit_warnings():
    assert "missing_value" in normalize(_raw(value_text=None)).warnings
    assert blocking(normalize(_raw(value_text=None)).warnings) == ["missing_value"]
    res = normalize(_raw(unit_text=None))
    assert "missing_unit" in res.warnings and not blocking(res.warnings)
    assert "invalid_number" in normalize(_raw(value_text="6..1")).warnings
    assert "unrecognized_unit" in normalize(_raw(unit_text="furlongs")).warnings
    assert "unit_not_expected_for_test" in normalize(_raw(unit_text="mg/dL")).warnings
    assert "invalid_reference_range" in normalize(_raw(reference_range_text="see note 4")).warnings
    assert "low_confidence" in normalize(_raw(line_confidence=0.5)).warnings


def test_no_clinical_classification_without_a_printed_flag():
    """A value far outside the printed range gets no flag: only the lab's printed flag is transcribed."""
    res = normalize(_raw(value_text="15.0", flag_text=None))
    assert res.normalized.printed_flag is None
    fields = set(res.normalized.model_dump())
    assert not fields & {"is_normal", "is_abnormal", "interpretation", "status", "severity", "risk"}


def test_catalogue_has_no_thresholds_and_no_fabricated_loinc():
    data = json.loads(CATALOGUE_PATH.read_text(encoding="utf-8"))
    text = json.dumps(data["tests"]).lower()       # the review notes may mention thresholds; definitions may not
    for word in ("threshold", "cutoff", "cut-off", "normal_range", "optimal", "target_range"):
        assert word not in text
    cat = get_catalogue()
    assert set(cat.tests) == {"hba1c", "glucose_fasting", "cholesterol_total", "ldl_cholesterol", "hdl_cholesterol",
                              "triglycerides", "hemoglobin", "creatinine", "alt", "ast", "tsh", "vitamin_d_25oh",
                              "vitamin_b12"}
    assert cat.tests["ldl_cholesterol"].loinc is None          # method-dependent: left unmapped on purpose
    assert "PENDING" in json.dumps(data["review"]).upper()


def test_name_mapping_methods():
    cat = get_catalogue()
    assert cat.lookup("HbA1c").method == "exact"
    ocr = cat.lookup("HbAic")
    assert ocr.test.id == "hba1c" and ocr.method == "ocr_variant" and ocr.confidence < 1
    assert cat.lookup("Glucose").test is None
    assert cat.lookup("Unobtainium level").method == "none"
    assert "fuzzy_mapping" in normalize(_raw(printed_name="HbAic")).warnings


def test_number_range_and_date_parsing():
    assert parse_number("1,234").value == Decimal("1234")
    lone = parse_number("1,85")
    assert lone.value == Decimal("1.85") and lone.ambiguous_decimal
    assert parse_number("<0.5").comparator == "<"
    with pytest.raises(NumberError):
        parse_number("abc")
    rng = parse_range("4.0 - 5.6")
    assert (rng.low, rng.high) == (Decimal("4.0"), Decimal("5.6"))
    assert parse_range("< 200").high == Decimal("200")
    with pytest.raises(NumberError):
        parse_range("see comment 3")
    assert parse_date("2026-02-28").value == date(2026, 2, 28)
    assert parse_date("05-Jan-2026").value == date(2026, 1, 5)
    ambiguous = parse_date("12/03/2026")
    assert ambiguous.value == date(2026, 3, 12) and ambiguous.assumed_day_first
    assert not parse_date("20/04/2026").assumed_day_first
