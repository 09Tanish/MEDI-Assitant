"""
Local OCR engine adapters (OCR-04). No engine sends data anywhere: both run on this machine.

Every engine returns `Word`s with boxes in the coordinate space of the image it was given; the caller maps them back
to the original document (preprocess.Transform). Raw engine confidences are kept as reported (0..1) and are NOT
treated as probabilities of medical correctness (see confidence.py).

  tesseract   Tesseract 5 via pytesseract (Apache-2.0). Runs as a separate process with a timeout.
  rapidocr    RapidOCR 1.2.x (Apache-2.0) running PaddleOCR PP-OCRv3 detection/recognition models (Apache-2.0)
              exported to ONNX and bundled in the wheel; runs in-process with onnxruntime (MIT). Optional.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

# Tesseract starts one OpenMP thread per core. Concurrent extractions then oversubscribe the CPU: measured on 4 cores,
# two parallel scanned documents took 37 s median instead of 2 s (docs/evaluation/PHASE21_OCR_BENCHMARK.md §7).
# One thread per OCR process gives identical output; an operator's own OMP_THREAD_LIMIT is respected.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")


class OCRTimeout(RuntimeError):
    pass


class EngineUnavailable(RuntimeError):
    """A configured engine cannot run here (for example its local model directory is incomplete)."""


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    conf: float                 # engine-reported 0..1 (not calibrated)
    line_key: tuple = ()        # engine's own line grouping, when it has one
    # Box in ORIGINAL document coordinates when x0..y1 are layout coordinates of a preprocessed (deskewed,
    # flattened) image. Layout runs in the corrected space; provenance is always reported in the original.
    orig: tuple | None = None


def tesseract_available() -> bool:
    # one source of truth with the legacy extractor (and the tests that simulate a missing binary)
    from .. import textract
    return textract.tesseract_available()


@lru_cache(maxsize=1)
def tesseract_version() -> str:
    try:
        import pytesseract
        return f"tesseract-{pytesseract.get_tesseract_version()}"
    except Exception:  # noqa: BLE001
        return "tesseract-unknown"


def tesseract_words(gray: np.ndarray, timeout: int, psm: int = 6) -> list[Word]:
    import pytesseract
    from PIL import Image
    try:
        d = pytesseract.image_to_data(Image.fromarray(gray), lang="eng", config=f"--psm {psm}",
                                      output_type=pytesseract.Output.DICT, timeout=timeout)
    except RuntimeError as exc:  # pytesseract raises RuntimeError on timeout
        raise OCRTimeout("ocr_timeout") from exc
    out = []
    for i, t in enumerate(d["text"]):
        c = float(d["conf"][i])
        if not t.strip() or c < 0:
            continue
        x, y, w, h = d["left"][i], d["top"][i], d["width"][i], d["height"][i]
        out.append(Word(t, x, y, x + w, y + h, round(c / 100, 3), (d["block_num"][i], d["par_num"][i],
                                                                   d["line_num"][i])))
    return out


def tesseract_orientation(gray: np.ndarray, timeout: int) -> tuple[int, float] | None:
    """Tesseract OSD: (degrees the image must be rotated clockwise to be upright, confidence), or None."""
    import pytesseract
    from PIL import Image
    try:
        osd = pytesseract.image_to_osd(Image.fromarray(gray), output_type=pytesseract.Output.DICT, timeout=timeout)
        return int(osd.get("rotate", 0)), float(osd.get("orientation_conf", 0.0))
    except Exception:  # noqa: BLE001 - OSD fails on pages with little text; orientation then stays unknown
        return None


@lru_cache(maxsize=1)
def _rapid():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def rapidocr_available() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache(maxsize=1)
def rapidocr_version() -> str:
    try:
        from importlib.metadata import version
        return f"rapidocr_onnxruntime-{version('rapidocr_onnxruntime')}+PP-OCRv3"
    except Exception:  # noqa: BLE001
        return "rapidocr-unknown"


def rapidocr_words(gray: np.ndarray) -> list[Word]:
    """RapidOCR returns text LINES with a quadrilateral; words are apportioned by character position."""
    import cv2
    img = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR) if gray.ndim == 2 else gray
    result, _ = _rapid()(img)
    return _lines_to_words(result or [])


def _lines_to_words(lines) -> list[Word]:
    """(quadrilateral, text, score) lines -> words, boxes apportioned by character position within the line."""
    out = []
    for k, (quad, text, score) in enumerate(lines):
        q = np.array(quad, dtype=float)
        x0, y0, x1, y1 = q[:, 0].min(), q[:, 1].min(), q[:, 0].max(), q[:, 1].max()
        text = str(text)
        n = max(len(text), 1)
        pos = 0
        for tok in text.split(" "):
            if tok:
                a = x0 + (x1 - x0) * pos / n
                b = x0 + (x1 - x0) * (pos + len(tok)) / n
                out.append(Word(tok, a, y0, b, y1, round(float(score), 3), (k,)))
            pos += len(tok) + 1
    return out


# ---------------------------------------------------------------- Phase 21B engines
# Measured in docs/research/OCR_TECHNOLOGY_COMPARISON.md section 5. docTR and "paddleocr_server" are evaluation-only:
# they are NOT in config.LAB_ENGINES, so the application cannot select them. "paddleocr" (PP-OCRv5 mobile) is an
# optional application engine loaded from LAB_PADDLE_MODEL_DIR only. Nothing downloads weights at run time.

@lru_cache(maxsize=1)
def _doctr():
    from doctr.models import ocr_predictor
    return ocr_predictor(det_arch="db_resnet50", reco_arch="crnn_vgg16_bn", pretrained=True,
                         assume_straight_pages=True)


def doctr_available() -> bool:
    try:
        import doctr  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache(maxsize=1)
def doctr_version() -> str:
    try:
        from importlib.metadata import version
        return f"python-doctr-{version('python-doctr')}+db_resnet50/crnn_vgg16_bn"
    except Exception:  # noqa: BLE001
        return "doctr-unknown"


def doctr_words(gray: np.ndarray) -> list[Word]:
    """docTR returns words with relative boxes and a recognition confidence, grouped into lines."""
    rgb = np.stack([gray] * 3, axis=-1) if gray.ndim == 2 else gray
    h, w = rgb.shape[:2]
    out = []
    page = _doctr()([rgb]).pages[0]
    for b, block in enumerate(page.blocks):
        for li, line in enumerate(block.lines):
            for word in line.words:
                (x0, y0), (x1, y1) = word.geometry
                out.append(Word(word.value, x0 * w, y0 * h, x1 * w, y1 * h, round(float(word.confidence), 3),
                                (b, li)))
    return out


@lru_cache(maxsize=2)
def _paddle(variant: str, model_dir: str | None, det_side: int):
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")   # no connectivity probe at start-up
    from paddleocr import PaddleOCR
    det, rec = f"PP-OCRv5_{variant}_det", f"PP-OCRv5_{variant}_rec"
    kw = {}
    if model_dir:   # application path: local directories only, so nothing is ever downloaded
        kw = {"text_detection_model_dir": os.path.join(model_dir, det),
              "text_recognition_model_dir": os.path.join(model_dir, rec)}
        for d in kw.values():
            if not os.path.isdir(d):
                raise EngineUnavailable(f"PaddleOCR model directory missing: {os.path.basename(d)}")
    if det_side:
        kw.update(text_det_limit_type="max", text_det_limit_side_len=det_side)
    # oneDNN is disabled: Paddle 3.3 on this CPU failed in the oneDNN executor (NotImplementedError)
    return PaddleOCR(text_detection_model_name=det, text_recognition_model_name=rec,
                     use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False,
                     device="cpu", enable_mkldnn=False, **kw)


def paddleocr_available() -> bool:
    try:
        import paddleocr  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache(maxsize=1)
def paddleocr_version() -> str:
    try:
        from importlib.metadata import version
        return f"paddleocr-{version('paddleocr')}+paddlepaddle-{version('paddlepaddle')}+PP-OCRv5"
    except Exception:  # noqa: BLE001
        return "paddleocr-unknown"


def paddleocr_words(gray: np.ndarray, variant: str = "mobile", cfg: dict | None = None) -> list[Word]:
    import cv2
    cfg = cfg or {}
    img = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR) if gray.ndim == 2 else gray
    r = _paddle(variant, cfg.get("LAB_PADDLE_MODEL_DIR"), int(cfg.get("LAB_PADDLE_DET_MAX_SIDE") or 0)).predict(img)[0]
    return _lines_to_words(zip(r["rec_polys"], r["rec_texts"], r["rec_scores"]))


ENGINES = {"tesseract": (tesseract_available, tesseract_version),
           "rapidocr": (rapidocr_available, rapidocr_version),
           "doctr": (doctr_available, doctr_version),
           "paddleocr": (paddleocr_available, paddleocr_version)}


def run(engine: str, gray: np.ndarray, timeout: int, cfg: dict | None = None) -> list[Word]:
    if engine == "tesseract":
        return tesseract_words(gray, timeout)
    if engine == "tesseract_psm4":
        return tesseract_words(gray, timeout, psm=4)
    if engine == "rapidocr":
        return rapidocr_words(gray)
    if engine == "doctr":
        return doctr_words(gray)
    if engine in ("paddleocr", "paddleocr_server"):
        return paddleocr_words(gray, "server" if engine == "paddleocr_server" else "mobile", cfg)
    raise ValueError(f"unknown OCR engine {engine}")


def version_of(engine: str) -> str:
    if engine == "doctr":
        return doctr_version()
    if engine.startswith("paddleocr"):
        return paddleocr_version() + ("-server" if engine == "paddleocr_server" else "-mobile")
    return rapidocr_version() if engine == "rapidocr" else tesseract_version()
