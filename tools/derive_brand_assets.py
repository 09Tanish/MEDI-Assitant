"""Derive interface-sized variants of the supplied PreventVital logo without redrawing it.

    python tools/derive_brand_assets.py <supplied logo image> <output dir>

The supplied artwork is a stacked logo: the heart-and-DNA symbol above the "PreventVital" wordmark, on a plain
white background. Small interface slots (a 30 px sidebar, a favicon) cannot show the stacked logo legibly, so this
tool only does three things:

1. **Crop** whole regions, splitting at the blank band between the symbol and the wordmark. It finds that band
   in the image; it does not use hard-coded coordinates.
2. **Make the white background transparent** with an exact "colour to alpha" unmix against white. Composited on
   white, every pixel reproduces the original value (within 1/255 rounding), so colours, gradients, proportions and
   the white separations inside the mark are kept.
3. **Pad** to a small even margin, and **scale uniformly** (same factor on both axes) to web sizes.

It never stretches, recolours, re-proportions or redraws the artwork. The original file is kept unchanged next to the
outputs, and a JSON report records the crop boxes and the round-trip error.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

INK = 24        # a channel this far below white counts as artwork when looking for regions
NOISE = 4       # alpha at or below this (of 255) is treated as background (removes off-white speckle)
PAD = 12        # transparent margin, in source pixels
# Web sizes (pixels) chosen for about 2-3x the largest on-screen size of each slot.
WEB = {"preventvital-logo.png": ("height", 400), "preventvital-symbol.png": ("height", 256),
       "preventvital-wordmark.png": ("height", 96), "preventvital-favicon.png": ("height", 64)}


def _to_alpha(rgb: np.ndarray) -> np.ndarray:
    """Exact colour-to-alpha against white: c = a*f + (1-a)*255  =>  a = max_ch (255-c)/255, f = (c-255(1-a))/a."""
    c = rgb.astype(np.float64)
    a = (255.0 - c).max(axis=2) / 255.0
    a[a * 255.0 <= NOISE] = 0.0
    safe = np.where(a > 0, a, 1.0)[..., None]
    fg = np.clip((c - 255.0 * (1.0 - a[..., None])) / safe, 0, 255)
    out = np.dstack([np.rint(fg), np.rint(a * 255.0)]).astype(np.uint8)
    out[a == 0] = 0
    return out


def _bbox(mask: np.ndarray) -> tuple[int, int, int, int]:
    ys, xs = np.where(mask)
    return int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())


def _bands(rows: np.ndarray, lo: int, hi: int, min_gap: int = 6) -> list[tuple[int, int]]:
    """Inked row bands between lo and hi, separated by blank gaps of at least min_gap rows."""
    bands, start, blank = [], None, 0
    for y in range(lo, hi + 1):
        if rows[y]:
            if start is None:
                start = y
            blank = 0
        elif start is not None:
            blank += 1
            if blank >= min_gap:
                bands.append((start, y - blank))
                start, blank = None, 0
    if start is not None:
        bands.append((start, hi))
    return bands


def _crop(rgba: np.ndarray, ink: np.ndarray, top: int, bottom: int, square: bool = False) -> np.ndarray:
    t, b, left, right = _bbox(ink[top:bottom + 1])
    piece = rgba[top + t: top + b + 1, left: right + 1]
    h, w = piece.shape[:2]
    H, W = h + 2 * PAD, w + 2 * PAD
    if square:
        H = W = max(H, W)
    out = np.zeros((H, W, 4), np.uint8)
    y0, x0 = (H - h) // 2, (W - w) // 2
    out[y0:y0 + h, x0:x0 + w] = piece
    return out


def _roundtrip_error(rgba: np.ndarray, rgb: np.ndarray) -> int:
    a = rgba[..., 3:4].astype(np.float64) / 255.0
    back = rgba[..., :3] * a + 255.0 * (1 - a)
    return int(np.abs(np.rint(back) - rgb).max())


def derive(src: Path, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    rgb = np.asarray(Image.open(src).convert("RGB"))
    ink = (255 - rgb.astype(int)).max(axis=2) > INK
    top, bottom, _, _ = _bbox(ink)
    bands = _bands(ink.any(axis=1), top, bottom)
    if len(bands) != 2:
        raise SystemExit(f"expected a symbol above a wordmark (2 bands), found {len(bands)}: {bands}")
    (s0, s1), (w0, w1) = bands
    rgba = _to_alpha(rgb)
    rgba[~ink & (rgba[..., 3] <= NOISE)] = 0
    pieces = {
        "preventvital-logo.png": _crop(rgba, ink, top, bottom),
        "preventvital-symbol.png": _crop(rgba, ink, s0, s1, square=True),
        "preventvital-wordmark.png": _crop(rgba, ink, w0, w1),
    }
    pieces["preventvital-favicon.png"] = pieces["preventvital-symbol.png"]
    report = {"source": src.name, "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
              "source_size": list(rgb.shape[1::-1]), "symbol_rows": [s0, s1], "wordmark_rows": [w0, w1],
              "max_roundtrip_error_on_white": _roundtrip_error(rgba, rgb), "outputs": {}}
    for name, arr in pieces.items():
        img = Image.fromarray(arr, "RGBA")
        _, size = WEB[name]
        scale = size / img.height
        img = img.resize((max(1, round(img.width * scale)), size), Image.LANCZOS)  # Pillow premultiplies RGBA
        img.save(out / name, optimize=True)
        report["outputs"][name] = {"size": [img.width, img.height],
                                   "aspect_source": round(arr.shape[1] / arr.shape[0], 4),
                                   "aspect_output": round(img.width / img.height, 4)}
    shutil.copyfile(src, out / ("preventvital-logo-original" + src.suffix.lower()))
    (out / "derivation.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(derive(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
