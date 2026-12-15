"""Baseline: the existing MediBot chat tables, unchanged.

Databases created by MediBot before migrations existed already contain these
tables; preventvital.migrate stamps them at this revision instead of running
it, so saved conversations are kept as they are.

Revision ID: 0001
Revises:
Create Date: 2026-12-15
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("owner", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("created_at", sa.REAL(), nullable=False),
        sa.Column("updated_at", sa.REAL(), nullable=False),
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("conversation_id", sa.Text(), sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.REAL(), nullable=False),
        # Same rule as the legacy schema; named because Alembic's naming convention requires it.
        sa.CheckConstraint("role IN ('user', 'bot')", name="role"),
    )
    op.create_index("idx_conv_owner", "conversations", ["owner"])
    op.create_index("idx_msg_conv", "messages", ["conversation_id"])


def downgrade() -> None:
    op.drop_index("idx_msg_conv", table_name="messages")
    op.drop_index("idx_conv_owner", table_name="conversations")
    op.drop_table("messages")
    op.drop_table("conversations")
