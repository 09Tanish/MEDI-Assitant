"""
Document-type classification and route selection (OCR-01).

Decisions use the document's actual structure (PDF text layer, embedded images, drawings; image pixels and EXIF),
never the filename. Classes:

  native_text_pdf     every page has a usable text layer
  image_only_pdf      no page has a text layer (scanned)
  mixed_pdf           some pages have text, others are images
  multi_page_report   more than one page (the per-page route is recorded)
  mobile_photograph   camera photo: EXIF camera fields and/or a non-white surround with a detectable sheet
  screenshot          screen capture: PNG without camera EXIF, exact-white surround
  scanned_image       flat image of a page (white surround) that is not a screenshot
  unsupported         blank, unreadable, or not a document (e.g. a medical image); PreventVital never interprets
                      medical images
  non_laboratory      readable text that does not look like a laboratory report (decided after text extraction)
"""
from __future__ import annotations

import io

import numpy as np

MIN_TEXT_CHARS = 25


def classify_pdf(doc) -> dict:
    pages = []
    for i, page in enumerate(doc, start=1):
        chars = len("".join(page.get_text("text").split()))
        area = page.rect.width * page.rect.height or 1
        img_cover = 0.0
        for info in page.get_image_info():
            x0, y0, x1, y1 = info["bbox"]
            img_cover += max(0.0, (x1 - x0) * (y1 - y0)) / area
        has_draw = bool(page.get_drawings()) if chars == 0 and img_cover == 0 else False
        if chars >= MIN_TEXT_CHARS:
            route = "native_text"
        elif img_cover > 0.2:
            route = "ocr"
        elif chars == 0 and not has_draw:
            route = "blank"
        else:
            route = "ocr"
        pages.append({"page": i, "route": route, "text_chars": chars, "image_coverage": round(min(img_cover, 1.0), 3)})
    routes = {p["route"] for p in pages if p["route"] != "blank"}
    if not routes:
        cls = "unsupported"
    elif len(pages) > 1:
        cls = "multi_page_report"
    elif routes == {"native_text"}:
        cls = "native_text_pdf"
    elif routes == {"ocr"}:
        cls = "image_only_pdf"
    else:
        cls = "mixed_pdf"
    if len(pages) > 1 and len(routes) > 1:
        sub = "mixed_pdf"
    elif len(pages) > 1:
        sub = "native_text_pdf" if routes == {"native_text"} else "image_only_pdf"
    else:
        sub = cls
    return {"class": cls, "pdf_kind": sub, "pages": pages}


PAGE_AREA_MIN = 0.18
# Absolute floor for the brightest paper in the image (95th percentile grey level). Dev split: the darkest document
# photo (synthetic low light) is 111. 70 leaves a wide margin for darker real rooms while refusing near-black images
# (lens cap, pocket shot, dark noise) that the relative page-area test above cannot tell apart.
PAPER_P95_MIN = 70.0
UNEVEN_LIGHT_MAX = 0.12          # developer choice (audit package 3): benchmark scans and screenshots stay below 0.03


def uneven_light_fraction(g: np.ndarray) -> float:
    """Share of the page whose background (print removed) is clearly darker than its brightest part. A scanner lights the
    whole sheet the same; a large share means a camera and a shadow, also when the edges of the picture are white."""
    import cv2
    s = 400 / max(g.shape)
    small = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else g
    bg = cv2.medianBlur(cv2.morphologyEx(small, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), 21)
    return float((bg < 0.85 * (float(np.percentile(bg, 95)) or 1.0)).mean())


def classify_image(img, raw: bytes, kind: str) -> dict:
    """img: PIL image (already bounds-checked by labs.files.open_image)."""
    from PIL import Image
    exif = {}
    try:
        e = img.getexif()
        exif = {"make": bool(e.get(0x010F)), "model": bool(e.get(0x0110))}
    except Exception:  # noqa: BLE001
        pass
    g = np.asarray(img.convert("L"))
    h, w = g.shape
    fh, fw = max(2, h // 40), max(2, w // 40)
    border = np.concatenate([g[:fh].ravel(), g[-fh:].ravel(), g[:, :fw].ravel(), g[:, -fw:].ravel()])
    border_mean, border_std = float(border.mean()), float(border.std())
    white_exact = float((g == 255).mean())
    # Page area relative to the image's OWN brightness (so a dark photo of a page still counts): the fraction of
    # pixels within 80% of the 95th-percentile brightness. Dev split: radiograph-like negative 0.119, darkest
    # document photo 0.254; threshold 0.18 between them. One image negative only - see OCR_TECHNOLOGY_COMPARISON.md.
    p95 = float(np.percentile(g, 95)) or 1.0
    page_area = float((g > 0.8 * p95).mean())
    bright = float((g > 200).mean())
    feats = {"exif_camera": bool(exif.get("make") or exif.get("model")), "border_mean": round(border_mean, 1),
             "border_std": round(border_std, 1), "white_exact_fraction": round(white_exact, 4),
             "bright_fraction": round(bright, 4), "page_area_fraction": round(page_area, 4), "width": w, "height": h}
    feats["paper_p95"] = round(p95, 1)
    feats["uneven_light_fraction"] = round(uneven_light_fraction(g), 4)
    if page_area < PAGE_AREA_MIN or p95 < PAPER_P95_MIN:
        cls = "unsupported"
    elif feats["exif_camera"] or (border_mean < 200 and kind in ("jpeg", "heic")):
        cls = "mobile_photograph"
    elif kind == "png" and white_exact > 0.5 and border_mean > 250:
        cls = "screenshot"
    elif border_mean > 225 and feats["uneven_light_fraction"] < UNEVEN_LIGHT_MAX:
        cls = "scanned_image"
    else:
        cls = "mobile_photograph"
    _ = (Image, io)
    return {"class": cls, "features": feats, "pages": [{"page": 1, "route": "ocr"}]}
