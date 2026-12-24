"""
Encrypted storage of uploaded files, on a private disk or in the application database.

A file has a random 32-digit name and is stored encrypted with the data keys (core/crypto.py). `disk` needs one
persistent volume, which one instance can use at a time. `database` lets several instances share the files without
another service; the files are then part of every database backup (audit package 6, AUD-07-003).
"""
from __future__ import annotations

import os
import re
import secrets
import shutil
import tempfile
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError

from .crypto import get_keyring
from .models import StoredFile

_STORAGE_KEY = re.compile(r"^[0-9a-f]{32}$")
MARKER = ".preventvital-store"     # identifies an initialised store; its absence next to stored reports = data loss


class StorageUnavailable(RuntimeError):
    """The encrypted report store cannot accept or serve files right now (unwritable, full, missing)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:  # pragma: no cover - platforms without directory fds
        return
    try:
        os.fsync(fd)
    except OSError:  # pragma: no cover
        pass
    finally:
        os.close(fd)


class EncryptedFileStore:
    def __init__(self, directory: str | Path, min_free_bytes: int = 0) -> None:
        self.dir = Path(directory).resolve()
        self.min_free_bytes = max(int(min_free_bytes or 0), 0)

    # ---------------------------------------------------------- Phase 13: persistence and health
    def ensure_initialized(self) -> None:
        """Create the directory (0700) and its marker on first use. The marker holds a random store id."""
        self.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        marker = self.dir / MARKER
        if not marker.exists():
            fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as fh:
                fh.write(secrets.token_hex(16) + "\n")

    def adopt_existing(self) -> bool:
        """Upgrade path for stores created before Phase 13 (no marker). Adopt the directory only if it already holds
        report files; an empty directory (a new or wiped volume) is never adopted, so readiness still catches it."""
        if not self.dir.is_dir() or (self.dir / MARKER).exists() or not self.keys():
            return False
        self.ensure_initialized()
        return True

    def store_id(self) -> str | None:
        try:
            return (self.dir / MARKER).read_text().strip() or None
        except OSError:
            return None

    def free_bytes(self) -> int:
        return shutil.disk_usage(self.dir).free

    def keys(self) -> list[str]:
        """Names of stored report files (never temporary files or the marker)."""
        if not self.dir.is_dir():
            return []
        return sorted(p.name for p in self.dir.iterdir() if _STORAGE_KEY.match(p.name))

    def health(self, expected_files: int | None = None, sample_keys: list[str] | None = None) -> dict:
        """Non-sensitive status for the readiness check: no paths, names or contents are returned.

        expected_files: number of report files the database says are stored. If the database has stored files but
        the marker is missing, the directory was replaced or wiped (for example an ephemeral disk): not ready.
        sample_keys: storage keys from the database to check for existence (missing = data loss)."""
        out: dict = {"status": "ok"}
        if not self.dir.is_dir():
            if expected_files:
                return {"status": "error", "code": "storage_missing"}
            return {"status": "ok", "initialized": False}
        if self.store_id() is None and expected_files:
            return {"status": "error", "code": "storage_marker_missing"}
        mode = self.dir.stat().st_mode & 0o777
        if mode & 0o077:
            out = {"status": "error", "code": "storage_permissions_too_open"}
        if not os.access(self.dir, os.W_OK):
            return {"status": "error", "code": "storage_unwritable"}
        free = self.free_bytes()
        out["free_mib"] = free // (1024 * 1024)
        if self.min_free_bytes and free < self.min_free_bytes:
            out.update(status="error", code="storage_low_space")
        if sample_keys:
            missing = sum(1 for k in sample_keys if not self.exists(k))
            out["sampled"], out["sampled_missing"] = len(sample_keys), missing
            if missing:
                out.update(status="error", code="stored_files_missing")
        return out

    def _path(self, key: str) -> Path:
        if not isinstance(key, str) or not _STORAGE_KEY.match(key):
            raise ValueError("invalid storage key")
        path = (self.dir / key).resolve()
        if path.parent != self.dir:
            raise ValueError("invalid storage key")
        return path

    def put(self, data: bytes) -> str:
        """Encrypt and store `data`; the file is fsynced before its name is returned (Phase 13: durability).

        Raises StorageUnavailable when the directory cannot be written or free space is below the configured
        minimum, so the caller can answer with a safe "try again later" instead of a stack trace."""
        try:
            self.ensure_initialized()
        except OSError as exc:
            raise StorageUnavailable("storage_unwritable") from exc
        if self.min_free_bytes and self.free_bytes() < self.min_free_bytes + len(data) * 2:
            raise StorageUnavailable("storage_full")
        key = secrets.token_hex(16)
        try:
            self._write_atomic(self._path(key), get_keyring().encrypt_bytes(data))
        except OSError as exc:
            raise StorageUnavailable("storage_write_failed") from exc
        return key

    def get(self, key: str) -> bytes:
        return get_keyring().decrypt_bytes(self._path(key).read_bytes())

    def raw(self, key: str) -> bytes:
        """As stored: encrypted."""
        return self._path(key).read_bytes()

    def delete(self, key: str | None) -> bool:
        if not key:
            return False
        path = self._path(key)
        existed = path.exists()
        path.unlink(missing_ok=True)
        return existed

    def _write_atomic(self, target: Path, blob: bytes) -> None:
        """Write to a temporary file, fsync, then rename over `target`: a crash leaves the old or the new file whole."""
        tmp = None
        try:
            fd, tmp = tempfile.mkstemp(dir=self.dir, prefix=".tmp-")
            with os.fdopen(fd, "wb") as fh:
                fh.write(blob)
                fh.flush()
                os.fsync(fh.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, target)
            tmp = None
            _fsync_dir(self.dir)
        finally:
            if tmp:
                Path(tmp).unlink(missing_ok=True)

    def rotate(self, key: str) -> None:
        """Re-encrypt one file with the primary key (key rotation). Atomic, so an interrupted rotation never
        leaves a half-written report; rerunning the rotation finishes the rest."""
        path = self._path(key)
        self._write_atomic(path, get_keyring().rotate_bytes(path.read_bytes()))

    def exists(self, key: str) -> bool:
        return self._path(key).exists()


class DatabaseFileStore:
    """The same operations on the table `stored_files`. Every call is a transaction of its own, as a disk write is."""

    def __init__(self, db) -> None:
        self.db = db

    def ensure_initialized(self) -> None:
        """Nothing to prepare: the table is created by the migration."""

    def adopt_existing(self) -> bool:
        return False

    def keys(self) -> list[str]:
        with self.db.session_factory() as s:
            return sorted(s.scalars(select(StoredFile.key)))

    def health(self, expected_files: int | None = None, sample_keys: list[str] | None = None) -> dict:
        try:
            with self.db.session_factory() as s:
                found = s.scalar(select(func.count()).select_from(StoredFile).where(
                    StoredFile.key.in_(sample_keys or []))) or 0
        except SQLAlchemyError:
            return {"status": "error", "code": "storage_missing"}
        missing = len(set(sample_keys or [])) - found
        out: dict = {"status": "error" if missing else "ok", "sampled": len(sample_keys or []), "sampled_missing": missing}
        return {**out, "code": "stored_files_missing"} if missing else out

    @staticmethod
    def _key(key: str) -> str:
        if not isinstance(key, str) or not _STORAGE_KEY.match(key):
            raise ValueError("invalid storage key")
        return key

    def put(self, data: bytes) -> str:
        key = secrets.token_hex(16)
        try:
            with self.db.session_factory.begin() as s:
                s.add(StoredFile(key=key, content=get_keyring().encrypt_bytes(data)))
        except SQLAlchemyError as exc:
            raise StorageUnavailable("storage_write_failed") from exc
        return key

    def get(self, key: str) -> bytes:
        with self.db.session_factory() as s:
            blob = s.scalar(select(StoredFile.content).where(StoredFile.key == self._key(key)))
        if blob is None:
            raise FileNotFoundError(key)
        return get_keyring().decrypt_bytes(blob)

    def delete(self, key: str | None) -> bool:
        if not key:
            return False
        with self.db.session_factory.begin() as s:
            return bool(s.execute(delete(StoredFile).where(StoredFile.key == self._key(key))).rowcount)

    def rotate(self, key: str) -> None:
        with self.db.session_factory.begin() as s:
            row = s.scalar(select(StoredFile).where(StoredFile.key == self._key(key)).with_for_update())
            if row is not None:
                row.content = get_keyring().rotate_bytes(row.content)

    def exists(self, key: str) -> bool:
        with self.db.session_factory() as s:
            return s.scalar(select(StoredFile.key).where(StoredFile.key == self._key(key))) is not None


def open_store(cfg: dict, db) -> EncryptedFileStore | DatabaseFileStore | None:
    """The configured store, or None when reports are switched off."""
    if cfg.get("LAB_FILE_STORE") == "database":
        return DatabaseFileStore(db)
    if not cfg.get("LAB_STORAGE_DIR"):
        return None
    return EncryptedFileStore(cfg["LAB_STORAGE_DIR"], cfg.get("LAB_STORAGE_MIN_FREE_BYTES", 0))
