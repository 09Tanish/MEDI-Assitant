"""Health risk rules, risk evaluations and their input links.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "risk_rule_configs",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("rule_id", sa.String(80), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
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
                           name="ck_risk_rule_configs_status"),
        sa.PrimaryKeyConstraint("id", name="pk_risk_rule_configs"),
        sa.UniqueConstraint("rule_id", "version", name="uq_risk_rule_configs_rule_id_version"),
    )
    op.create_index("ix_risk_rule_configs_rule_id", "risk_rule_configs", ["rule_id"])
    op.create_index("ix_risk_rule_configs_category_status", "risk_rule_configs", ["category", "status"])

    op.create_table(
        "risk_evaluations",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("engine_version", sa.String(32), nullable=False),
        sa.Column("rule_count", sa.Integer(), nullable=False),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("evaluated_at", TS, nullable=False),
        sa.CheckConstraint("status IN ('current','superseded')", name="ck_risk_evaluations_status"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_risk_evaluations_user_id_users",
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_risk_evaluations"),
    )
    op.create_index("ix_risk_evaluations_user_id", "risk_evaluations", ["user_id"])
    op.create_index("ix_risk_evaluations_user_status", "risk_evaluations", ["user_id", "status"])

    op.create_table(
        "risk_evaluation_inputs",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("evaluation_id", sa.String(32), nullable=False),
        sa.Column("observation_id", sa.String(32), nullable=False),
        sa.Column("report_id", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_risk_evaluation_inputs_user_id_users",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evaluation_id"], ["risk_evaluations.id"],
                                name="fk_risk_evaluation_inputs_evaluation_id_risk_evaluations", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["observation_id"], ["lab_observations.id"],
                                name="fk_risk_evaluation_inputs_observation_id_lab_observations", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["report_id"], ["lab_reports.id"],
                                name="fk_risk_evaluation_inputs_report_id_lab_reports", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_risk_evaluation_inputs"),
        sa.UniqueConstraint("evaluation_id", "observation_id", name="uq_risk_evaluation_inputs_eval_obs"),
    )
    for col in ("user_id", "evaluation_id", "observation_id", "report_id"):
        op.create_index(f"ix_risk_evaluation_inputs_{col}", "risk_evaluation_inputs", [col])


def downgrade() -> None:
    for col in ("report_id", "observation_id", "evaluation_id", "user_id"):
        op.drop_index(f"ix_risk_evaluation_inputs_{col}", table_name="risk_evaluation_inputs")
    op.drop_table("risk_evaluation_inputs")
    op.drop_index("ix_risk_evaluations_user_status", table_name="risk_evaluations")
    op.drop_index("ix_risk_evaluations_user_id", table_name="risk_evaluations")
    op.drop_table("risk_evaluations")
    op.drop_index("ix_risk_rule_configs_category_status", table_name="risk_rule_configs")
    op.drop_index("ix_risk_rule_configs_rule_id", table_name="risk_rule_configs")
    op.drop_table("risk_rule_configs")
