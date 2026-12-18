"""Clinical evidence review workflow: verified reviewer credentials, assignments, item events (Phase 18B).

Adds three tables beside the Phase 9B review portal (review_items / review_decisions are unchanged):
reviewer_credentials (qualification verified by a different admin account), review_assignments, and the
append-only review_item_events history. No data is migrated; no existing row changes.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "reviewer_credentials",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("qualification", sa.String(200), nullable=False),
        sa.Column("registration_body", sa.String(200), nullable=False),
        sa.Column("verification_ref", sa.String(300), nullable=False),
        sa.Column("scope", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("verified_by", sa.String(32), nullable=False),
        sa.Column("verified_at", TS, nullable=False),
        sa.Column("expires_on", sa.String(10), nullable=True),
        sa.Column("revoked_reason", sa.String(300), nullable=True),
        sa.CheckConstraint("status IN ('verified','revoked')", name="ck_reviewer_credentials_status"),
        sa.PrimaryKeyConstraint("id", name="pk_reviewer_credentials"),
    )
    op.create_index("ix_reviewer_credentials_user_id", "reviewer_credentials", ["user_id"])
    op.create_table(
        "review_assignments",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("item_id", sa.String(32), nullable=False),
        sa.Column("reviewer_user_id", sa.String(32), nullable=False),
        sa.Column("assigned_by", sa.String(32), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["review_items.id"], name="fk_review_assignments_item_id_review_items",
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_review_assignments"),
        sa.UniqueConstraint("item_id", "reviewer_user_id", name="uq_review_assignments_item_id"),
    )
    op.create_index("ix_review_assignments_item_id", "review_assignments", ["item_id"])
    op.create_table(
        "review_item_events",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("item_id", sa.String(32), nullable=False),
        sa.Column("event", sa.String(32), nullable=False),
        sa.Column("actor_user_id", sa.String(32), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint("event IN ('assigned','unassigned','retired','closed','reopened_as_new_version')",
                           name="ck_review_item_events_event"),
        sa.ForeignKeyConstraint(["item_id"], ["review_items.id"], name="fk_review_item_events_item_id_review_items",
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_review_item_events"),
    )
    op.create_index("ix_review_item_events_item_id", "review_item_events", ["item_id"])


def downgrade() -> None:
    op.drop_index("ix_review_item_events_item_id", table_name="review_item_events")
    op.drop_table("review_item_events")
    op.drop_index("ix_review_assignments_item_id", table_name="review_assignments")
    op.drop_table("review_assignments")
    op.drop_index("ix_reviewer_credentials_user_id", table_name="reviewer_credentials")
    op.drop_table("reviewer_credentials")
