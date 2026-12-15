"""Clinical rule registry and stored laboratory interpretations.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "clinical_rule_configs",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("rule_id", sa.String(80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("test_id", sa.String(64), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_by", sa.String(32), nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("approver_user_id", sa.String(32), nullable=True),
        sa.Column("approver_name", sa.String(200), nullable=True),
        sa.Column("approval_date", TS, nullable=True),
        sa.Column("review_note", sa.String(1000), nullable=True),
        sa.Column("retired_at", TS, nullable=True),
        sa.Column("retired_by", sa.String(32), nullable=True),
        sa.CheckConstraint(
            "status IN ('draft','approved','retired','rejected')", name="ck_clinical_rule_configs_status"
        ),
        sa.CheckConstraint("kind IN ('critical_value','borderline')", name="ck_clinical_rule_configs_kind"),
        sa.PrimaryKeyConstraint("id", name="pk_clinical_rule_configs"),
        sa.UniqueConstraint("rule_id", "version", name="uq_clinical_rule_configs_rule_id_version"),
    )
    op.create_index("ix_clinical_rule_configs_rule_id", "clinical_rule_configs", ["rule_id"])
    op.create_index("ix_clinical_rule_configs_test_status", "clinical_rule_configs", ["test_id", "status"])

    op.create_table(
        "lab_interpretations",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("observation_id", sa.String(32), nullable=False),
        sa.Column("report_id", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("engine_version", sa.String(32), nullable=False),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
        sa.Column("result_state", sa.String(32), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("calculated_at", TS, nullable=False),
        sa.CheckConstraint("status IN ('current','superseded')", name="ck_lab_interpretations_status"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_lab_interpretations_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["observation_id"],
            ["lab_observations.id"],
            name="fk_lab_interpretations_observation_id_lab_observations",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"], ["lab_reports.id"], name="fk_lab_interpretations_report_id_lab_reports", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_lab_interpretations"),
    )
    op.create_index("ix_lab_interpretations_user_id", "lab_interpretations", ["user_id"])
    op.create_index("ix_lab_interpretations_report_id", "lab_interpretations", ["report_id"])
    op.create_index("ix_lab_interpretations_observation_status", "lab_interpretations", ["observation_id", "status"])


def downgrade() -> None:
    for ix in (
        "ix_lab_interpretations_observation_status",
        "ix_lab_interpretations_report_id",
        "ix_lab_interpretations_user_id",
    ):
        op.drop_index(ix, table_name="lab_interpretations")
    op.drop_table("lab_interpretations")
    op.drop_index("ix_clinical_rule_configs_test_status", table_name="clinical_rule_configs")
    op.drop_index("ix_clinical_rule_configs_rule_id", table_name="clinical_rule_configs")
    op.drop_table("clinical_rule_configs")
