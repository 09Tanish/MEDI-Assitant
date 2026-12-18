"""
Image quality assessment for photographs and scans (OCR-02).

Each check measures one technical property and produces a patient-facing message when it looks like a problem.
These are measurements of the IMAGE, not of extraction accuracy: a good-looking photo can still be read wrongly,
and every extracted value still needs review. The thresholds below were chosen on the dev split of the frozen
synthetic benchmark by comparing each metric with measured extraction recall (docs/design/MOBILE_REPORT_SCANNING.md);
they are technical heuristics, not clinical thresholds, and are not validated on real photographs.

A photo is never accepted because of a quality score alone. `retake_recommended` only adds a warning and, in the
interface, an offer to retake.
"""
from __future__ import annotations

import numpy as np

QUALITY_VERSION = "labs-quality-1.0.0"

# Technical thresholds, calibrated on the 80 dev-split photographs against measured complete-observation recall
# (docs/design/MOBILE_REPORT_SCANNING.md, table "quality metric vs extraction"). Units: see each metric.
BLUR_MIN = 40.0              # Laplacian variance. Dev: blurred photos 11.8-15.9 (recall 0/51), all others >= 70.8
MIN_TEXT_HEIGHT_PX = 11.0    # median text height in original pixels. Dev: 9.0 px photos recall 0.14-0.40 (warning only)
DARK_MEAN_MAX = 95.0         # paper brightness. Dev: low-light photos 103.9-104.3 still read 0.6-1.0 (not flagged)
SHADOW_RATIO_MIN = 0.62      # background 5th/95th percentile. Dev: shadowed 0.24, others >= 0.90
GLARE_FRACTION_MAX = 0.02    # saturated paper fraction. Dev: glare photos 0.105-0.127, others <= 0.0045
EDGE_TEXT_FRACTION_MAX = 0.002  # text touching the outer frame. Dev: cropped photos 0.0043-0.0057, others 0.0
# A blurred photo is refused rather than read: on dev no blurred photo produced a single complete observation.
REFUSE_ISSUES = ("blur",)

MESSAGES = {
    "blur": "The photo looks blurred. Hold the phone still, tap to focus and take it again.",
    "low_resolution": "The text is very small in this photo. Move closer so the page fills the screen.",
    "poor_lighting": "The photo is too dark. Take it in brighter, even light.",
    "shadow": "Part of the page is in shadow. Move so your phone does not cast a shadow on the report.",
    "glare": "There is a bright reflection on the page. Tilt the page or turn off the flash.",
    "rotation": "The page was sideways or upside down; it was turned automatically. Please check the values.",
    "perspective": "The page was photographed at an angle; it was straightened automatically. Please check values.",
    "cropped": "Part of the page may be cut off. Make sure all four edges of the page are in the photo.",
    "page_not_found": "The edges of the page could not be found. Place the report on a darker, plain surface.",
}


def _gray_small(gray: np.ndarray, width: int = 1200) -> np.ndarray:
    import cv2
    if gray.shape[1] <= width:
        return gray
    s = width / gray.shape[1]
    return cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)


def assess(gray: np.ndarray, *, is_photo: bool) -> dict:
    """Return metrics, issues and messages. Never raises on content."""
    import cv2
    from .preprocess import find_document_quad
    small = _gray_small(gray)
    scale = small.shape[1] / gray.shape[1]
    m: dict = {}
    issues: list[str] = []
    m["blur_laplacian_var"] = round(float(cv2.Laplacian(small, cv2.CV_64F).var()), 2)
    if m["blur_laplacian_var"] < BLUR_MIN:
        issues.append("blur")
    # text height: connected components of dark pixels
    inv = cv2.adaptiveThreshold(small, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 15)
    n, _, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=8)
    heights = [s[3] for s in stats[1:] if 3 <= s[3] <= 80 and 2 <= s[2] <= 120 and s[4] >= 6]
    m["text_components"] = len(heights)
    m["median_text_height_px"] = round(float(np.median(heights)) / scale, 1) if heights else None
    if m["median_text_height_px"] is not None and m["median_text_height_px"] < MIN_TEXT_HEIGHT_PX:
        issues.append("low_resolution")
    quad = find_document_quad(gray) if is_photo else None
    m["page_boundary_found"] = quad is not None
    if quad is not None:
        mask = np.zeros(gray.shape, np.uint8)
        cv2.fillConvexPoly(mask, quad.astype(np.int32), 255)
        mask = cv2.resize(mask, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST)
        side = np.linalg.norm(quad[1] - quad[0]), np.linalg.norm(quad[2] - quad[1]), \
            np.linalg.norm(quad[3] - quad[2]), np.linalg.norm(quad[0] - quad[3])
        m["perspective_ratio"] = round(float(min(side[0], side[2]) / max(side[0], side[2]) *
                                             min(side[1], side[3]) / max(side[1], side[3])), 3)
        if m["perspective_ratio"] < 0.93:
            issues.append("perspective")
    else:
        mask = np.full(small.shape, 255, np.uint8)
        if is_photo:
            issues.append("page_not_found")
    paper = small[mask > 0]
    bgest = cv2.medianBlur(cv2.morphologyEx(small, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8)), 31)
    bgp = bgest[mask > 0]
    m["paper_mean"] = round(float(paper.mean()), 1) if paper.size else None
    if m["paper_mean"] is not None and m["paper_mean"] < DARK_MEAN_MAX:
        issues.append("poor_lighting")
    if bgp.size:
        p5, p95 = np.percentile(bgp, 5), np.percentile(bgp, 95)
        m["shadow_ratio"] = round(float(p5 / max(p95, 1)), 3)
        if m["shadow_ratio"] < SHADOW_RATIO_MIN and "poor_lighting" not in issues:
            issues.append("shadow")
    sat = cv2.GaussianBlur(small, (5, 5), 0)[mask > 0]
    m["glare_fraction"] = round(float((sat >= 250).mean()), 5) if sat.size else 0.0
    if is_photo and m["glare_fraction"] > GLARE_FRACTION_MAX:
        issues.append("glare")
    # cut-off text: text pixels touching the outer frame of the image
    fh, fw = max(2, int(small.shape[0] * 0.015)), max(2, int(small.shape[1] * 0.015))
    frame = np.zeros_like(inv)
    frame[:fh], frame[-fh:], frame[:, :fw], frame[:, -fw:] = 1, 1, 1, 1
    text_px = int((inv > 0).sum())
    m["edge_text_fraction"] = round(float(((inv > 0) & (frame > 0)).sum() / max(text_px, 1)), 4)
    if m["edge_text_fraction"] > EDGE_TEXT_FRACTION_MAX:
        issues.append("cropped")
    return {"version": QUALITY_VERSION, "metrics": m, "issues": issues,
            "messages": [MESSAGES[i] for i in issues], "retake_recommended": bool(set(issues) & {
                "blur", "low_resolution", "poor_lighting", "glare", "cropped", "page_not_found"})}
