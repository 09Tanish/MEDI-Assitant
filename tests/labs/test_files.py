"""Upload inspection (type, size, pages, dimensions, corruption) and encrypted file storage."""
from __future__ import annotations

import io
import os
import stat
import struct
import zlib

import pymupdf
import pytest
from PIL import Image

from preventvital.config import load_config
from preventvital.core import crypto
from preventvital.labs.files import EncryptedFileStore, UploadRejected, inspect_upload, sniff

from .conftest import sample

CFG = load_config("testing")


def _png(w=400, h=300) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, format="PNG")
    return buf.getvalue()


def _rejected(data, name, cfg=CFG) -> UploadRejected:
    with pytest.raises(UploadRejected) as exc:
        inspect_upload(data, name, cfg)
    return exc.value


def test_accepts_each_supported_type_by_content():
    for name in ("report_text_basic", "report_image_png", "report_image_jpeg", "report_heic_lipids"):
        data, ext = sample(name)
        info = inspect_upload(data, "x" + ext, CFG)
        assert info.kind == {".pdf": "pdf", ".png": "png", ".jpg": "jpeg", ".heic": "heic"}[ext]
        assert info.size_bytes == len(data)


def test_type_is_detected_from_content_not_extension():
    assert sniff(b"MZ\x90\x00 pretend exe") is None
    assert _rejected(b"MZ\x90\x00" * 100, "report.pdf").code == "unsupported_type"
    assert _rejected(b"<html><script>alert(1)</script></html>", "report.png").status == 415
    assert _rejected(_png(), "report.pdf").code == "type_mismatch"     # PNG bytes with a PDF name
    assert inspect_upload(_png(), None, CFG).kind == "png"            # no name: content decides


def test_empty_and_oversized_files():
    assert _rejected(b"", "a.pdf").code == "empty_file"
    small = {**CFG, "LAB_MAX_UPLOAD_BYTES": 1000}
    err = _rejected(_png(), "a.png", small)
    assert (err.code, err.status) == ("file_too_large", 413)


def test_corrupt_pdf_and_truncated_image():
    assert _rejected(b"%PDF-1.7\n garbage that is not a pdf" * 3, "a.pdf").code == "corrupt_file"
    png = _png()
    assert _rejected(png[: len(png) // 2], "a.png").code == "corrupt_file"
    jpg, _ = sample("report_image_jpeg")
    assert _rejected(jpg[:400], "a.jpg").code == "corrupt_file"


def test_encrypted_pdf_rejected():
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "synthetic")
    data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="synthetic-pw", owner_pw="synthetic-owner")
    assert _rejected(data, "a.pdf").code == "encrypted_pdf"


def test_page_count_limit():
    doc = pymupdf.open()
    for _ in range(4):
        doc.new_page()
    assert _rejected(doc.tobytes(), "a.pdf", {**CFG, "LAB_MAX_PDF_PAGES": 3}).code == "too_many_pages"


def test_image_dimension_limits():
    assert _rejected(_png(2000, 2000), "a.png", {**CFG, "LAB_MAX_IMAGE_PIXELS": 1_000_000}).code == "image_too_large"
    assert _rejected(_png(100, 80), "a.png").code == "image_too_small"


def test_decompression_bomb_header_is_rejected_before_decoding():
    """A tiny PNG whose header claims 60000 x 60000 pixels."""
    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))
    ihdr = struct.pack(">IIBBBBB", 60000, 60000, 8, 0, 0, 0, 0)
    bomb = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"\x00" * 1000)) + chunk(b"IEND", b"")
    assert len(bomb) < 2000
    assert _rejected(bomb, "bomb.png").code == "image_too_large"


# ------------------------------------------------------------------ storage
def test_store_encrypts_randomises_names_and_restricts_permissions(tmp_path):
    crypto.set_keyring(crypto.KeyRing(["testing-only-key-never-use-for-real-data-0000"]))
    store = EncryptedFileStore(tmp_path / "files")
    data, _ = sample("report_text_basic")
    key = store.put(data)
    assert len(key) == 32 and all(c in "0123456789abcdef" for c in key)
    path = tmp_path / "files" / key
    on_disk = path.read_bytes()
    assert on_disk.startswith(b"pv1:") and b"%PDF" not in on_disk and b"Asha" not in on_disk
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert store.get(key) == data
    assert store.put(data) != key                       # same content, new random name
    assert store.delete(key) and not path.exists() and not store.delete(key)


@pytest.mark.parametrize("bad", ["../etc/passwd", "..", "/abs", "a" * 31, "A" * 32, "0" * 31 + "/", "", None])
def test_store_rejects_path_traversal_keys(tmp_path, bad):
    store = EncryptedFileStore(tmp_path)
    with pytest.raises(ValueError):
        store.get(bad)


def test_store_rotation_keeps_content_readable_with_new_key(tmp_path):
    old, new = "synthetic-old-key-material-0000000000000", "synthetic-new-key-material-1111111111111"
    crypto.set_keyring(crypto.KeyRing([old]))
    store = EncryptedFileStore(tmp_path)
    key = store.put(b"%PDF-synthetic")
    crypto.set_keyring(crypto.KeyRing([new, old]))
    store.rotate(key)
    crypto.set_keyring(crypto.KeyRing([new]))
    assert store.get(key) == b"%PDF-synthetic"
    crypto.set_keyring(crypto.KeyRing(["testing-only-key-never-use-for-real-data-0000"]))
