"""
Encrypted copies of the list of deletions, for a place that holds no backup (Phase 17, DR-02).

The key is PREVENTVITAL_LEDGER_KEY. It must differ from the data keys and the backup key, so that nobody who can open one of
them can also read or replace the others. A copy also holds the copies of the audit seals.
"""
from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from ..core.keystore import secret
from .ledger import LEDGER_NAME, complete_until

MAGIC, FORMAT = b"PVLG1\n", 1
SEALS = "audit-seals.jsonl"          # core/audit_seal.COPIES
LINE = r"^(?:[a-z]+:)?[0-9a-f]{32}(?:@\d{1,18})?$"      # every kind, also one that is newer than this program


class LedgerCopyError(RuntimeError):
    pass


def _fernet(key: str | None, others: Iterable[str]) -> Fernet:
    key = key or secret("PREVENTVITAL_LEDGER_KEY")
    if not key:
        raise LedgerCopyError("PREVENTVITAL_LEDGER_KEY is not set")
    if key in (*others, secret("PREVENTVITAL_BACKUP_KEY")):
        raise LedgerCopyError("the key of the ledger copy must differ from the data keys and the backup key")
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as exc:
        raise LedgerCopyError("PREVENTVITAL_LEDGER_KEY is not a valid Fernet key") from exc


def copy_ledger(directory: str | Path, out_dir: str | Path, key: str | None = None, others: Iterable[str] = ()) -> Path:
    fernet, src = _fernet(key, others), Path(directory)
    ledger, seals = src / LEDGER_NAME, src / SEALS
    if not ledger.is_file():
        raise LedgerCopyError("there is no list of deletions in this directory; run maintenance first")
    at = datetime.now(timezone.utc)                 # before reading: whatever was deleted until then is in the copy
    payload = {"format": FORMAT, "complete_until": at.isoformat(timespec="seconds"),
               "ledger": re.findall(LINE, ledger.read_text(), re.M),
               "seals": seals.read_text().splitlines() if seals.is_file() else []}
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = out / f"preventvital-ledger-{at:%Y%m%dT%H%M%S%fZ}.pvledger"
    fresh = out / f".{target.name}.part"
    fd = os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(MAGIC + fernet.encrypt(json.dumps(payload).encode()))
        fh.flush()
        os.fsync(fh.fileno())
    if _open(fresh.read_bytes(), fernet) != payload:
        raise LedgerCopyError("the copy of the ledger differs from the original")
    fresh.replace(target)
    return target


def _open(raw: bytes, fernet: Fernet) -> dict:
    try:
        return json.loads(fernet.decrypt(raw[len(MAGIC):]))
    except InvalidToken as exc:
        raise LedgerCopyError("wrong ledger key, or the copy was modified") from exc


def read_ledger(path: str | Path, key: str | None = None) -> dict:
    """{"complete_until": ISO time or None, "ledger": [...], "seals": [...]} from an encrypted copy or the plain file."""
    raw = Path(path).read_bytes()
    if raw.startswith(MAGIC):
        return _open(raw, _fernet(key, ()))
    until = complete_until(Path(path))
    return {"complete_until": until.isoformat() if until else None, "seals": [],
            "ledger": re.findall(LINE, raw.decode("ascii", "replace"), re.M)}
