"""
Upload validation and encrypted file storage for laboratory reports.

* The type is decided from the file's bytes (magic numbers), then the file is
  fully opened by the matching parser; the filename extension must agree.
* Limits: size, PDF pages, image pixels (decompression bombs), minimum size.
* Files are stored encrypted (Fernet) under random 32-hex names inside one
  directory; names are never derived from user input (no path traversal).
* Nothing here logs file contents.
"""
from __future__ import annotations

import io
import os
import re
import secrets
import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from PIL import Image, UnidentifiedImageError

from ..core.crypto import get_keyring

try:  # HEIC/HEIF support
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF_AVAILABLE = True
except ImportError:  # pragma: no cover - dependency is in requirements.txt
    HEIF_AVAILABLE = False

pymupdf.TOOLS.mupdf_display_errors(False)   # MuPDF must not print document contents/errors to stderr

KINDS = {"pdf": "application/pdf", "jpeg": "image/jpeg", "png": "image/png", "heic": "image/heic"}
EXTENSIONS = {".pdf": "pdf", ".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".heic": "heic", ".heif": "heic"}
PHOTO_KINDS = frozenset({"jpeg", "heic"})   # camera formats; see LAB_PHOTO_UPLOADS in config.py
_HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1"}
_STORAGE_KEY = re.compile(r"^[0-9a-f]{32}$")


class UploadRejected(ValueError):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


@dataclass(frozen=True)
class InspectedFile:
    kind: str            # pdf | jpeg | png | heic
    content_type: str
    size_bytes: int
    pages: int
    width: int | None = None
    height: int | None = None


def sniff(data: bytes) -> str | None:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        brands = {data[8:12]} | {data[i:i + 4] for i in range(16, min(len(data), 64), 4)}
        if brands & _HEIF_BRANDS and b"avif" not in brands:
            return "heic"
    return None


def inspect_upload(data: bytes, filename: str | None, cfg: dict) -> InspectedFile:
    if not data:
        raise UploadRejected("empty_file", "The file is empty.")
    if len(data) > cfg["LAB_MAX_UPLOAD_BYTES"]:
        raise UploadRejected("file_too_large", "The file is larger than the allowed size.", 413)
    kind = sniff(data)
    if kind is None:
        raise UploadRejected("unsupported_type", "Only PDF, JPG, PNG and HEIC reports are supported.", 415)
    ext = Path(filename or "").suffix.lower()
    if ext and EXTENSIONS.get(ext) != kind:
        raise UploadRejected("type_mismatch", "The file's contents do not match its extension.", 415)
    if kind == "pdf":
        return _inspect_pdf(data, cfg)
    if kind in PHOTO_KINDS and not cfg.get("LAB_PHOTO_UPLOADS", False):
        raise UploadRejected("photo_not_supported", "Photos (JPG, HEIC) of reports are not supported yet because "
                             "text recognition on photos was not reliable in testing. Please upload the PDF from "
                             "your laboratory, or a PNG scan.", 415)
    if kind == "heic" and not HEIF_AVAILABLE:
        raise UploadRejected("unsupported_type", "HEIC support is not installed on this server.", 415)
    return _inspect_image(data, kind, cfg)


def _inspect_pdf(data: bytes, cfg: dict) -> InspectedFile:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - any parser failure is a corrupt upload
        raise UploadRejected("corrupt_file", "The PDF could not be read.") from exc
    with doc:
        if doc.needs_pass or doc.is_encrypted:
            raise UploadRejected("encrypted_pdf", "Password-protected PDFs are not supported.")
        pages = doc.page_count
        if pages < 1:
            raise UploadRejected("corrupt_file", "The PDF has no pages.")
        if pages > cfg["LAB_MAX_PDF_PAGES"]:
            raise UploadRejected("too_many_pages", f"Reports may have at most {cfg['LAB_MAX_PDF_PAGES']} pages.")
        try:
            for page in doc:
                _ = page.rect  # touch every page so broken page trees fail now
        except Exception as exc:  # noqa: BLE001
            raise UploadRejected("corrupt_file", "The PDF could not be read.") from exc
    return InspectedFile("pdf", KINDS["pdf"], len(data), pages)


def open_image(data: bytes, cfg: dict) -> Image.Image:
    """Open, bound-check and fully decode an image. Raises UploadRejected."""
    limit = cfg["LAB_MAX_IMAGE_PIXELS"]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(data))
            w, h = img.size
            if w * h > limit:
                raise UploadRejected("image_too_large", "The image dimensions are too large.")
            if min(w, h) < cfg["LAB_MIN_IMAGE_SIDE"]:
                raise UploadRejected("image_too_small", "The image is too small to read.")
            img.load()
    except UploadRejected:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise UploadRejected("image_too_large", "The image dimensions are too large.") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise UploadRejected("corrupt_file", "The image could not be read.") from exc
    return img


def _inspect_image(data: bytes, kind: str, cfg: dict) -> InspectedFile:
    img = open_image(data, cfg)
    return InspectedFile(kind, KINDS[kind], len(data), 1, img.width, img.height)


# ------------------------------------------------------------------ storage
class EncryptedFileStore:
    def __init__(self, directory: str | Path) -> None:
        self.dir = Path(directory).resolve()

    def _path(self, key: str) -> Path:
        if not isinstance(key, str) or not _STORAGE_KEY.match(key):
            raise ValueError("invalid storage key")
        path = (self.dir / key).resolve()
        if path.parent != self.dir:
            raise ValueError("invalid storage key")
        return path

    def put(self, data: bytes) -> str:
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        key = secrets.token_hex(16)
        blob = get_keyring().encrypt_bytes(data)
        fd, tmp = tempfile.mkstemp(dir=self.dir, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(blob)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self._path(key))
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return key

    def get(self, key: str) -> bytes:
        return get_keyring().decrypt_bytes(self._path(key).read_bytes())

    def delete(self, key: str | None) -> bool:
        if not key:
            return False
        path = self._path(key)
        existed = path.exists()
        path.unlink(missing_ok=True)
        return existed

    def rotate(self, key: str) -> None:
        path = self._path(key)
        path.write_bytes(get_keyring().rotate_bytes(path.read_bytes()))

    def exists(self, key: str) -> bool:
        return self._path(key).exists()
