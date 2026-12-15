"""Alembic environment. The connection or URL is supplied by preventvital.migrate,
or read from PREVENTVITAL_DATABASE_URL / DATABASE_URL for plain `alembic` use."""
from __future__ import annotations

import os

from alembic import context
from sqlalchemy import create_engine

from preventvital.config import normalize_database_url
from preventvital.models import Base

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    url = (config.attributes.get("url") or os.environ.get("PREVENTVITAL_DATABASE_URL")
           or os.environ.get("DATABASE_URL"))
    if not url:
        raise RuntimeError("Set DATABASE_URL (or PREVENTVITAL_DATABASE_URL) to run migrations")
    return normalize_database_url(url)


def _configure(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata,
                      render_as_batch=connection.dialect.name == "sqlite", compare_type=True)


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _configure(connection)
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = create_engine(_url())
    with engine.connect() as conn:
        _configure(conn)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
