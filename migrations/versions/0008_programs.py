"""Preventive programs: configurations, prioritization policies, eligibility evaluations, enrollments, activities.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)
STATUS = "status IN ('draft','approved','retired','rejected','demo_active')"


def _governed(table: str, key: str, extra: list) -> None:
    op.create_table(
        table,
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column(key, sa.String(80), nullable=False),
        *extra,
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
        sa.CheckConstraint(STATUS, name=f"ck_{table}_status"),
        sa.PrimaryKeyConstraint("id", name=f"pk_{table}"),
        sa.UniqueConstraint(key, "version", name=f"uq_{table}_{key}_version"),
    )
    op.create_index(f"ix_{table}_{key}", table, [key])


def _user_fk(table: str):
    return sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=f"fk_{table}_user_id_users", ondelete="CASCADE")


def upgrade() -> None:
    _governed("program_configs", "program_id", [sa.Column("category", sa.String(40), nullable=False)])
    op.create_index("ix_program_configs_category_status", "program_configs", ["category", "status"])
    _governed("program_prioritization_policies", "policy_id", [])

    op.create_table(
        "program_evaluations",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("engine_version", sa.String(32), nullable=False),
        sa.Column("program_count", sa.Integer(), nullable=False),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("evaluated_at", TS, nullable=False),
        sa.CheckConstraint("status IN ('current','superseded')", name="ck_program_evaluations_status"),
        _user_fk("program_evaluations"),
        sa.PrimaryKeyConstraint("id", name="pk_program_evaluations"),
    )
    op.create_index("ix_program_evaluations_user_id", "program_evaluations", ["user_id"])
    op.create_index("ix_program_evaluations_user_status", "program_evaluations", ["user_id", "status"])

    op.create_table(
        "program_evaluation_inputs",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("evaluation_id", sa.String(32), nullable=False),
        sa.Column("observation_id", sa.String(32), nullable=False),
        sa.Column("report_id", sa.String(32), nullable=False),
        _user_fk("program_evaluation_inputs"),
        sa.ForeignKeyConstraint(["evaluation_id"], ["program_evaluations.id"],
                                name="fk_program_evaluation_inputs_evaluation_id_program_evaluations",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["observation_id"], ["lab_observations.id"],
                                name="fk_program_evaluation_inputs_observation_id_lab_observations",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["report_id"], ["lab_reports.id"],
                                name="fk_program_evaluation_inputs_report_id_lab_reports", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_program_evaluation_inputs"),
        sa.UniqueConstraint("evaluation_id", "observation_id", name="uq_program_evaluation_inputs_eval_obs"),
    )
    for col in ("user_id", "evaluation_id", "observation_id", "report_id"):
        op.create_index(f"ix_program_evaluation_inputs_{col}", "program_evaluation_inputs", [col])

    op.create_table(
        "program_enrollments",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("program_key", sa.String(64), nullable=False),
        sa.Column("open_slot", sa.String(8), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("basis", sa.String(16), nullable=False),
        sa.Column("evidence_status", sa.String(16), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("enrolled_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("left_at", TS, nullable=True),
        sa.CheckConstraint("status IN ('active','paused','left')", name="ck_program_enrollments_status"),
        sa.CheckConstraint("basis IN ('eligible','self_selected')", name="ck_program_enrollments_basis"),
        sa.CheckConstraint("evidence_status IN ('recorded','invalidated','none')",
                           name="ck_program_enrollments_evidence_status"),
        sa.CheckConstraint("(status = 'left' AND open_slot IS NULL) OR (status <> 'left' AND open_slot = 'open')",
                           name="ck_program_enrollments_open_slot"),
        _user_fk("program_enrollments"),
        sa.PrimaryKeyConstraint("id", name="pk_program_enrollments"),
        sa.UniqueConstraint("user_id", "program_key", "open_slot", name="uq_program_enrollments_open"),
    )
    op.create_index("ix_program_enrollments_user_id", "program_enrollments", ["user_id"])

    op.create_table(
        "program_activity_records",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.Column("enrollment_id", sa.String(32), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("completed_at", TS, nullable=False),
        _user_fk("program_activity_records"),
        sa.ForeignKeyConstraint(["enrollment_id"], ["program_enrollments.id"],
                                name="fk_program_activity_records_enrollment_id_program_enrollments",
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_program_activity_records"),
    )
    op.create_index("ix_program_activity_records_user_id", "program_activity_records", ["user_id"])
    op.create_index("ix_program_activity_records_enrollment_id", "program_activity_records", ["enrollment_id"])


def downgrade() -> None:
    op.drop_index("ix_program_activity_records_enrollment_id", table_name="program_activity_records")
    op.drop_index("ix_program_activity_records_user_id", table_name="program_activity_records")
    op.drop_table("program_activity_records")
    op.drop_index("ix_program_enrollments_user_id", table_name="program_enrollments")
    op.drop_table("program_enrollments")
    for col in ("report_id", "observation_id", "evaluation_id", "user_id"):
        op.drop_index(f"ix_program_evaluation_inputs_{col}", table_name="program_evaluation_inputs")
    op.drop_table("program_evaluation_inputs")
    op.drop_index("ix_program_evaluations_user_status", table_name="program_evaluations")
    op.drop_index("ix_program_evaluations_user_id", table_name="program_evaluations")
    op.drop_table("program_evaluations")
    op.drop_index("ix_program_prioritization_policies_policy_id", table_name="program_prioritization_policies")
    op.drop_table("program_prioritization_policies")
    op.drop_index("ix_program_configs_category_status", table_name="program_configs")
    op.drop_index("ix_program_configs_program_id", table_name="program_configs")
    op.drop_table("program_configs")
