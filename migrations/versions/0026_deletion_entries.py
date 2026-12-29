"""The list of deletions is also in the database, saved together with each deletion (E06, HAZ-079).

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-28
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("deletion_entries"):
        return
    op.create_table("deletion_entries", sa.Column("id", sa.String(32), nullable=False), sa.Column("line", sa.String(80), nullable=False),
                    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                    sa.PrimaryKeyConstraint("id", name=op.f("pk_deletion_entries")))
    op.create_index(op.f("ix_deletion_entries_line"), "deletion_entries", ["line"])


def downgrade() -> None:
    # The file outside the database stays the list that the release before this one uses.
    op.drop_index(op.f("ix_deletion_entries_line"), table_name="deletion_entries")
    op.drop_table("deletion_entries")
