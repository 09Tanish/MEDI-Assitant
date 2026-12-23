"""
SQLAlchemy 2 engine, per-request sessions and transaction management.

Usage inside a request:

    with transaction() as s:      # commits on success, rolls back on any exception
        s.add(obj)

All queries go through the ORM or bound parameters (never string formatting).
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone

from flask import current_app, g
from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.types import TypeDecorator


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


class Database:
    def __init__(self, url: str, statement_timeout_ms: int = 0) -> None:
        self.url = url
        kwargs: dict = {"pool_pre_ping": True}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        elif statement_timeout_ms:      # Phase 24: one slow or stuck query cannot hold a connection or a lock forever
            ms = int(statement_timeout_ms)
            kwargs["connect_args"] = {"options": f"-c statement_timeout={ms} -c lock_timeout={ms // 3} "
                                                 f"-c idle_in_transaction_session_timeout={ms * 4}"}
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
