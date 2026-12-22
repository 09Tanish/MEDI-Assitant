"""Phase 21B OCR completion: engine adapters, engine-aware confidence, multiplier spellings. Synthetic data only."""
from __future__ import annotations

import os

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


def test_evaluation_only_engines_cannot_be_selected_by_the_application():
    assert "doctr" not in LAB_ENGINES and "paddleocr_server" not in LAB_ENGINES
    for engine in ("doctr", "paddleocr_server"):
        with pytest.raises(ConfigError):
            load_config("testing", overrides={"LAB_OCR_ENGINE": engine})


def test_paddleocr_requires_a_local_model_directory(tmp_path, monkeypatch):
    # without it PaddleOCR would fetch models from the internet on first use
    monkeypatch.delenv("PREVENTVITAL_LAB_PADDLE_MODEL_DIR", raising=False)
    for key in ("LAB_OCR_ENGINE", "LAB_OCR_CROSSCHECK"):
        with pytest.raises(ConfigError, match="PADDLE_MODEL_DIR"):
            load_config("testing", overrides={key: "paddleocr"})
    cfg = load_config("testing", overrides={"LAB_OCR_ENGINE": "paddleocr", "LAB_PADDLE_MODEL_DIR": str(tmp_path)})
    assert cfg["LAB_PADDLE_DET_MAX_SIDE"] == 1100


def test_paddleocr_detection_size_is_bounded():
    with pytest.raises(ConfigError):
        load_config("testing", overrides={"LAB_PADDLE_DET_MAX_SIDE": 50})


def test_missing_paddle_model_directory_fails_closed(tmp_path, monkeypatch):
    # an incomplete directory is an error, never a silent download
    if not engines.paddleocr_available():
        pytest.skip("PaddleOCR is not installed")
    engines._paddle.cache_clear()
    with pytest.raises(engines.EngineUnavailable):
        engines._paddle("mobile", str(tmp_path), 1100)


def test_incomplete_model_directory_is_reported_as_ocr_unavailable(tmp_path, monkeypatch):
    from preventvital.labs.docintel import pipeline
    from preventvital.labs.textract import ExtractionFailed

    def unavailable(*a, **k):
        raise engines.EngineUnavailable("missing")
    monkeypatch.setattr(engines, "run", unavailable)
    with pytest.raises(ExtractionFailed) as exc:
        pipeline._ocr_page(np.full((400, 400), 255, np.uint8), "scan", "paddleocr", {}, is_photo=False,
                           to_doc_scale=1.0, crosscheck=None)
    assert exc.value.code == "ocr_unavailable"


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
    cfg = {"LAB_PADDLE_MODEL_DIR": os.environ.get("PREVENTVITAL_LAB_PADDLE_MODEL_DIR"), "LAB_PADDLE_DET_MAX_SIDE": 1100}
    assert "98" in [w.text for w in engines.run("paddleocr", img, 60, cfg)]


@pytest.mark.skipif(not engines.doctr_available(), reason="docTR is not installed (evaluation only)")
def test_doctr_adapter_reads_a_synthetic_line():   # pragma: no cover - optional dependency
    import cv2
    img = np.full((80, 600), 255, np.uint8)
    cv2.putText(img, "Glucose 98 mg/dL", (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 1.4, 0, 3)
    assert "98" in [w.text for w in engines.run("doctr", img, 60)]


def test_v2_hold_out_is_frozen_and_locked(monkeypatch):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import evaluate_phase21 as ev
    ev.use_manifest("v2")
    try:
        frozen = ev.check_frozen()       # manifest, v2 generator and base generator hashes all match
        assert frozen["documents"] == 282 and "run once" in frozen["tuning_policy"]
        monkeypatch.setattr(sys, "argv", ["evaluate_phase21.py", "--docs", "/nonexistent", "--manifest", "v2"])
        with pytest.raises(SystemExit, match="locked"):
            ev.main()
    finally:
        ev.use_manifest("v1")


def test_rows_on_a_duplicated_page_are_mandatory_checks():
    """Post-hold-out finding (v2 H040): rows repeated on a duplicate page of a text PDF had only a soft warning."""
    import pymupdf

    from preventvital.labs.docintel.pipeline import analyse_document
    from tests.labs.conftest import sample
    one = pymupdf.open(stream=sample("report_table_lft")[0], filetype="pdf")
    doc = pymupdf.open()
    doc.insert_pdf(one)
    doc.insert_pdf(one)                       # page 2 repeats page 1
    res = analyse_document(doc.tobytes(), "pdf", load_config("testing"))
    assert res.analysis["page_analysis"]["pages"][1].get("duplicate_of") == 1
    first = [ev for ev in res.evidence if ev["page"] == 1]
    second = [ev for ev in res.evidence if ev["page"] == 2]
    assert first and second
    assert all("row" in ev["required_fields"] and ev["needs_review"] for ev in second)
    assert not any(ev.get("duplicate_page_of") for ev in first)   # the original page keeps its own review state
