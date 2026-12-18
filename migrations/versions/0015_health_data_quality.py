"""Health data quality (Phase 20): duplicate/conflict review items, decisions and post-confirmation amendments.

Adds three patient-owned tables. No existing table, column or row changes; no data is migrated. Encrypted columns
are Text (Fernet tokens), like every earlier encrypted column.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def _owner(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=f"fk_{table}_user_id_users", ondelete="CASCADE")


def upgrade() -> None:
    op.create_table(
        "dq_review_items",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("created_at", TS, nullable=False),
        sa.Column("resolved_at", TS, nullable=True),
        sa.CheckConstraint("kind IN ('duplicate_upload','duplicate_candidate','conflict')",
                           name="ck_dq_review_items_kind"),
        sa.CheckConstraint("status IN ('open','resolved')", name="ck_dq_review_items_status"),
        _owner("dq_review_items"),
        sa.PrimaryKeyConstraint("id", name="pk_dq_review_items"),
        sa.UniqueConstraint("user_id", "fingerprint", name="uq_dq_review_items_fingerprint"),
    )
    op.create_index("ix_dq_review_items_user_id", "dq_review_items", ["user_id"])
    op.create_table(
        "dq_review_decisions",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("item_id", sa.String(32), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("decision", sa.String(40), nullable=False),
        sa.Column("actor_user_id", sa.String(32), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("reason", sa.Text(), nullable=True),   # encrypted
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint("decision IN ('confirmed_duplicate','distinct_measurements',"
                           "'conflict_resolved_by_correction','conflict_kept_with_exclusion','reopened')",
                           name="ck_dq_review_decisions_decision"),
        _owner("dq_review_decisions"),
        sa.ForeignKeyConstraint(["item_id"], ["dq_review_items.id"],
                                name="fk_dq_review_decisions_item_id_dq_review_items", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_dq_review_decisions"),
        sa.UniqueConstraint("item_id", "sequence", name="uq_dq_review_decisions_sequence"),
    )
    op.create_index("ix_dq_review_decisions_user_id", "dq_review_decisions", ["user_id"])
    op.create_index("ix_dq_review_decisions_item_id", "dq_review_decisions", ["item_id"])
    op.create_table(
        "lab_amendments",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("report_id", sa.String(32), nullable=False),
        sa.Column("observation_id", sa.String(32), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("actor_user_id", sa.String(32), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("reason", sa.Text(), nullable=False),  # encrypted
        sa.Column("created_at", TS, nullable=False),
        _owner("lab_amendments"),
        sa.ForeignKeyConstraint(["report_id"], ["lab_reports.id"], name="fk_lab_amendments_report_id_lab_reports",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["observation_id"], ["lab_observations.id"],
                                name="fk_lab_amendments_observation_id_lab_observations", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_lab_amendments"),
        sa.UniqueConstraint("observation_id", "sequence", name="uq_lab_amendments_sequence"),
    )
    op.create_index("ix_lab_amendments_user_id", "lab_amendments", ["user_id"])
    op.create_index("ix_lab_amendments_report_id", "lab_amendments", ["report_id"])
    op.create_index("ix_lab_amendments_observation_id", "lab_amendments", ["observation_id"])


def downgrade() -> None:
    """Schema reversal only. Downgrading DROPS the amendment and review history; restoring that data needs a backup
    taken before the downgrade (tools/backup.py) - see docs/data/DATA_CORRECTION_WORKFLOW.md."""
    for ix, table in (("ix_lab_amendments_observation_id", "lab_amendments"),
                      ("ix_lab_amendments_report_id", "lab_amendments"),
                      ("ix_lab_amendments_user_id", "lab_amendments")):
        op.drop_index(ix, table_name=table)
    op.drop_table("lab_amendments")
    op.drop_index("ix_dq_review_decisions_item_id", table_name="dq_review_decisions")
    op.drop_index("ix_dq_review_decisions_user_id", table_name="dq_review_decisions")
    op.drop_table("dq_review_decisions")
    op.drop_index("ix_dq_review_items_user_id", table_name="dq_review_items")
    op.drop_table("dq_review_items")
