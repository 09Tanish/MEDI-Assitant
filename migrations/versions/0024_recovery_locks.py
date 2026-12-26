"""The lock of a restored database (Phase 17, DR-02).

A database with an open lock answers nobody except in an emergency. The restore tool makes this table itself, before the
data, so an older backup can already have it here.

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-26
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None

TIME = sa.DateTime(timezone=True)


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("recovery_locks"):
        return
    op.create_table(
        "recovery_locks",
        sa.Column("seq", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("opened_at", TIME, nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("released_at", TIME),
        sa.Column("released_by", sa.String(120)),
        sa.CheckConstraint("source IN ('restore','detected')", name=op.f("ck_recovery_locks_source")),
        sa.PrimaryKeyConstraint("seq", name="pk_recovery_locks"),
    )


def downgrade() -> None:
    open_locks = op.get_bind().execute(sa.text("SELECT COUNT(*) FROM recovery_locks WHERE released_at IS NULL")).scalar()
    if open_locks:      # the release before this one does not know the lock and would open the service
        raise RuntimeError("this database is locked after a restore; finish the recovery before going back")
    op.drop_table("recovery_locks")
