"""
Local text extraction from laboratory reports (no external services).

PDF pages with a usable text layer are read natively with PyMuPDF; words are
grouped into visual rows by position, and ruled tables are read cell-by-cell
with PyMuPDF's table finder. Pages without enough text (scans) are rendered
and OCR'd with Tesseract. Images (JPG/PNG/HEIC) are OCR'd directly.

Output: a list of `Line`s with page number, source and a confidence. Large
horizontal gaps become two spaces so columns stay distinguishable.
"""
from __future__ import annotations

import io
import os
import shutil
from dataclasses import dataclass, field

import pymupdf
from PIL import Image, ImageOps

from .files import open_image

os.environ.setdefault("OMP_THREAD_LIMIT", "1")   # see docintel/engines.py: one OCR thread per process

NATIVE_CONFIDENCE = 0.97
MIN_TEXT_CHARS = 25          # fewer non-space characters than this on a page = treat as scanned
COLUMN_GAP = 12.0            # points (PDF) between words that marks a new column


class ExtractionFailed(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Line:
    page: int
    text: str
    source: str              # pdf_text | pdf_table | ocr
    confidence: float


@dataclass
class TextResult:
    lines: list[Line] = field(default_factory=list)
    pages: int = 0
    text_pages: int = 0
    ocr_pages: int = 0
    table_rows: int = 0
    ocr_confidences: list[float] = field(default_factory=list)


def tesseract_available() -> bool:
    try:
        import pytesseract  # noqa: F401
    except ImportError:
        return False
    return shutil.which("tesseract") is not None


def _join_words(words: list[tuple[float, float, str]], gap: float) -> str:
    """words: (x0, x1, text) sorted by x0."""
    out, prev_x1 = [], None
    for x0, x1, text in words:
        if prev_x1 is not None:
            out.append("  " if x0 - prev_x1 > gap else " ")
        out.append(text)
        prev_x1 = x1
    return "".join(out).strip()


def _rows_from_words(words, exclude_rects=()) -> list[tuple[float, str]]:
    """Group PyMuPDF words into visual rows by vertical centre."""
    items = []
    for x0, y0, x1, y1, text, *_ in words:
        if any(pymupdf.Rect(x0, y0, x1, y1).intersects(r) for r in exclude_rects):
            continue
        items.append(((y0 + y1) / 2, y1 - y0, x0, x1, text))
    items.sort(key=lambda w: (w[0], w[2]))
    rows: list[list] = []
    for yc, h, x0, x1, text in items:
        if rows and abs(rows[-1][0] - yc) <= max(2.0, h * 0.4):
            rows[-1][1].append((x0, x1, text))
        else:
            rows.append([yc, [(x0, x1, text)]])
    return [(r[0], _join_words(sorted(r[1]), COLUMN_GAP)) for r in rows]


def _native_page(page, page_no: int, result: TextResult) -> list[Line]:
    """Table rows and free text of one page, merged back into top-to-bottom reading order."""
    positioned: list[tuple[float, int, Line]] = []
    rects = []
    try:
        tables = page.find_tables().tables
    except Exception:  # noqa: BLE001 - table detection is best-effort
        tables = []
    for table in tables:
        rows = table.extract() or []
        if not rows or max(len(r) for r in rows) < 2:
            continue
        rects.append(pymupdf.Rect(table.bbox))
        row_boxes = [getattr(r, "bbox", None) for r in getattr(table, "rows", [])]
        for idx, row in enumerate(rows):
            cells = [" ".join(str(c).split()) for c in row if c is not None and str(c).strip()]
            if cells:
                box = row_boxes[idx] if idx < len(row_boxes) and row_boxes[idx] else table.bbox
                y = (box[1] + box[3]) / 2 if box is not table.bbox else table.bbox[1] + idx
                positioned.append((y, len(positioned), Line(page_no, "  ".join(cells), "pdf_table", NATIVE_CONFIDENCE)))
                result.table_rows += 1
    for y, text in _rows_from_words(page.get_text("words"), rects):
        if text:
            positioned.append((y, len(positioned), Line(page_no, text, "pdf_text", NATIVE_CONFIDENCE)))
    positioned.sort(key=lambda t: (t[0], t[1]))
    return [line for _, _, line in positioned]


def _ocr_image(img: Image.Image, page_no: int, cfg: dict, result: TextResult) -> list[Line]:
    import pytesseract
    img = ImageOps.exif_transpose(img).convert("L")
    if img.width < 1500:  # small photos/scans OCR better when upscaled
        scale = 1500 / img.width
        new = (int(img.width * scale), int(img.height * scale))
        if new[0] * new[1] <= cfg["LAB_MAX_IMAGE_PIXELS"]:
            img = img.resize(new, Image.LANCZOS)
    try:
        data = pytesseract.image_to_data(img, lang="eng", config="--psm 6",
                                         output_type=pytesseract.Output.DICT, timeout=cfg["LAB_OCR_TIMEOUT_SECONDS"])
    except RuntimeError as exc:  # pytesseract raises RuntimeError on timeout
        raise ExtractionFailed("ocr_timeout") from exc
    groups: dict[tuple, list] = {}
    for i, word in enumerate(data["text"]):
        conf = float(data["conf"][i])
        if not word.strip() or conf < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        groups.setdefault(key, []).append((data["left"][i], data["left"][i] + data["width"][i], word, conf,
                                           data["top"][i], data["height"][i]))
    lines = []
    for words in sorted(groups.values(), key=lambda ws: min(w[4] for w in ws)):
        words.sort()
        height = sorted(w[5] for w in words)[len(words) // 2]
        text = _join_words([(w[0], w[1], w[2]) for w in words], gap=max(height * 1.2, 10))
        conf = sum(w[3] for w in words) / len(words) / 100
        result.ocr_confidences.append(conf)
        lines.append(Line(page_no, text, "ocr", round(min(conf, NATIVE_CONFIDENCE), 3)))
    return lines


def _render(page, cfg: dict) -> Image.Image:
    dpi = cfg["LAB_OCR_DPI"]
    w_in, h_in = page.rect.width / 72, page.rect.height / 72
    while dpi > 72 and (w_in * dpi) * (h_in * dpi) > cfg["LAB_MAX_IMAGE_PIXELS"]:
        dpi -= 25
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    return Image.open(io.BytesIO(pix.tobytes("png")))


def extract_text(data: bytes, kind: str, cfg: dict) -> TextResult:
    result = TextResult()
    if kind == "pdf":
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            result.pages = doc.page_count
            for i, page in enumerate(doc, start=1):
                native_chars = len("".join(page.get_text("text").split()))
                if native_chars >= MIN_TEXT_CHARS:
                    result.lines.extend(_native_page(page, i, result))
                    result.text_pages += 1
                    continue
                if not page.get_images() and native_chars == 0 and not page.get_drawings():
                    continue  # genuinely blank page
                if not tesseract_available():
                    raise ExtractionFailed("ocr_unavailable")
                result.lines.extend(_ocr_image(_render(page, cfg), i, cfg, result))
                result.ocr_pages += 1
    else:
        if not tesseract_available():
            raise ExtractionFailed("ocr_unavailable")
        result.pages = 1
        result.lines.extend(_ocr_image(open_image(data, cfg), 1, cfg, result))
        result.ocr_pages = 1
    recovered = sum(len(line.text.replace(" ", "")) for line in result.lines)
    if recovered < MIN_TEXT_CHARS:
        raise ExtractionFailed("text_unrecoverable")
    if result.ocr_confidences and not result.text_pages:
        mean = sum(result.ocr_confidences) / len(result.ocr_confidences)
        if mean < 0.40:
            raise ExtractionFailed("text_unrecoverable")
    return result
