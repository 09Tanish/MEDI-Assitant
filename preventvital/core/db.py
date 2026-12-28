"""
SQLAlchemy 2 engine, per-request sessions and transaction management.

Usage inside a request:

    with transaction() as s:      # commits on success, rolls back on any exception
        s.add(obj)

All queries go through the ORM or bound parameters (never string formatting).
"""
from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

from flask import current_app, g
from sqlalchemy import DateTime, create_engine, event, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from .admission import CONNECTIONS


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC datetimes on every backend (SQLite drops tzinfo)."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetime given; use timezone-aware UTC datetimes")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


CONNECT_TIMEOUT = 5      # seconds; an answer to an emergency may wait for a lost database server only this long
POOL_RECYCLE = 1800      # a server or a firewall may drop a connection that stood idle; it is replaced before that


class Database:
    def __init__(self, url: str, statement_timeout_ms: int = 0) -> None:
        self.url = url
        kwargs: dict = {"pool_pre_ping": True}
        if make_url(url).database not in (None, "", ":memory:"):
            kwargs.update(pool_size=5, max_overflow=CONNECTIONS - 5, pool_timeout=10)       # core/admission.py keeps to it
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        else:
            args: dict = {"connect_timeout": CONNECT_TIMEOUT}
            if statement_timeout_ms:    # Phase 24: one slow or stuck query cannot hold a connection or a lock forever
                ms = int(statement_timeout_ms)
                args["options"] = (f"-c statement_timeout={ms} -c lock_timeout={ms // 3} "
                                   f"-c idle_in_transaction_session_timeout={ms * 4}")
            kwargs["connect_args"] = args
            kwargs["pool_recycle"] = POOL_RECYCLE
        self.engine: Engine = create_engine(url, **kwargs)
        if url.startswith("sqlite"):
            event.listen(self.engine, "connect", _sqlite_pragmas)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)

    def dispose(self) -> None:
        self.engine.dispose()


def _sqlite_pragmas(dbapi_conn, _record) -> None:
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON")
    cur.close()


def get_db() -> Database:
    return current_app.extensions["preventvital"].db


def get_session() -> Session:
    """One session per request (or app context), closed at teardown."""
    if "_pv_session" not in g:
        g._pv_session = get_db().session_factory()
    return g._pv_session


def close_session(_exc=None) -> None:
    s = g.pop("_pv_session", None)
    if s is not None:
        if s.in_transaction():
            s.rollback()
        s.close()


@contextmanager
def transaction():
    s = get_session()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise


@contextmanager
def independent_session(db: Database | None = None):
    """A separate short transaction, e.g. so an audit event survives a rollback."""
    s = (db or get_db()).session_factory()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


@contextmanager
def _beside(database: str | None, name: str, wait: bool):
    if not database or database == ":memory:":
        yield True
        return
    conn = sqlite3.connect(f"{database}.{name}.lock", timeout=120 if wait else 0, isolation_level=None)
    try:
        try:
            conn.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            if wait or "locked" not in str(exc):
                raise
            yield False
            return
        yield True
    finally:
        conn.close()                # gives the lock back, also when the process dies


@contextmanager
def only_one(engine: Engine, name: str, *, wait: bool = False):
    """Let one instance at a time do a piece of work. Yields False when another one is doing it and `wait` is off.

    PostgreSQL holds the lock for the connection, so it ends by itself when the instance dies. A SQLite file may serve
    PreventVital and MediBot at once (SEP-3): the lock is a small second SQLite file beside it, held the same way."""
    if engine.dialect.name != "postgresql":
        with _beside(engine.url.database, name, wait) as mine:
            yield mine
        return
    key = int.from_bytes(hashlib.sha256(b"preventvital:" + name.encode()).digest()[:8], "big", signed=True)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        if wait:
            conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": key})
        mine = wait or bool(conn.scalar(text("SELECT pg_try_advisory_lock(:k)"), {"k": key}))
        try:
            yield mine
        finally:
            if mine:
                conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})


def delete_rows(s: Session, statement) -> int:
    """Run a bulk delete. Returns how many rows it removed."""
    result: Any = s.execute(statement)
    return result.rowcount
