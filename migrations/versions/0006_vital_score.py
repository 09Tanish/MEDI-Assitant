"""Vital Score configurations, snapshots and input links.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "scoring_configs",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("formula_id", sa.String(80), nullable=False),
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
                           name="ck_scoring_configs_status"),
        sa.PrimaryKeyConstraint("id", name="pk_scoring_configs"),
        sa.UniqueConstraint("formula_id", "version", name="uq_scoring_configs_formula_id_version"),
    )
    op.create_index("ix_scoring_configs_formula_id", "scoring_configs", ["formula_id"])
    op.create_index("ix_scoring_configs_status", "scoring_configs", ["status"])

    op.create_table(
        "vital_score_snapshots",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("score_status", sa.String(40), nullable=False),
        sa.Column("formula_id", sa.String(80), nullable=False),
        sa.Column("formula_version", sa.Integer(), nullable=False),
        sa.Column("config_checksum", sa.String(64), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("engine_version", sa.String(32), nullable=False),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("calculated_at", TS, nullable=False),
        sa.CheckConstraint("status IN ('current','superseded')", name="ck_vital_score_snapshots_status"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_vital_score_snapshots_user_id_users",
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_vital_score_snapshots"),
    )
    op.create_index("ix_vital_score_snapshots_user_id", "vital_score_snapshots", ["user_id"])
    op.create_index("ix_vital_score_snapshots_user_status", "vital_score_snapshots", ["user_id", "status"])

    op.create_table(
        "vital_score_inputs",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("snapshot_id", sa.String(32), nullable=False),
        sa.Column("observation_id", sa.String(32), nullable=False),
        sa.Column("report_id", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_vital_score_inputs_user_id_users",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["vital_score_snapshots.id"],
                                name="fk_vital_score_inputs_snapshot_id_vital_score_snapshots", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["observation_id"], ["lab_observations.id"],
                                name="fk_vital_score_inputs_observation_id_lab_observations", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["report_id"], ["lab_reports.id"],
                                name="fk_vital_score_inputs_report_id_lab_reports", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_vital_score_inputs"),
        sa.UniqueConstraint("snapshot_id", "observation_id", name="uq_vital_score_inputs_snapshot_obs"),
    )
    for col in ("user_id", "snapshot_id", "observation_id", "report_id"):
        op.create_index(f"ix_vital_score_inputs_{col}", "vital_score_inputs", [col])


def downgrade() -> None:
    for col in ("report_id", "observation_id", "snapshot_id", "user_id"):
        op.drop_index(f"ix_vital_score_inputs_{col}", table_name="vital_score_inputs")
    op.drop_table("vital_score_inputs")
    op.drop_index("ix_vital_score_snapshots_user_status", table_name="vital_score_snapshots")
    op.drop_index("ix_vital_score_snapshots_user_id", table_name="vital_score_snapshots")
    op.drop_table("vital_score_snapshots")
    op.drop_index("ix_scoring_configs_status", table_name="scoring_configs")
    op.drop_index("ix_scoring_configs_formula_id", table_name="scoring_configs")
    op.drop_table("scoring_configs")
