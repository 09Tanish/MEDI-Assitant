"""tools/derive_brand_assets.py: crops and unmixes the supplied logo without changing its look (synthetic image)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("derive_brand_assets", ROOT / "tools" / "derive_brand_assets.py")
dba = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dba)


def _synthetic(path: Path) -> np.ndarray:
    img = np.full((400, 400, 3), 255, np.uint8)
    img[60:220, 120:280] = (112, 37, 181)           # "symbol": brand purple block
    img[100:140, 150:250] = (255, 255, 255)         # an internal white separation inside the mark
    img[260:300, 60:340] = (7, 91, 213)             # "wordmark": brand blue bar
    img[260:300, 60:80] = (236, 40, 156)
    Image.fromarray(img).save(path)
    return img


def test_split_unmix_and_uniform_scale(tmp_path):
    src = tmp_path / "logo.png"
    _synthetic(src)
    report = dba.derive(src, tmp_path / "out")
    assert report["symbol_rows"] == [60, 219] and report["wordmark_rows"] == [260, 299]
    assert report["max_roundtrip_error_on_white"] <= 1
    for name, info in report["outputs"].items():
        assert abs(info["aspect_output"] - info["aspect_source"]) / info["aspect_source"] < 0.01, name
    sym = np.asarray(Image.open(tmp_path / "out" / "preventvital-symbol.png")).astype(float)
    assert sym.shape[0] == sym.shape[1] == 256
    # composited on white, the inside of the mark shows the original colour (a point well inside the solid area)
    ys, xs = np.where(sym[..., 3] > 0)
    px = sym[ys.min() + 20, xs.min() + 20]
    on_white = np.rint(px[:3] * px[3] / 255 + 255 * (1 - px[3] / 255))
    assert np.abs(on_white - (112, 37, 181)).max() <= 2
    assert (tmp_path / "out" / "preventvital-logo-original.png").read_bytes() == src.read_bytes()
    assert json.loads((tmp_path / "out" / "derivation.json").read_text())["source_sha256"]


def test_refuses_artwork_without_symbol_and_wordmark(tmp_path):
    img = np.full((200, 200, 3), 255, np.uint8)
    img[50:150, 50:150] = (112, 37, 181)
    Image.fromarray(img).save(tmp_path / "one.png")
    with pytest.raises(SystemExit):
        dba.derive(tmp_path / "one.png", tmp_path / "out")


def test_installed_brand_files_match_the_derivation_record():
    brand = ROOT / "frontend" / "public" / "brand"
    record = json.loads((brand / "derivation.json").read_text())
    for name, info in record["outputs"].items():
        with Image.open(brand / name) as im:
            assert list(im.size) == info["size"], name
    assert (ROOT / "static" / "app" / "brand" / "preventvital-logo.png").read_bytes() == \
        (brand / "preventvital-logo.png").read_bytes()
