"""
Bounded, reproducible image preprocessing with recorded transformations (OCR-03).

The original image is never modified: every step returns a new array and appends a record to `Transform.steps`.
Each geometric step contributes a 3x3 matrix, so a box found on the processed image is mapped back to the original
image with `Transform.to_original`. Photometric steps (illumination flattening, contrast) never change geometry.

Safety rules
  * Binarisation can erase decimal points and minus signs, so a profile that binarises is adopted only when the
    dev-split measurement shows numeric accuracy does not fall (docs/data/DOCUMENT_PREPROCESSING.md). Global Otsu
    after a 3x3 Gaussian (`denoise_binarize`) is measured separately from local adaptive thresholding.
  * No morphological opening/erosion on text (it removes small marks such as "." and "-").
  * Every step is bounded: output size is capped by LAB_MAX_IMAGE_PIXELS; no step loops on input content.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

PREPROCESS_VERSION = "labs-preprocess-1.1.0"
PROFILES = {
    # name: ordered steps. Chosen by measurement on the dev split (docs/research/OCR_TECHNOLOGY_COMPARISON.md).
    "none": (),
    "scan": ("orientation", "deskew", "upscale"),
    # light first, then the angle: a shadow edge looks like a tilted line to the angle estimate (audit AUD-03-004)
    "photo": ("orientation", "document_boundary", "flatten_illumination", "deskew", "upscale"),
    "photo_contrast": ("orientation", "document_boundary", "deskew", "flatten_illumination", "contrast", "upscale"),
    "photo_threshold": ("orientation", "document_boundary", "deskew", "flatten_illumination", "adaptive_threshold",
                        "upscale"),
    "scan_otsu": ("orientation", "deskew", "upscale", "denoise_binarize", "remove_rules"),
    "photo_otsu": ("orientation", "document_boundary", "flatten_illumination", "deskew", "upscale",
                   "denoise_binarize", "remove_rules"),
}


@dataclass
class Transform:
    """Accumulated mapping from ORIGINAL image pixels to PROCESSED image pixels, plus a step log."""
    matrix: np.ndarray = field(default_factory=lambda: np.eye(3))
    steps: list[dict] = field(default_factory=list)
    original_size: tuple[int, int] = (0, 0)        # (width, height)

    def add(self, name: str, m: np.ndarray | None = None, **info) -> None:
        if m is not None:
            self.matrix = m @ self.matrix
            info["matrix"] = [[round(float(v), 6) for v in row] for row in m]
        self.steps.append({"step": name, **info})

    def to_original(self, box: tuple[float, float, float, float]) -> list[float]:
        """Axis-aligned box in processed pixels -> axis-aligned box (enclosing) in original pixels."""
        inv = np.linalg.inv(self.matrix)
        x0, y0, x1, y1 = box
        pts = np.array([[x0, y0, 1], [x1, y0, 1], [x1, y1, 1], [x0, y1, 1]], dtype=float) @ inv.T
        xs, ys = pts[:, 0] / pts[:, 2], pts[:, 1] / pts[:, 2]
        w, h = self.original_size
        return [round(float(np.clip(xs.min(), 0, w)), 1), round(float(np.clip(ys.min(), 0, h)), 1),
                round(float(np.clip(xs.max(), 0, w)), 1), round(float(np.clip(ys.max(), 0, h)), 1)]

    def record(self) -> dict:
        return {"version": PREPROCESS_VERSION, "steps": self.steps,
                "original_to_processed": [[round(float(v), 6) for v in row] for row in self.matrix]}


def _rot90(gray: np.ndarray, k: int, t: Transform) -> np.ndarray:
    """Rotate clockwise by k*90 degrees."""
    import cv2
    h, w = gray.shape
    k %= 4
    if k == 0:
        return gray
    code = {1: cv2.ROTATE_90_CLOCKWISE, 2: cv2.ROTATE_180, 3: cv2.ROTATE_90_COUNTERCLOCKWISE}[k]
    m = {1: np.array([[0, -1, h - 1], [1, 0, 0], [0, 0, 1]], float),
         2: np.array([[-1, 0, w - 1], [0, -1, h - 1], [0, 0, 1]], float),
         3: np.array([[0, 1, 0], [-1, 0, w - 1], [0, 0, 1]], float)}[k]
    t.add("orientation", m, degrees_clockwise=90 * k)
    return cv2.rotate(gray, code)


def orientation(gray: np.ndarray, t: Transform, timeout: int) -> np.ndarray:
    from .engines import tesseract_available, tesseract_orientation
    if not tesseract_available():
        t.add("orientation", None, result="not_checked")
        return gray
    import cv2
    small = gray
    if max(gray.shape) > 2200:                      # OSD on a reduced copy keeps it fast; result is a rotation only
        s = 2200 / max(gray.shape)
        small = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    res = tesseract_orientation(small, timeout)
    if res is None:
        t.add("orientation", None, result="unknown")
        return gray
    rot, conf = res
    if rot % 360 == 0:
        t.add("orientation", None, result="upright_or_uncertain", osd_rotate=rot, osd_confidence=round(conf, 2))
        return gray
    # OSD is a proposal, not a decision: on the dev split it turned an upright photo upside down. Read a reduced copy
    # both ways and keep the orientation with more confidently recognised words.
    keep, turned = _reading_score(small, 0, timeout), _reading_score(small, rot // 90, timeout)
    if turned <= keep:
        t.add("orientation", None, result="osd_rejected", osd_rotate=rot, osd_confidence=round(conf, 2),
              words_upright=keep, words_rotated=turned)
        return gray
    t.steps.append({"step": "orientation_check", "osd_rotate": rot, "osd_confidence": round(conf, 2),
                    "words_upright": keep, "words_rotated": turned})
    return _rot90(gray, rot // 90, t)


def _reading_score(gray: np.ndarray, k: int, timeout: int) -> int:
    """Number of words of 3+ letters or digits that Tesseract reads with confidence >= 70 on a rotated copy."""
    import cv2
    import pytesseract
    img = np.rot90(gray, -k) if k % 4 else gray
    img = cv2.threshold(cv2.GaussianBlur(img, (3, 3), 0), 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    try:
        d = pytesseract.image_to_data(img, config="--psm 6", output_type=pytesseract.Output.DICT, timeout=timeout)
    except Exception:  # noqa: BLE001 - a failed read scores nothing
        return 0
    return sum(1 for txt, c in zip(d["text"], d["conf"])
               if float(c) >= 70 and sum(ch.isalnum() for ch in txt) >= 3)


def _order_quad(pts: np.ndarray) -> np.ndarray:
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype=np.float32)


def find_document_quad(gray: np.ndarray) -> np.ndarray | None:
    """Largest convex quadrilateral covering 25-98 % of the image (a sheet of paper), or None.

    Uneven light can split a sheet into a bright and a dark part, and the bright part is a clean quadrilateral too.
    Warping to it removes the rest of the page without a trace (audit package 3, AUD-03-004), so a candidate is used only
    when it is bounded by real edges and leaves no print outside. Without one the whole photo is read, which loses nothing.
    A second, lower threshold finds a sheet whose shaded part is still brighter than the surface it lies on."""
    import cv2
    h, w = gray.shape
    scale = 900 / max(h, w)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else gray
    scale = min(scale, 1.0)
    blur = cv2.GaussianBlur(small, (5, 5), 0)
    high, _ = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    darker = blur[blur <= high]
    low = cv2.threshold(darker.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0] if darker.size else high
    print_mask = None
    for level in (high, low):
        th = cv2.morphologyEx(np.where(blur > level, 255, 0).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        contours, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        area_img = small.shape[0] * small.shape[1]
        for c in sorted(contours, key=cv2.contourArea, reverse=True)[:3]:
            if not 0.25 * area_img <= cv2.contourArea(c) <= 0.98 * area_img:
                continue
            approx = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
            if len(approx) != 4 or not cv2.isContourConvex(approx):
                continue
            quad = _order_quad(approx.reshape(4, 2).astype(np.float32))
            if print_mask is None:
                print_mask = _print_mask(small)
            if plausible_page(quad) and _has_page_edges(blur, quad) and not _print_outside(print_mask, quad):
                return quad / scale
    return None


def _print_mask(small: np.ndarray) -> np.ndarray:
    """Pixels clearly darker than the surface right around them, in small pieces: letters and digits, not large shapes."""
    import cv2
    bg = cv2.medianBlur(cv2.morphologyEx(small, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), 9)
    dark = (small.astype(np.float32) < 0.80 * bg.astype(np.float32)).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    keep = np.zeros(n, np.uint8)
    keep[1:] = (stats[1:, cv2.CC_STAT_HEIGHT] <= 30) & (stats[1:, cv2.CC_STAT_AREA] >= 3)
    return keep[labels]


def _print_outside(mask: np.ndarray, quad: np.ndarray, share: float = 0.03) -> bool:
    """True when more than `share` of the print lies outside the quadrilateral (a margin of 6 pixels is allowed)."""
    import cv2
    inside = np.zeros(mask.shape, np.uint8)
    cv2.fillConvexPoly(inside, quad.astype(np.int32), 1)
    inside = cv2.dilate(inside, np.ones((13, 13), np.uint8))
    total = int(mask.sum())
    return total > 0 and int((mask & (1 - inside)).sum()) > share * total


def _has_page_edges(blur: np.ndarray, quad: np.ndarray, min_step: float = 0.06) -> bool:
    """The edge of a sheet is a step in brightness; a contour of slowly changing light is not. Every side that does not
    lie on the border of the image must be brighter just inside than just outside, along most of its length."""
    h, w = blur.shape
    centre = quad.mean(0)
    for a, b in zip(quad, np.roll(quad, -1, axis=0)):
        if any(max(abs(p[axis] - border) for p in (a, b)) <= 6 for axis, border in ((0, 0), (0, w - 1), (1, 0), (1, h - 1))):
            continue
        along = a + np.linspace(0.05, 0.95, 60)[:, None] * (b - a)
        normal = np.array([a[1] - b[1], b[0] - a[0]]) / max(float(np.linalg.norm(b - a)), 1e-6)
        if normal @ (centre - (a + b) / 2) < 0:
            normal = -normal
        take = lambda pts: blur[np.clip(pts[:, 1].round().astype(int), 0, h - 1),   # noqa: E731
                                np.clip(pts[:, 0].round().astype(int), 0, w - 1)].astype(float)
        inner, outer = take(along + 6 * normal), take(along - 6 * normal)
        if float(np.median((inner - outer) / np.maximum(inner, 1))) < min_step:
            return False
    return True


def plausible_page(quad: np.ndarray, min_ratio: float = 0.6) -> bool:
    """A photographed sheet keeps opposite sides of similar length; a quadrilateral traced along a shadow edge does
    not (dev split: 0.38 on a shadowed photo whose warp destroyed the text)."""
    top, bottom = np.linalg.norm(quad[1] - quad[0]), np.linalg.norm(quad[2] - quad[3])
    left, right = np.linalg.norm(quad[3] - quad[0]), np.linalg.norm(quad[2] - quad[1])
    return min(top, bottom) / max(top, bottom, 1e-6) >= min_ratio and \
        min(left, right) / max(left, right, 1e-6) >= min_ratio


def document_boundary(gray: np.ndarray, t: Transform) -> np.ndarray:
    import cv2
    quad = find_document_quad(gray)
    if quad is None:
        t.add("document_boundary", None, result="not_found")
        return gray
    wa = np.linalg.norm(quad[1] - quad[0])
    wb = np.linalg.norm(quad[2] - quad[3])
    ha = np.linalg.norm(quad[3] - quad[0])
    hb = np.linalg.norm(quad[2] - quad[1])
    W, H = int(max(wa, wb)), int(max(ha, hb))
    dst = np.array([[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]], dtype=np.float32)
    m = cv2.getPerspectiveTransform(quad, dst)
    t.add("document_boundary", m.astype(float), result="warped", quad=[[round(float(x), 1) for x in p] for p in quad])
    return cv2.warpPerspective(gray, m, (W, H), flags=cv2.INTER_CUBIC, borderValue=255)


def estimate_skew(gray: np.ndarray, max_angle: float = 5.0) -> float:
    """Small-angle skew (degrees) by projection profile: the rotation that makes the row sums of the dark-pixel image
    most peaked (text lines and rules horizontal). Coarse search in 0.25 degree steps, then 0.05 around the best."""
    import cv2
    h, w = gray.shape
    s = 1000 / max(h, w) if max(h, w) > 1000 else 1.0
    small = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else gray
    inv = cv2.threshold(small, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1].astype(np.float32)
    sh, sw = inv.shape
    centre = (sw / 2, sh / 2)

    def score(a: float) -> float:
        m = cv2.getRotationMatrix2D(centre, a, 1.0)
        rot = cv2.warpAffine(inv, m, (sw, sh), flags=cv2.INTER_NEAREST, borderValue=0)
        prof = rot.sum(axis=1)
        return float(np.sum(np.diff(prof) ** 2))

    coarse = np.arange(-max_angle, max_angle + 1e-9, 0.25)
    best = max(coarse, key=score)
    fine = np.arange(best - 0.25, best + 0.25 + 1e-9, 0.05)
    best = max(fine, key=score)
    # returned as the rotation (cv2 convention, degrees counter-clockwise) that straightens the page
    return round(float(best), 3)


def deskew(gray: np.ndarray, t: Transform) -> np.ndarray:
    import cv2
    angle = estimate_skew(gray)
    if abs(angle) < 0.25:
        t.add("deskew", None, result="not_needed", angle=round(angle, 3))
        return gray
    h, w = gray.shape
    m2 = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    t.add("deskew", np.vstack([m2, [0, 0, 1]]), angle=round(angle, 3))
    return cv2.warpAffine(gray, m2, (w, h), flags=cv2.INTER_CUBIC, borderValue=255)


def flatten_illumination(gray: np.ndarray, t: Transform) -> np.ndarray:
    """Divide by a smooth background estimate: removes shadows and uneven light without thresholding."""
    import cv2
    k = max(31, (min(gray.shape) // 25) | 1)
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    bg = cv2.medianBlur(bg, k if k % 2 else k + 1)
    out = cv2.divide(gray, np.maximum(bg, 1), scale=255)
    t.add("flatten_illumination", None, kernel=int(k))
    return out


def contrast(gray: np.ndarray, t: Transform) -> np.ndarray:
    import cv2
    t.add("contrast", None, method="CLAHE", clip=2.0, tiles=8)
    return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)


def adaptive_threshold(gray: np.ndarray, t: Transform) -> np.ndarray:
    import cv2
    t.add("adaptive_threshold", None, method="gaussian", block=31, c=11)
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11)


def denoise_binarize(gray: np.ndarray, t: Transform) -> np.ndarray:
    """3x3 Gaussian (suppresses paper grain and JPEG noise) followed by a single global Otsu threshold."""
    import cv2
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    thr, out = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    t.add("denoise_binarize", None, method="gaussian3+otsu", threshold=float(thr))
    return out


def remove_rules(gray: np.ndarray, t: Transform) -> np.ndarray:
    """Paint over table rules and box borders: straight dark runs at least 1/15 of the page wide (horizontal) or
    2.2 character heights tall (vertical).

    The structuring elements are long thin lines, so a decimal point, minus sign or comparison symbol (a few pixels
    long) can never match them; text strokes are not eroded because only the opened LINE mask is painted."""
    import cv2
    h, w = gray.shape
    inv = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    horiz = cv2.morphologyEx(inv, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, w // 15), 1)))
    # vertical rules (box sides) can be as short as one table row, so their kernel follows the text height:
    # 2.2 x the median character height is longer than any glyph stroke (l, 1, |) yet shorter than a row border
    n, _, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=8)
    if n > 1:
        # glyph-sized components only: not specks, not the long thin rules themselves
        hs, ws = stats[1:, cv2.CC_STAT_HEIGHT], stats[1:, cv2.CC_STAT_WIDTH]
        heights = hs[(hs >= 6) & (hs <= h // 4) & (ws <= 3 * hs)]
    else:
        heights = np.array([])
    out = gray.copy()
    if heights.size:
        vk = max(20, int(2.2 * float(np.median(heights))))
        vert = cv2.morphologyEx(inv, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, vk)))
    else:
        vk, vert = None, np.zeros_like(inv)   # text height unknown: leave vertical strokes alone
    mask = cv2.dilate(horiz | vert, np.ones((3, 3), np.uint8))
    out[mask > 0] = 255 if set(np.unique(gray[::7, ::7])) <= {0, 255} else int(np.median(gray))
    t.add("remove_rules", None, pixels=int((mask > 0).sum()), vertical_kernel=vk)
    return out


def upscale(gray: np.ndarray, t: Transform, max_pixels: int, target_width: int = 2200) -> np.ndarray:
    import cv2
    h, w = gray.shape
    if w >= target_width * 0.9:
        t.add("upscale", None, result="not_needed", width=w)
        return gray
    s = target_width / w
    if (w * s) * (h * s) > max_pixels:
        s = (max_pixels / (w * h)) ** 0.5
    if s <= 1.0:
        t.add("upscale", None, result="limited_by_pixel_cap", width=w)
        return gray
    t.add("upscale", np.diag([s, s, 1.0]), factor=round(s, 4))
    return cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)


def run(gray: np.ndarray, profile: str, cfg: dict) -> tuple[np.ndarray, Transform]:
    t = Transform(original_size=(gray.shape[1], gray.shape[0]))
    t.add("profile", None, profile=profile)
    timeout = int(cfg.get("LAB_OCR_TIMEOUT_SECONDS", 60))
    for step in PROFILES[profile]:
        if step == "orientation":
            gray = orientation(gray, t, timeout)
        elif step == "document_boundary":
            gray = document_boundary(gray, t)
        elif step == "deskew":
            gray = deskew(gray, t)
        elif step == "flatten_illumination":
            gray = flatten_illumination(gray, t)
        elif step == "contrast":
            gray = contrast(gray, t)
        elif step == "adaptive_threshold":
            gray = adaptive_threshold(gray, t)
        elif step == "remove_rules":
            gray = remove_rules(gray, t)
        elif step == "denoise_binarize":
            gray = denoise_binarize(gray, t)
        elif step == "upscale":
            gray = upscale(gray, t, int(cfg.get("LAB_MAX_IMAGE_PIXELS", 40_000_000)))
    return gray, t
