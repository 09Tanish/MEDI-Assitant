"""
Encrypted backup, verification and isolated restore for PreventVital (Phase 13).

    python tools/backup.py create  --out DIR                 # database + encrypted report files -> one bundle
    python tools/backup.py verify  BUNDLE                    # decrypt, check every checksum and the manifest
    python tools/backup.py restore BUNDLE --database-url URL --storage-dir DIR
    python tools/backup.py rehearse --out DIR                # create, restore into a throw-away copy, validate
    python tools/backup.py ledger-copy --out OTHER_DIR       # encrypted copy of the list of deletions (Phase 17)
    python tools/backup.py ledger-verify COPY

Configuration comes from the same environment variables as the application (PREVENTVITAL_DATABASE_URL or
DATABASE_URL, PREVENTVITAL_LAB_STORAGE_DIR) plus PREVENTVITAL_BACKUP_KEY: a Fernet key used ONLY for backups
(`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`). It must differ from
every PREVENTVITAL_DATA_KEYS entry, so that one leaked key does not open both the live data and its backups.

What a bundle contains
* The database: PostgreSQL via `pg_dump --format=custom` (password passed in the environment, never on the command
  line); SQLite via the online backup API. Health columns stay encrypted with the data keys inside the dump.
* The report files exactly as stored: still encrypted with the data keys. Nothing is decrypted to make a backup.
* The key file (core/keystore.py) when one is used: the data keys, wrapped. Never a readable key.
* manifest.json: migration revision, row count per table, SHA-256 of every member. No personal data.
The whole bundle is then encrypted with the backup key in 8 MiB Fernet frames (bounded memory) and a SHA-256 of the
ciphertext is written next to it (`BUNDLE.sha256`) so integrity can be checked without the key.

Restore refuses a target database that already has tables and a storage directory that already has files: it is
for recovery into a new, isolated environment, never for overwriting a database that may hold real records.
After restoring it validates the migration revision, the row counts, that every stored report file referenced by
the database exists, and, when PREVENTVITAL_DATA_KEYS is set, that the data keys decrypt every file and a sample
of encrypted columns (proving the keys were recovered too).

A restored database is locked (Phase 17): the application answers nobody except in an emergency until
`flask --app app preventvital recovery` was finished (docs/operations/DISASTER_RECOVERY_RUNBOOK.md).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sqlite3
import struct
import subprocess  # nosec B404 - fixed pg_dump/pg_restore argument lists, no shell
import sys
import tarfile
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from preventvital.privacy import ledger_copy  # noqa: E402

FORMAT = 1
MAGIC = b"PVBK1\n"
FRAME = 8 * 1024 * 1024
STORAGE_KEY_LEN = 32
ERASURE_LEDGER = ".erased-accounts"      # preventvital/privacy/ledger.LEDGER_NAME (Phase 24)
KEY_FILE = ".preventvital-keys"
# What an anonymous visitor said and did not choose to save ends within hours. A backup would keep it for years.
NOT_IN_A_BACKUP = ("chat_session_conversations", "chat_sessions")


LOCK_TABLE = "recovery_locks"             # Phase 17: never copied; every restore writes a new, closed one
STATE = "backup-state.json"               # preventvital/operations/security_monitor.BACKUP_STATE


class BackupError(RuntimeError):
    pass


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _safekeeping() -> Path | None:
    d = os.environ.get("PREVENTVITAL_SAFEKEEPING_DIR") or os.environ.get("PREVENTVITAL_LAB_STORAGE_DIR")
    return Path(d) if d else None


def _note(*names: str) -> None:
    """Write down what succeeded, so that the monitoring can report a backup that was not made or not checked."""
    d = _safekeeping()
    if d is None or not d.is_dir():
        return
    f = d / STATE
    try:
        state = json.loads(f.read_text())
    except (OSError, ValueError):
        state = {}
    state.update({n: _now() for n in names})
    fresh = d / f".{STATE}.{os.getpid()}"
    fresh.write_text(json.dumps(state, sort_keys=True))
    os.chmod(fresh, 0o600)
    fresh.replace(f)


# ----------------------------------------------------------------- separate copy of the list of deletions
def copy_ledger(directory: str, out_dir: str, key: str | None = None) -> Path:
    target = ledger_copy.copy_ledger(directory, out_dir, key, _data_keys())
    _note("ledger_copy")
    return target


# ----------------------------------------------------------------- the lock of a restored database
def _lock(url: str, details: dict) -> None:
    from preventvital.core.models import RecoveryLock
    engine = create_engine(url)
    try:
        table = RecoveryLock.__table__
        table.create(engine, checkfirst=True)
        with engine.begin() as conn:
            conn.execute(table.delete())
            conn.execute(table.insert().values(source="restore", opened_at=dt.datetime.now(dt.timezone.utc), details=details))
    finally:
        engine.dispose()


def _lock_details(url: str, details: dict) -> None:
    from preventvital.core.models import RecoveryLock
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            conn.execute(RecoveryLock.__table__.update().values(details=details))
    finally:
        engine.dispose()


# ----------------------------------------------------------------- helpers
def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _normalize(url: str) -> str:
    from preventvital.config import normalize_database_url
    return normalize_database_url(url)


def _data_keys() -> list[str]:
    """From the key file or from PREVENTVITAL_DATA_KEYS, as the application reads them."""
    from preventvital.config import data_keys
    from preventvital.core.errors import ConfigError
    try:
        return data_keys({})
    except ConfigError as exc:
        raise BackupError(str(exc)) from exc


def _chat_keys() -> list[str]:
    """The keys of a MediBot that runs alone (SEP-3). Its chats lie in the same database; PreventVital's keys do not open them."""
    from preventvital.config import listed_keys
    return listed_keys("MEDIBOT_DATA_KEYS")


def _backup_fernet(key: str | None) -> Fernet:
    from preventvital.core.keystore import secret
    key = key or secret("PREVENTVITAL_BACKUP_KEY")
    if not key:
        raise BackupError("PREVENTVITAL_BACKUP_KEY is not set")
    if key in _data_keys() + _chat_keys():
        raise BackupError("the backup key must not be one of the data keys")
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as exc:
        raise BackupError("PREVENTVITAL_BACKUP_KEY is not a valid Fernet key") from exc


def _pg_args(url: str) -> tuple[list[str], dict]:
    u = make_url(_normalize(url))
    args = ["--host", u.host or "localhost", "--port", str(u.port or 5432), "--username", u.username or "postgres",
            "--dbname", u.database or "postgres"]
    env = {**os.environ, "PGPASSWORD": u.password or "", "PGCONNECT_TIMEOUT": "10"}
    return args, env


PG_LIB = Path("/usr/lib/postgresql")   # Debian/Ubuntu layout: one directory per client major version


def _server_major(url: str) -> int:
    engine = create_engine(_normalize(url))
    try:
        with engine.connect() as conn:
            return int(conn.execute(text("SHOW server_version_num")).scalar_one()) // 10000
    except Exception as exc:  # noqa: BLE001 - reported without the URL, user name or password
        raise BackupError("cannot connect to the PostgreSQL database (check the URL, network and credentials)") \
            from exc
    finally:
        engine.dispose()


def _client_major(tool: str) -> int | None:
    out = subprocess.run([tool, "--version"], capture_output=True, timeout=30)  # nosec B603 - fixed arguments
    m = re.search(rb"(\d+)(?:\.\d+)?", out.stdout)
    return int(m.group(1)) if m else None


def _pg_tool(name: str, url: str) -> str:
    """pg_dump/pg_restore whose major version equals the server's. A newer pg_dump writes settings an older server
    rejects on restore (version 17's `transaction_timeout` on a version 16 server, found in CI); an older one
    refuses to dump a newer server. Anything but an exact major-version match is refused with a clear message."""
    major = _server_major(url)
    matching = PG_LIB / str(major) / "bin" / name
    if matching.is_file():
        return str(matching)
    found = shutil.which(name)
    if not found:
        raise BackupError(f"{name} is not installed: install postgresql-client-{major} (the server is version {major})")
    client = _client_major(found)
    if client != major:
        raise BackupError(f"{name} is version {client} but the server is version {major}: "
                          f"install postgresql-client-{major}")
    return found


def _run_pg(cmd: list[str], env: dict, what: str) -> None:
    """Run pg_dump/pg_restore; on failure raise BackupError with the tool's own error lines only (never data rows)."""
    proc = subprocess.run(cmd, env=env, capture_output=True, timeout=3600)  # nosec B603 - fixed argument list
    if proc.returncode != 0:
        lines = [ln for ln in proc.stderr.decode("utf-8", "replace").splitlines() if ": error:" in ln]
        detail = "; ".join(ln.strip()[:200] for ln in lines[:3]) or f"exit status {proc.returncode}"
        raise BackupError(f"{what} failed: {detail}")


def _row_counts(url: str) -> dict[str, int]:
    engine = create_engine(_normalize(url))
    try:
        with engine.connect() as conn:
            names = sorted(set(inspect(conn).get_table_names()) - {LOCK_TABLE})
            return {t: conn.execute(text(f'SELECT COUNT(*) FROM "{t}"')).scalar_one() for t in names}  # nosec B608
    finally:
        engine.dispose()


def _revision(url: str) -> str | None:
    from preventvital.migrate import current_revision
    return current_revision(url)


def _keys_in_database(url: str) -> set[str]:
    """Report files that are kept in the database itself (PREVENTVITAL_LAB_FILE_STORE=database)."""
    engine = create_engine(_normalize(url))
    try:
        with engine.connect() as conn:
            if "stored_files" not in inspect(conn).get_table_names():
                return set()
            return {k for (k,) in conn.execute(text("SELECT key FROM stored_files"))}
    finally:
        engine.dispose()


def _storage_keys(url: str) -> list[str]:
    engine = create_engine(_normalize(url))
    try:
        with engine.connect() as conn:
            if "lab_reports" not in inspect(conn).get_table_names():
                return []
            rows = conn.execute(text("SELECT storage_key FROM lab_reports WHERE storage_key IS NOT NULL"))
            return [k for (k,) in rows]
    finally:
        engine.dispose()


def _encrypt_file(src: Path, dst: Path, f: Fernet) -> None:
    with src.open("rb") as fin, dst.open("wb") as fout:
        fout.write(MAGIC)
        for block in iter(lambda: fin.read(FRAME), b""):
            token = f.encrypt(block)
            fout.write(struct.pack(">I", len(token)) + token)


def _decrypt_file(src: Path, dst: Path, f: Fernet) -> None:
    with src.open("rb") as fin, dst.open("wb") as fout:
        if fin.read(len(MAGIC)) != MAGIC:
            raise BackupError("not a PreventVital backup bundle")
        while True:
            head = fin.read(4)
            if not head:
                break
            if len(head) != 4:
                raise BackupError("bundle is truncated")
            (n,) = struct.unpack(">I", head)
            token = fin.read(n)
            if len(token) != n:
                raise BackupError("bundle is truncated")
            try:
                fout.write(f.decrypt(token))
            except InvalidToken as exc:
                raise BackupError("wrong backup key, or the bundle was modified") from exc


# ----------------------------------------------------------------- create
def create_backup(database_url: str, storage_dir: str | None, out_dir: str, backup_key: str | None = None) -> Path:
    fernet = _backup_fernet(backup_key)
    url = _normalize(database_url)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with tempfile.TemporaryDirectory(prefix="pvbak-") as tmp:
        work = Path(tmp)
        dialect = make_url(url).get_backend_name()
        if dialect == "sqlite":
            dump = work / "database.sqlite3"
            src = sqlite3.connect(make_url(url).database)
            dst = sqlite3.connect(dump)
            with dst:
                src.backup(dst)
            src.close()
            tables = {n for (n,) in dst.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for table in NOT_IN_A_BACKUP:
                if table in tables:
                    dst.execute(f'DELETE FROM "{table}"')  # nosec B608 - fixed names
            dst.execute(f'DROP TABLE IF EXISTS "{LOCK_TABLE}"')
            dst.commit()
            dst.execute("VACUUM")
            dst.close()
        elif dialect == "postgresql":
            dump = work / "database.pgdump"
            args, env = _pg_args(url)
            _run_pg([_pg_tool("pg_dump", url), "--format=custom", "--no-owner", "--no-privileges",
                     *(f"--exclude-table-data={t}" for t in NOT_IN_A_BACKUP), f"--exclude-table={LOCK_TABLE}*", *args,
                     "--file", str(dump)], env, "pg_dump")
        else:
            raise BackupError(f"unsupported database: {dialect}")
        files_dir = work / "files"
        files_dir.mkdir()
        file_hashes: dict[str, str] = {}
        if storage_dir and Path(storage_dir).is_dir():
            for p in sorted(Path(storage_dir).iterdir()):
                if p.is_file() and (len(p.name) == STORAGE_KEY_LEN or p.name in (".preventvital-store", ERASURE_LEDGER)):
                    shutil.copy2(p, files_dir / p.name)
                    file_hashes[p.name] = _sha256(files_dir / p.name)
        key_file = os.environ.get("PREVENTVITAL_KEY_FILE")
        if key_file:        # every key in it is wrapped; only the wrapping key or the recovery key opens it
            shutil.copy2(key_file, files_dir / KEY_FILE)
            file_hashes[KEY_FILE] = _sha256(files_dir / KEY_FILE)
        referenced = set(_storage_keys(url)) - _keys_in_database(url)
        counts = {t: 0 if t in NOT_IN_A_BACKUP else n for t, n in _row_counts(url).items()}
        manifest = {
            "format": FORMAT, "created_at": stamp, "dialect": dialect, "revision": _revision(url),
            "row_counts": counts, "database_file": dump.name, "database_sha256": _sha256(dump),
            "files": file_hashes, "referenced_files": len(referenced),
            "missing_referenced_files": len(referenced - set(file_hashes)),
            "unreferenced_files": len({k for k in file_hashes if len(k) == STORAGE_KEY_LEN} - referenced),
        }
        (work / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
        plain = work / "bundle.tar"
        with tarfile.open(plain, "w") as tar:
            for member in ("manifest.json", dump.name, "files"):
                tar.add(work / member, arcname=member)
        bundle = out / f"preventvital-backup-{stamp}.pvbak"
        _encrypt_file(plain, bundle, fernet)
        os.chmod(bundle, 0o600)
    side = bundle.with_suffix(".pvbak.sha256")
    side.write_text(f"{_sha256(bundle)}  {bundle.name}\n")
    os.chmod(side, 0o600)
    _note("backup")
    return bundle


# ----------------------------------------------------------------- verify
def _unpack(bundle: Path, fernet: Fernet, into: Path) -> dict:
    side = bundle.with_suffix(".pvbak.sha256")
    if side.exists() and side.read_text().split()[0] != _sha256(bundle):
        raise BackupError("bundle checksum does not match its .sha256 file")
    plain = into / "bundle.tar"
    _decrypt_file(bundle, plain, fernet)
    with tarfile.open(plain) as tar:
        for m in tar.getmembers():   # only regular files and directories with safe relative names
            if not (m.isfile() or m.isdir()) or m.name.startswith("/") or ".." in Path(m.name).parts:
                raise BackupError("bundle contains an unsafe member")
        tar.extractall(into, filter="data")  # nosec B202 - members validated above; data filter
    plain.unlink()
    manifest = json.loads((into / "manifest.json").read_text())
    if manifest.get("format") != FORMAT:
        raise BackupError("unsupported bundle format")
    if _sha256(into / manifest["database_file"]) != manifest["database_sha256"]:
        raise BackupError("database dump checksum mismatch")
    for name, digest in manifest["files"].items():
        p = into / "files" / name
        if not p.is_file() or _sha256(p) != digest:
            raise BackupError("report file checksum mismatch")
    return manifest


def verify_backup(bundle: str, backup_key: str | None = None) -> dict:
    fernet = _backup_fernet(backup_key)
    with tempfile.TemporaryDirectory(prefix="pvbak-verify-") as tmp:
        m = _unpack(Path(bundle), fernet, Path(tmp))
    _note("verified")
    return {"status": "ok", "revision": m["revision"], "dialect": m["dialect"], "tables": len(m["row_counts"]),
            "rows": sum(m["row_counts"].values()), "files": len(m["files"]), "created_at": m["created_at"]}


# ----------------------------------------------------------------- restore
def restore_backup(bundle: str, database_url: str, storage_dir: str, backup_key: str | None = None,
                   erasure_ledger: str | None = None) -> dict:
    """The restored database is locked (preventvital/core/recovery.py) from before its data is there, also when this
    stops half way. `flask preventvital recovery` shows and does what opens it.

    erasure_ledger: the current `.erased-accounts` file or an encrypted copy of it. What was deleted after the backup was
    made comes back with the database and is deleted again when it is in the ledger."""
    given = ledger_copy.read_ledger(erasure_ledger) if erasure_ledger else None
    ledger_ids = set(given["ledger"]) if given else set()
    fernet = _backup_fernet(backup_key)
    url = _normalize(database_url)
    target_files = Path(storage_dir)
    if target_files.exists() and any(target_files.iterdir()):
        raise BackupError("restore target storage directory is not empty")
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            if inspect(conn).get_table_names():
                raise BackupError("restore target database is not empty; restore only into a new, isolated database")
    finally:
        engine.dispose()
    with tempfile.TemporaryDirectory(prefix="pvbak-restore-") as tmp:
        work = Path(tmp)
        m = _unpack(Path(bundle), fernet, work)
        dialect = make_url(url).get_backend_name()
        if dialect != m["dialect"]:
            raise BackupError(f"bundle holds a {m['dialect']} database; target is {dialect}")
        made = dt.datetime.strptime(m["created_at"], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        lock = {"restored": False, "backup_created_at": made.isoformat(), "backup_revision": m["revision"],
                "ledger": {"complete_until": given["complete_until"], "entries": len(ledger_ids)} if given else None}
        if dialect == "sqlite":
            _lock(f"sqlite:///{work / m['database_file']}", lock)      # copied together with the data
            dst = Path(make_url(url).database)
            src = sqlite3.connect(work / m["database_file"])
            out = sqlite3.connect(dst)
            with out:
                src.backup(out)
            src.close()
            out.close()
        else:
            _lock(url, lock)                                           # first the lock, then the data
            args, env = _pg_args(url)
            _run_pg([_pg_tool("pg_restore", url), "--no-owner", "--no-privileges", "--exit-on-error",
                     *args, str(work / m["database_file"])], env, "pg_restore")
        target_files.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(target_files, 0o700)
        for name in m["files"]:
            shutil.copy2(work / "files" / name, target_files / name)
            os.chmod(target_files / name, 0o600)
        if ledger_ids:
            ledger = target_files / ERASURE_LEDGER
            old = set(ledger.read_text().split()) if ledger.exists() else set()
            ledger.write_text("".join(f"{x}\n" for x in sorted(old | ledger_ids)))
            os.chmod(ledger, 0o600)
    result = validate_restore(m, url, storage_dir)
    _lock_details(url, {**lock, "restored": result["status"] == "ok", "restore": result, "restore_ended_at": _now()})
    return result | {"locked": True} | _medibot_access(url)


def _medibot_access(url: str) -> dict:
    """SEP-4: a bundle holds no roles and no rights, so MediBot's role has none in the new database until they are given again."""
    from preventvital import data_access
    role = os.environ.get(data_access.SETTING, "").strip()
    if not role:
        return {}
    engine = create_engine(url)
    try:
        found = data_access.give(engine, role)
        return {"medibot_access": "given" if not found["more"] and not found["less"] else "not as planned"}
    except data_access.DataAccessError as exc:
        return {"medibot_access": f"not given: {exc}"}
    except SQLAlchemyError as exc:
        return {"medibot_access": f"not given: {type(exc).__name__}"}
    finally:
        engine.dispose()


def validate_restore(manifest: dict, database_url: str, storage_dir: str) -> dict:
    problems = []
    if _revision(database_url) != manifest["revision"]:
        problems.append("migration revision differs")
    counts = _row_counts(database_url)
    if counts != manifest["row_counts"]:
        problems.append("row counts differ: " + ", ".join(sorted(k for k in set(counts) | set(manifest["row_counts"])
                                                                  if counts.get(k) != manifest["row_counts"].get(k))))
    inside = _keys_in_database(database_url)
    keys = [k for k in _storage_keys(database_url) if k not in inside]
    missing = [k for k in keys if not (Path(storage_dir) / k).is_file()]
    if missing:
        problems.append(f"{len(missing)} referenced report file(s) missing")
    decrypted = None
    if _data_keys():
        decrypted = _check_data_keys(database_url, storage_dir, keys)
        if decrypted.get("failed"):
            problems.append(f"{decrypted['failed']} item(s) could not be decrypted with the data keys")
        if decrypted.get("chats_failed"):
            problems.append(f"{decrypted['chats_failed']} value(s) of MediBot's chats could not be decrypted; if MediBot runs "
                            "alone, set MEDIBOT_DATA_KEYS too")
    return {"status": "ok" if not problems else "failed", "problems": problems, "revision": manifest["revision"],
            "tables": len(counts), "rows": sum(counts.values()), "report_files": len(keys) + len(inside),
            "data_key_check": decrypted or "skipped (no data keys set)"}


def _check_data_keys(database_url: str, storage_dir: str, keys: list[str]) -> dict:
    from preventvital.core.crypto import KeyRing
    from preventvital.chatmemory.models import ENCRYPTED_COLUMNS as CHATS
    ring, chat_ring = KeyRing(_data_keys()), KeyRing(_data_keys() + [k for k in _chat_keys() if k not in _data_keys()])
    chat_tables = {m.__table__.name for m in CHATS}
    ok = failed = chats_failed = 0
    for k in keys:
        try:
            ring.decrypt_bytes((Path(storage_dir) / k).read_bytes())
            ok += 1
        except Exception:  # noqa: BLE001 - counted, never printed
            failed += 1
    engine = create_engine(_normalize(database_url))
    try:
        with engine.connect() as conn:
            for name in sorted(_keys_in_database(database_url)):
                blob = conn.execute(text("SELECT content FROM stored_files WHERE key = :k"), {"k": name}).scalar_one()
                try:
                    ring.decrypt_bytes(bytes(blob))
                    ok += 1
                except Exception:  # noqa: BLE001 - counted, never printed
                    failed += 1
    finally:
        engine.dispose()
    from preventvital.cli import rotation_targets  # every encrypted column, the same list key rotation uses
    columns = sorted({(m.__table__.name, a) for m, attrs in rotation_targets().items() for a in attrs})
    engine = create_engine(_normalize(database_url))
    try:
        with engine.connect() as conn:
            present = set(inspect(conn).get_table_names())
            for table, col in columns:
                if table not in present:
                    continue
                sql = text(f'SELECT "{col}" FROM "{table}" WHERE "{col}" IS NOT NULL LIMIT 50')  # nosec B608
                for (blob,) in conn.execute(sql):
                    try:
                        (chat_ring if table in chat_tables else ring).decrypt(blob)
                        ok += 1
                    except Exception:  # noqa: BLE001 - counted, never printed
                        chats_failed += table in chat_tables
                        failed += table not in chat_tables
    finally:
        engine.dispose()
    return {"decrypted": ok, "failed": failed, "chats_failed": chats_failed}


# ----------------------------------------------------------------- rehearsal
def rehearse(database_url: str, storage_dir: str | None, out_dir: str, backup_key: str | None = None) -> dict:
    """Create a bundle, restore it into a throw-away SQLite file or a new PostgreSQL database, validate, clean up.

    A rehearsal must prove the restored data is readable, so the data keys are required."""
    if not _data_keys():
        raise BackupError("PREVENTVITAL_KEY_FILE or PREVENTVITAL_DATA_KEYS must be set for a rehearsal: it proves restored data can be read")
    bundle = create_backup(database_url, storage_dir, out_dir, backup_key)
    verified = verify_backup(str(bundle), backup_key)
    url = _normalize(database_url)
    with tempfile.TemporaryDirectory(prefix="pvbak-rehearse-") as tmp:
        files = Path(tmp) / "files"
        if make_url(url).get_backend_name() == "sqlite":
            target = f"sqlite:///{Path(tmp) / 'restored.db'}"
            result = restore_backup(str(bundle), target, str(files), backup_key)
        else:
            name = "pv_restore_" + os.urandom(4).hex()
            admin = create_engine(url, isolation_level="AUTOCOMMIT")
            with admin.connect() as conn:
                conn.execute(text(f'CREATE DATABASE "{name}"'))
            try:
                target = make_url(url).set(database=name).render_as_string(hide_password=False)
                result = restore_backup(str(bundle), target, str(files), backup_key)
            finally:
                with admin.connect() as conn:
                    conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
                admin.dispose()
    if result["status"] == "ok":
        _note("rehearsal")
    return {"bundle": bundle.name, "verify": verified, "restore": result}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("create", "rehearse"):
        p = sub.add_parser(name)
        p.add_argument("--out", required=True)
    v = sub.add_parser("verify")
    v.add_argument("bundle")
    r = sub.add_parser("restore")
    r.add_argument("bundle")
    r.add_argument("--database-url", required=True)
    r.add_argument("--storage-dir", required=True)
    r.add_argument("--erasure-ledger", help="the current .erased-accounts file or the newest .pvledger copy")
    lc = sub.add_parser("ledger-copy", help="encrypted copy of the list of deletions, for another place than the backups")
    lc.add_argument("--out", required=True)
    lv = sub.add_parser("ledger-verify")
    lv.add_argument("copy")
    a = ap.parse_args(argv)
    db = os.environ.get("PREVENTVITAL_DATABASE_URL") or os.environ.get("DATABASE_URL")
    store = os.environ.get("PREVENTVITAL_LAB_STORAGE_DIR")
    try:
        if a.cmd in ("create", "rehearse") and not db:
            raise BackupError("set PREVENTVITAL_DATABASE_URL or DATABASE_URL")
        if a.cmd == "create":
            out = {"bundle": str(create_backup(db, store, a.out))}
        elif a.cmd == "ledger-copy":
            home = _safekeeping()
            if home is None:
                raise BackupError("set PREVENTVITAL_SAFEKEEPING_DIR or PREVENTVITAL_LAB_STORAGE_DIR")
            out = {"copy": str(copy_ledger(str(home), a.out))}
        elif a.cmd == "ledger-verify":
            found = ledger_copy.read_ledger(a.copy)
            out = {"status": "ok", "complete_until": found["complete_until"], "entries": len(found["ledger"]),
                   "seals": len(found["seals"])}
        elif a.cmd == "verify":
            out = verify_backup(a.bundle)
        elif a.cmd == "restore":
            out = restore_backup(a.bundle, a.database_url, a.storage_dir, erasure_ledger=a.erasure_ledger)
        else:
            out = rehearse(db, store, a.out)
    except (BackupError, ledger_copy.LedgerCopyError, subprocess.CalledProcessError) as exc:
        msg = str(exc) if isinstance(exc, (BackupError, ledger_copy.LedgerCopyError)) else f"{exc.cmd[0]} failed (exit {exc.returncode})"
        print(json.dumps({"status": "error", "error": msg}))
        return 1
    print(json.dumps(out, indent=2, default=str))
    return 0 if out.get("status", "ok") == "ok" and (out.get("restore") or {}).get("status", "ok") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
