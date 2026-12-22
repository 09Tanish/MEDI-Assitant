"""Phase 21B OCR completion: engine adapters, engine-aware confidence, multiplier spellings. Synthetic data only."""
from __future__ import annotations

import numpy as np
import pytest

from preventvital.config import LAB_ENGINES, ConfigError, load_config
from preventvital.labs.catalogue import get_catalogue
from preventvital.labs.docintel import confidence, engines

_IDENT = {"class": "exact"}


def _assess(engine, native=False):
    return confidence.assess(native=native, value_words_conf=[0.99], row_words_conf=[0.99, 0.98], identity=_IDENT,
                             warnings=[], association="header_columns", row_issues=[], unit_ok=True,
                             range_info={"usable_for_comparison": True}, range_words_conf=[0.99],
                             unit_words_conf=[0.99], engine=engine)


def test_calibrated_engine_keeps_phase21_thresholds():
    out = _assess("tesseract_psm4")
    assert out["required_fields"] == [] and out["thresholds_calibrated_for_engine"] is True


@pytest.mark.parametrize("engine", ["paddleocr", "doctr", "rapidocr", "something_new"])
def test_uncalibrated_engine_makes_every_numeric_field_mandatory(engine):
    # Word scores of an engine the thresholds were not set on are not evidence that a number was read correctly.
    out = _assess(engine)
    assert {"value", "unit", "reference_range"} <= set(out["required_fields"])
    assert out["needs_review"] is True and out["thresholds_calibrated_for_engine"] is False


def test_text_layer_is_unaffected_by_engine_rule():
    out = _assess("paddleocr", native=True)
    assert out["required_fields"] == [] and out["thresholds_calibrated_for_engine"] is True


@pytest.mark.parametrize("printed, canonical", [("10*3/uL", "10^3/µL"), ("x10*3/µL", "10^3/µL"),
                                                ("10*6/uL", "10^6/µL"), ("10^3/uL", "10^3/µL")])
def test_ucum_multiplier_spellings_resolve(printed, canonical):
    assert get_catalogue().resolve_unit(printed) == canonical


@pytest.mark.parametrize("garbled", ["1043/uL", "103/uL", "10/uL", "1046/uL"])
def test_garbled_multipliers_are_not_guessed(garbled):
    # A lost superscript changes the magnitude by orders: never mapped to 10^3 or 10^6 automatically.
    assert get_catalogue().resolve_unit(garbled) is None


def test_comparison_engines_cannot_be_selected_by_the_application():
    assert "doctr" not in LAB_ENGINES and not any(e.startswith("paddleocr") for e in LAB_ENGINES)
    with pytest.raises(ConfigError):
        load_config("testing", overrides={"LAB_OCR_ENGINE": "paddleocr"})


def test_unknown_engine_is_refused():
    with pytest.raises(ValueError):
        engines.run("cloud_ocr", np.zeros((10, 10), dtype=np.uint8), 5)


def test_line_results_are_split_into_words_with_boxes():
    words = engines._lines_to_words([([[0, 0], [100, 0], [100, 10], [0, 10]], "Glucose 98 mg/dL", 0.93)])
    assert [w.text for w in words] == ["Glucose", "98", "mg/dL"]
    assert all(w.conf == 0.93 for w in words) and words[0].x0 < words[1].x0 < words[2].x0


@pytest.mark.skipif(not engines.paddleocr_available(), reason="PaddleOCR is not installed (evaluation only)")
def test_paddleocr_adapter_reads_a_synthetic_line():   # pragma: no cover - optional dependency
    import cv2
    img = np.full((80, 600), 255, np.uint8)
    cv2.putText(img, "Glucose 98 mg/dL", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.4, 0, 3)
    assert "98" in [w.text for w in engines.run("paddleocr", img, 60)]


@pytest.mark.skipif(not engines.doctr_available(), reason="docTR is not installed (evaluation only)")
def test_doctr_adapter_reads_a_synthetic_line():   # pragma: no cover - optional dependency
    import cv2
    img = np.full((80, 600), 255, np.uint8)
    cv2.putText(img, "Glucose 98 mg/dL", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.4, 0, 3)
    assert "98" in [w.text for w in engines.run("doctr", img, 60)]
