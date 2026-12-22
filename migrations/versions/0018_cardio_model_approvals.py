"""Cardiovascular model approvals (Phase 23): shared clinical-governance table for registry model approvals.

No row is created; no model is approved. Personal estimates stay unavailable.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-22
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "cardio_model_approvals",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("model_id", sa.String(80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_by", sa.String(32), nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("approver_user_id", sa.String(32), nullable=True),
        sa.Column("approver_name", sa.String(200), nullable=True),
        sa.Column("approval_date", TS, nullable=True),
        sa.Column("review_note", sa.String(1000), nullable=True),
        sa.Column("retired_at", TS, nullable=True),
        sa.Column("retired_by", sa.String(32), nullable=True),
        sa.CheckConstraint("status IN ('draft','approved','retired','rejected','demo_active')",
                           name="ck_cardio_model_approvals_status"),
        sa.PrimaryKeyConstraint("id", name="pk_cardio_model_approvals"),
        sa.UniqueConstraint("model_id", "version", name="uq_cardio_model_approvals_model_id_version"),
    )
    op.create_index("ix_cardio_model_approvals_model_id", "cardio_model_approvals", ["model_id"])


def downgrade() -> None:
    op.drop_index("ix_cardio_model_approvals_model_id", table_name="cardio_model_approvals")
    op.drop_table("cardio_model_approvals")
