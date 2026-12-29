"""
What was deleted stays deleted after a backup is restored (Phase 24, extended in audit package 6 and for limitation 172).

A backup taken before a deletion still holds the data. The random numbers of everything that a person deleted or withdrew
are therefore kept in a small file outside the database, and `maintenance` deletes it again after a restore. A number says
nothing about a person. The file lies in SAFEKEEPING_DIR, or next to the stored reports when that is not set.

One entry per line: `<32 digits>` for an account, `<kind>:<32 digits>` for the other KINDS. A profile has the number of its
account and can be made again, so its entry ends with the time of the deletion: `profile:<32 digits>@<microseconds>`.

Phase 17: a backup also holds old passwords, old authenticator apps and removed staff roles. A change of one of these is
written down the same way (`password`, `factor`, `role`), so that after a restore the old one does not work again.
`cancel` is the number of a request to delete an account that the person took back: a restored backup still has it waiting.
Since E06 every line is also saved in the database, in the same transaction as the deletion. A full disk or a stop at the
wrong moment therefore loses nothing: `in_step` writes what is missing in the file. The file stays the list that counts after
a restore, because a restored database knows only the lines of its backup.
`note_seen` writes beside the ledger how far it was complete at which moment; a recovery needs that.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app, has_app_context
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from ..core.models import ConsentRecord, DataDeletionRequest, DeletionEntry

log = logging.getLogger(__name__)
LEDGER_NAME = ".erased-accounts"
# In the order of deleting again: a withdrawn consent takes most of the rest with it.
KINDS = ("account", "chat", "vita", "consent", "pilot", "report", "reading", "lifestyle", "goal", "history", "family",
         "care", "enrollment", "profile", "cancel", "password", "factor", "role")
TIMED = ("profile", "password", "factor", "role")       # can be made again: only what is older than the entry goes
SECURITY = ("password", "factor", "role")
SEEN_NAME = LEDGER_NAME + ".seen"
LINE = r"(?:[a-z]+:)?[0-9a-f]{32}(?:@\d{1,18})?"          # every kind, also one that is newer than this program
Again = Callable[[Session, list[str]], int]
_again: dict[str, Again] = {}
_QUEUE = "deletions_to_record"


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


def _write(s: Session) -> None:
    for target, kind, lines in s.info.pop(_QUEUE, ()):
        try:
            if kind == "account" and target.parent == Path(
                    current_app.extensions["preventvital"].cfg.get("LAB_STORAGE_DIR") or "/"):
                from ..core.filestore import EncryptedFileStore
                EncryptedFileStore(target.parent).ensure_initialized()
            _append(target, lines)
        except OSError:
            log.error("a deletion could not be written to the ledger of deletions; maintenance will write it from the database")


def _forget(s: Session, previous) -> None:
    if previous.parent is None:                 # the whole transaction was undone, so nothing was deleted
        s.info.pop(_QUEUE, None)


def record_after_commit(s: Session, kind: str, numbers: Iterable[str]) -> None:
    if kind not in KINDS:
        raise ValueError(f"unknown kind of deletion: {kind}")
    target, lines = path(), [_entry(kind, n) for n in numbers]
    if not lines:
        return
    s.add_all(DeletionEntry(line=line) for line in lines)
    if target is None:
        return
    s.info.setdefault(_QUEUE, []).append((target, kind, lines))
    if not event.contains(s, "after_commit", _write):
        event.listen(s, "after_commit", _write)
        event.listen(s, "after_soft_rollback", _forget)


def ids(kind: str) -> list[str]:
    target = path()
    if target is None or not target.exists():
        return []
    prefix = "" if kind == "account" else f"{kind}:"
    return sorted({m.group(1) for m in re.finditer(rf"^{prefix}([0-9a-f]{{32}})$", target.read_text(), re.M)})


# ------------------------------------------------------------------------------- a record that can be made again
def at_this_moment(number: str, when: datetime) -> str:
    return f"{number}@{int(when.timestamp() * 1_000_000)}"


def role_number(user_id: str, role_name: str) -> str:
    """A role has no number of its own. This one is made from the account and the role and cannot be read backwards."""
    return hashlib.sha256(f"{user_id}:{role_name}".encode()).hexdigest()[:32]


def last_deleted(kind: str) -> dict[str, datetime]:
    """number -> time of the newest deletion. Only what is older than that may be deleted again."""
    target = path()
    out: dict[str, int] = {}
    if target is not None and target.exists():
        for m in re.finditer(rf"^{kind}:([0-9a-f]{{32}})@(\d{{1,18}})$", target.read_text(), re.M):
            out[m[1]] = max(int(m[2]), out.get(m[1], 0))
    return {n: datetime.fromtimestamp(us / 1_000_000, timezone.utc) for n, us in out.items()}


# --------------------------------------------------------------------------------------------- deleting again
def after_restore(kind: str) -> Callable[[Again], Again]:
    """Register fn(s, numbers) -> how many were there and were deleted again. The module that owns the records does it."""
    def register(fn: Again) -> Again:
        _again[kind] = fn
        return fn
    return register


def present(s: Session, column, numbers: list[str]) -> list:
    """The rows of the list that are in the database. Normally none."""
    found: list = []
    for i in range(0, len(numbers), 500):
        found += s.scalars(select(column.class_).where(column.in_(numbers[i:i + 500])))
    return found


def simple(kind: str, model) -> None:
    """A record without anything that depends on it, or whose dependents the database deletes with it."""
    @after_restore(kind)
    def _delete(s: Session, numbers: list[str]) -> int:
        rows = present(s, model.id, numbers)
        for row in rows:
            s.delete(row)
        return len(rows)


def reapply(s: Session, kinds: Iterable[str]) -> int:
    n = 0
    for kind in kinds:
        numbers = sorted(last_deleted(kind)) if kind in TIMED else ids(kind)
        if numbers:
            n += _again[kind](s, numbers)
            s.flush()
    return n


# ------------------------------------------------------------------------------------- how far the ledger is complete
def _state(text: str) -> dict:
    lines = [x for x in text.splitlines() if x]
    return {"entries": len(lines), "sha256": hashlib.sha256("\n".join(lines).encode()).hexdigest()}


def lost(s: Session) -> bool:
    """The file is gone although the database knows of deletions or withdrawals. A new, empty one would hide that."""
    target = path()
    if target is None or target.exists():
        return False
    return bool(s.scalar(select(DataDeletionRequest.id).where(DataDeletionRequest.status == "completed").limit(1))
                or s.scalar(select(ConsentRecord.id).where(ConsentRecord.status == "withdrawn").limit(1)))


def note_seen(s: Session) -> None:
    """Written by every maintenance: until this moment, every deletion is in the ledger. Also when there was none."""
    target = path()
    if target is None or lost(s):
        return
    if not target.exists():
        _append(target, [])
    seen = target.with_name(SEEN_NAME)
    fresh = seen.with_name(f"{SEEN_NAME}.{os.getpid()}")
    at = datetime.now(timezone.utc).isoformat(timespec="seconds")       # before reading: a later line is only a line more
    fresh.write_text(json.dumps({"at": at, **_state(target.read_text())}))
    os.chmod(fresh, 0o600)
    fresh.replace(seen)


def complete_until(ledger: Path) -> datetime | None:
    """The moment until which this file is known to be complete. None: unknown, or lines were removed or changed."""
    try:
        seen = json.loads(ledger.with_name(SEEN_NAME).read_text())
        lines = [x for x in ledger.read_text().splitlines() if x]
        if _state("\n".join(lines[:int(seen["entries"])]))["sha256"] != seen["sha256"]:
            return None
        return datetime.fromisoformat(seen["at"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def merge(lines: Iterable[str]) -> int:
    """Add the lines that are not there yet. Returns how many."""
    target = path()
    if target is None:
        return 0
    have = set(target.read_text().splitlines()) if target.exists() else set()
    new = sorted(set(lines) - have)
    if new:
        _append(target, new)
    return len(new)


# --------------------------------------------------------------------------------------- the copy in the database (E06)
class LedgerRebuildError(RuntimeError):
    pass


def in_step(s: Session) -> int:
    """File and database get the lines that only the other one has. Returns how many the file had missed.
    Never for a restored database, and never when the file is gone: then a person has to look (`rebuild`)."""
    target = path()
    if target is None or not target.exists():
        return 0
    known = set(s.scalars(select(DeletionEntry.line)))
    in_file = {x for x in target.read_text().splitlines() if re.fullmatch(LINE, x)}
    s.add_all(DeletionEntry(line=line) for line in sorted(in_file - known))
    return merge(known - in_file)


def _expected(s: Session) -> set[str]:
    """What the other tables say must be in the list."""
    gone = s.scalars(select(DataDeletionRequest.user_id).where(DataDeletionRequest.status == "completed"))
    withdrawn = s.scalars(select(ConsentRecord.id).where(ConsentRecord.status == "withdrawn"))
    return {_entry("account", n) for n in gone} | {_entry("consent", n) for n in withdrawn}


def rebuild(s: Session) -> int:
    """A lost file, written again from the database. Only for a database that was not put back: it cannot know what came later."""
    target = path()
    if target is None:
        raise LedgerRebuildError("no directory for the list of deletions is set")
    if target.exists():
        raise LedgerRebuildError("the list of deletions is there; maintenance keeps it complete")
    known = set(s.scalars(select(DeletionEntry.line)))
    if missing := len(_expected(s) - known):
        raise LedgerRebuildError(f"the database does not know the whole list: {missing} entries are missing. Use the newest encrypted copy")
    _append(target, sorted(known))
    return len(known)
