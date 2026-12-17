"""VITA conversations and messages, encrypted and owner-scoped (Phase 10).

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "vita_conversations",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),  # encrypted
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("expires_at", TS, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_vita_conversations_user_id_users",
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_vita_conversations"),
    )
    op.create_index("ix_vita_conversations_user_id", "vita_conversations", ["user_id"])
    op.create_index("ix_vita_conversations_user_updated", "vita_conversations", ["user_id", "updated_at"])
    op.create_table(
        "vita_messages",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("conversation_id", sa.String(32), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint("role IN ('user','assistant')", name="ck_vita_messages_role"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_vita_messages_user_id_users", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conversation_id"], ["vita_conversations.id"],
                                name="fk_vita_messages_conversation_id_vita_conversations", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_vita_messages"),
    )
    op.create_index("ix_vita_messages_user_id", "vita_messages", ["user_id"])
    op.create_index("ix_vita_messages_conversation_created", "vita_messages", ["conversation_id", "created_at"])


def downgrade() -> None:
    op.drop_table("vita_messages")
    op.drop_table("vita_conversations")
