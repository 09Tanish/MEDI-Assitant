"""
Server-side rendering of a stored report page, and of one source region, for the verification view (OCR-13).

The bytes come from the encrypted file store and are returned only to the report's owner through authorised,
no-store API routes; nothing is written to disk and no public URL exists. Rendering is bounded: one page, a fixed
maximum pixel width, and the same pixel cap as extraction.

Coordinates: PDF evidence boxes are in PDF points (origin top-left of the page, as PyMuPDF reports them); image
evidence boxes are in pixels of the image after its EXIF orientation is applied. Both are the ORIGINAL document's
coordinates, never those of a preprocessed copy.
"""
from __future__ import annotations

import io

PAGE_MAX_WIDTH = 1400        # pixels of the preview image
REGION_PADDING = 0.6         # fraction of the box height added around a region crop
REGION_MAX_WIDTH = 1200


class RenderError(Exception):
    pass


def _png(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=False)
    return buf.getvalue()


def _page_image(data: bytes, kind: str, page: int, cfg: dict, max_width: int):
    """(PIL image of the page, scale from document coordinates to image pixels)."""
    from PIL import Image, ImageOps

    if kind == "pdf":
        import pymupdf
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception as exc:  # noqa: BLE001 - malformed input is reported, never raised raw
            raise RenderError("unreadable") from exc
        try:
            if not 1 <= page <= min(doc.page_count, int(cfg.get("LAB_MAX_PDF_PAGES", 20))):
                raise RenderError("no_such_page")
            pg = doc[page - 1]
            scale = min(max_width / max(pg.rect.width, 1), 300 / 72)
            pix = pg.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False, colorspace=pymupdf.csRGB)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            return img, scale
        finally:
            doc.close()
    if page != 1:
        raise RenderError("no_such_page")
    from ..files import open_image
    img = ImageOps.exif_transpose(open_image(data, cfg)).convert("RGB")
    scale = min(1.0, max_width / img.width)
    if scale < 1.0:
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    return img, scale


def page_png(data: bytes, kind: str, page: int, cfg: dict) -> tuple[bytes, dict]:
    img, scale = _page_image(data, kind, page, cfg, PAGE_MAX_WIDTH)
    return _png(img), {"width": img.width, "height": img.height, "scale": round(scale, 6)}


def region_png(data: bytes, kind: str, page: int, bbox: list[float], cfg: dict) -> bytes:
    import math
    if not bbox or len(bbox) != 4 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in bbox):
        raise RenderError("no_region")
    img, scale = _page_image(data, kind, page, cfg, 2400)
    x0, y0, x1, y1 = (v * scale for v in bbox)
    pad = max(4.0, (y1 - y0) * REGION_PADDING)
    box = (max(0, int(x0 - pad)), max(0, int(y0 - pad)), min(img.width, int(x1 + pad)), min(img.height, int(y1 + pad)))
    if box[2] <= box[0] or box[3] <= box[1]:
        raise RenderError("no_region")
    crop = img.crop(box)
    if crop.width > REGION_MAX_WIDTH:
        r = REGION_MAX_WIDTH / crop.width
        crop = crop.resize((REGION_MAX_WIDTH, max(1, round(crop.height * r))))
    return _png(crop)
