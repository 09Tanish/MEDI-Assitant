"""Care-plan notebook (Phase 22, UX-15): appointments, reminders and questions typed by the user, encrypted.

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "care_items",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("due_at", TS, nullable=True),
        sa.Column("record", sa.Text(), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.CheckConstraint("kind IN ('appointment','reminder','question')", name="ck_care_items_kind"),
        sa.CheckConstraint("status IN ('planned','done','cancelled')", name="ck_care_items_status"),
        sa.CheckConstraint("kind = 'question' OR due_at IS NOT NULL", name="ck_care_items_due"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_care_items_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_care_items"),
    )
    op.create_index("ix_care_items_user_id", "care_items", ["user_id"])
    op.create_index("ix_care_items_user_due", "care_items", ["user_id", "due_at"])


def downgrade() -> None:
    op.drop_index("ix_care_items_user_due", table_name="care_items")
    op.drop_index("ix_care_items_user_id", table_name="care_items")
    op.drop_table("care_items")
