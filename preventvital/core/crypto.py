"""
Field-level encryption for sensitive health information.

* Keys come from the key file (core/keystore.py) or from PREVENTVITAL_DATA_KEYS (comma-separated). The FIRST key encrypts;
  every key can decrypt. To rotate: put a new key first, keep the old ones,
  run `flask --app app preventvital rotate-encryption`, then remove old keys.
* A key may be a Fernet key (urlsafe base64 of 32 bytes) or any secret of at
  least 32 characters, which is stretched to a Fernet key with HKDF-SHA256.
  (Render's `generateValue` produces the second kind.)
* Fernet = AES-128-CBC + HMAC-SHA256 with a timestamp (authenticated encryption).
* Development without keys: a random key is created in database/.data_key
  (git-ignored). Production refuses to start without PREVENTVITAL_DATA_KEYS.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import threading
import time
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from .errors import ConfigError

log = logging.getLogger(__name__)

PREFIX = "pv1:"   # ciphertext format marker, lets us change scheme later
_MIN_SECRET_LEN = 32


class EncryptionError(RuntimeError):
    pass


def to_fernet_key(material: str) -> bytes:
    material = material.strip()
    try:
        raw = base64.urlsafe_b64decode(material.encode())
        if len(raw) == 32 and len(material) == 44:
            return material.encode()
    except (ValueError, TypeError):
        pass
    if len(material) < _MIN_SECRET_LEN:
        raise EncryptionError("Each data key must be a Fernet key or a secret of at least 32 characters")
    derived = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"preventvital-data-key-v1",
                   info=b"fernet-field-encryption").derive(material.encode())
    return base64.urlsafe_b64encode(derived)


class KeyRing:
    def __init__(self, keys: list[str]) -> None:
        if not keys:
            raise EncryptionError("At least one data encryption key is required")
        fernets = [Fernet(to_fernet_key(k)) for k in keys]
        self._active, self._fernet = fernets[0], MultiFernet(fernets)

    def encrypt(self, plaintext: str) -> str:
        return PREFIX + self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, ciphertext: str) -> str:
        if not ciphertext.startswith(PREFIX):
            raise EncryptionError("Value is not PreventVital ciphertext")
        try:
            return self._fernet.decrypt(ciphertext[len(PREFIX):].encode("ascii")).decode("utf-8")
        except InvalidToken as exc:
            raise EncryptionError("Cannot decrypt value: wrong or missing key") from exc

    def is_current(self, value: str | bytes) -> bool:
        """Encrypted with the active key, so that no older key is needed for it."""
        token = value.encode() if isinstance(value, str) else value
        try:
            self._active.decrypt(token.removeprefix(PREFIX.encode()))
        except InvalidToken:
            return False
        return True

    def opens(self, value: str | bytes) -> bool:
        token = value.encode() if isinstance(value, str) else value
        try:
            self._fernet.decrypt(token.removeprefix(PREFIX.encode()))
        except InvalidToken:
            return False
        return True

    def rotate(self, ciphertext: str) -> str:
        return PREFIX + self._fernet.rotate(ciphertext[len(PREFIX):].encode("ascii")).decode("ascii")

    # Whole files (e.g. uploaded lab reports). Stored as b"pv1:" + Fernet token.
    def encrypt_bytes(self, data: bytes) -> bytes:
        return PREFIX.encode() + self._fernet.encrypt(data)

    def decrypt_bytes(self, blob: bytes) -> bytes:
        if not blob.startswith(PREFIX.encode()):
            raise EncryptionError("Value is not PreventVital ciphertext")
        try:
            return self._fernet.decrypt(blob[len(PREFIX):])
        except InvalidToken as exc:
            raise EncryptionError("Cannot decrypt file: wrong or missing key") from exc

    def rotate_bytes(self, blob: bytes) -> bytes:
        return PREFIX.encode() + self._fernet.rotate(blob[len(PREFIX):])


_lock = threading.Lock()
_active: KeyRing | None = None


def set_keyring(keyring: KeyRing) -> None:
    global _active
    with _lock:
        _active = keyring


def get_keyring() -> KeyRing:
    if _active is None:
        raise EncryptionError("Encryption keys are not configured")
    return _active


def generate_key() -> str:
    return Fernet.generate_key().decode()


def keep_first(path: Path, value: str) -> str:
    """Write a new local key, readable by the owner only. If another start was faster, its key counts: two applications that
    start at the same moment must not work with different keys (SEP-3)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(value)
        return value
    except FileExistsError:
        end = time.monotonic() + 5
        while not (kept := path.read_text().strip()) and time.monotonic() < end:
            time.sleep(.02)
        if not kept:
            raise ConfigError(f"{path} is empty: delete it if it was never used, or put the key back") from None
        return kept


def development_key(base_dir: Path) -> str:
    """Random per-installation key for local development only."""
    key_file = base_dir / "database" / ".data_key"
    if not key_file.exists():
        log.warning("Generated a local development encryption key at %s. Do not use it in production.", key_file)
    return keep_first(key_file, generate_key())


class EncryptedText(TypeDecorator):
    """A text column stored encrypted. Plaintext never reaches the database."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return get_keyring().encrypt(str(value))

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return get_keyring().decrypt(value)


class EncryptedJSON(TypeDecorator):
    """A JSON document stored encrypted (whole document, not per key)."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return get_keyring().encrypt(json.dumps(value, separators=(",", ":"), sort_keys=True))

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return json.loads(get_keyring().decrypt(value))
