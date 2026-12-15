"""
Programmatic Alembic runner.

A database created by MediBot before migrations existed has the chat tables
but no `alembic_version` table. It is stamped at revision 0001 (the baseline,
identical schema) and then upgraded, so existing saved chats are preserved.
"""
from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from .config import normalize_database_url

ROOT = Path(__file__).resolve().parent.parent
LEGACY_TABLES = {"conversations", "messages"}
BASELINE = "0001"


def alembic_config(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["url"] = normalize_database_url(url)
    return cfg


def current_revision(url: str) -> str | None:
    engine = create_engine(normalize_database_url(url))
    try:
        with engine.connect() as conn:
            return MigrationContext.configure(conn).get_current_revision()
    finally:
        engine.dispose()


def _stamp_legacy_if_needed(url: str, cfg: Config) -> bool:
    engine = create_engine(normalize_database_url(url))
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
    if LEGACY_TABLES <= tables and "alembic_version" not in tables:
        command.stamp(cfg, BASELINE)
        return True
    return False


def upgrade(url: str, revision: str = "head") -> None:
    cfg = alembic_config(url)
    _stamp_legacy_if_needed(url, cfg)
    command.upgrade(cfg, revision)


def downgrade(url: str, revision: str) -> None:
    command.downgrade(alembic_config(url), revision)
