"""
What was deleted stays deleted after a backup is restored (Phase 24, extended in audit package 6).

A backup taken before a deletion still holds the data. The random numbers of erased accounts and deleted conversations are
therefore kept in a small file outside the database, and `maintenance` deletes them again after a restore. A number says
nothing about a person. The file lies in SAFEKEEPING_DIR, or next to the stored reports when that is not set.

One entry per line: `<32 digits>` for an account, `chat:<32 digits>` or `vita:<32 digits>` for a conversation.
"""
from __future__ import annotations

import logging
import os
import re
from collections.abc import Iterable
from pathlib import Path

from flask import current_app, has_app_context
from sqlalchemy import event
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)
LEDGER_NAME = ".erased-accounts"
KINDS = ("account", "chat", "vita")


def path() -> Path | None:
    cfg = current_app.extensions["preventvital"].cfg if has_app_context() else {}
    directory = cfg.get("SAFEKEEPING_DIR") or cfg.get("LAB_STORAGE_DIR")
    return Path(directory) / LEDGER_NAME if directory else None


def _entry(kind: str, number: str) -> str:
    return number if kind == "account" else f"{kind}:{number}"


def _append(target: Path, lines: list[str]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a") as fh:
        fh.write("".join(f"{line}\n" for line in lines))        # one write: lines of two instances do not mix
        fh.flush()
        os.fsync(fh.fileno())


def record_after_commit(s: Session, kind: str, numbers: Iterable[str]) -> None:
    target, lines = path(), [_entry(kind, n) for n in numbers]
    if target is None or not lines:
        return

    def _write(_s):
        try:
            if kind == "account" and target.parent == Path(
                    current_app.extensions["preventvital"].cfg.get("LAB_STORAGE_DIR") or "/"):
                from ..core.filestore import EncryptedFileStore
                EncryptedFileStore(target.parent).ensure_initialized()
            _append(target, lines)
        except OSError:
            log.error("a deletion could not be written to the ledger of deletions")

    event.listen(s, "after_commit", _write, once=True)


def ids(kind: str) -> list[str]:
    target = path()
    if target is None or not target.exists():
        return []
    prefix = "" if kind == "account" else f"{kind}:"
    return sorted({m.group(1) for m in re.finditer(rf"^{prefix}([0-9a-f]{{32}})$", target.read_text(), re.M)})
