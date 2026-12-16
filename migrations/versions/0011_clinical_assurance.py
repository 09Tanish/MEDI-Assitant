"""Clinical assurance: release-gate decisions, incident reports, clinician review items and decisions (Phase 9B).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "release_gate_decisions",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("capability_id", sa.String(64), nullable=False),
        sa.Column("gate_id", sa.String(64), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("capability_fingerprint", sa.String(64), nullable=False),
        sa.Column("evidence_ref", sa.String(500), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("decided_by", sa.String(32), nullable=False),
        sa.Column("decider_name", sa.String(200), nullable=False),
        sa.Column("decider_role", sa.String(32), nullable=False),
        sa.Column("attested", sa.Boolean(), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint("decision IN ('passed','failed','revoked')", name="ck_release_gate_decisions_decision"),
        sa.PrimaryKeyConstraint("id", name="pk_release_gate_decisions"),
    )
    op.create_index("ix_release_gate_decisions_capability_id", "release_gate_decisions", ["capability_id"])
    op.create_table(
        "incident_reports",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("reporter_user_id", sa.String(32), nullable=True),
        sa.Column("capability_id", sa.String(64), nullable=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("reported_severity", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("triage", sa.Text(), nullable=True),
        sa.Column("triaged_by", sa.String(32), nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.CheckConstraint("category IN ('missed_emergency','false_emergency','incorrect_information',"
                           "'lab_extraction_error','privacy_concern','security_concern','usability','other')",
                           name="ck_incident_reports_category"),
        sa.CheckConstraint("reported_severity IN ('unsure','no_harm','potential_harm','harm_occurred')",
                           name="ck_incident_reports_reported_severity"),
        sa.CheckConstraint("status IN ('new','triaged','investigating','closed')", name="ck_incident_reports_status"),
        sa.ForeignKeyConstraint(["reporter_user_id"], ["users.id"], name="fk_incident_reports_reporter_user_id_users",
                                ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_incident_reports"),
    )
    op.create_index("ix_incident_reports_reporter_user_id", "incident_reports", ["reporter_user_id"])
    op.create_table(
        "review_items",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("item_type", sa.String(32), nullable=False),
        sa.Column("ref", sa.String(200), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("content_checksum", sa.String(64), nullable=False),
        sa.Column("required_reviewers", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_by", sa.String(32), nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint("item_type IN ('document','claim','emergency_guidance','terminology_mapping',"
                           "'clinical_rule','score','risk_model','program','illustration','evaluation_case')",
                           name="ck_review_items_item_type"),
        sa.CheckConstraint("status IN ('open','closed')", name="ck_review_items_status"),
        sa.PrimaryKeyConstraint("id", name="pk_review_items"),
        sa.UniqueConstraint("item_type", "ref", "version", name="uq_review_items_item_type"),
    )
    op.create_table(
        "review_decisions",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("item_id", sa.String(32), nullable=False),
        sa.Column("reviewer_user_id", sa.String(32), nullable=False),
        sa.Column("reviewer_name", sa.String(200), nullable=False),
        sa.Column("qualification", sa.String(200), nullable=False),
        sa.Column("decision", sa.String(24), nullable=False),
        sa.Column("comments", sa.Text(), nullable=True),
        sa.Column("coi_declared", sa.Boolean(), nullable=False),
        sa.Column("coi_details", sa.Text(), nullable=True),
        sa.Column("content_checksum", sa.String(64), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint("decision IN ('approve','reject','changes_requested')", name="ck_review_decisions_decision"),
        sa.ForeignKeyConstraint(["item_id"], ["review_items.id"], name="fk_review_decisions_item_id_review_items",
                                ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_review_decisions"),
        sa.UniqueConstraint("item_id", "reviewer_user_id", name="uq_review_decisions_item_id"),
    )
    op.create_index("ix_review_decisions_item_id", "review_decisions", ["item_id"])


def downgrade() -> None:
    op.drop_index("ix_review_decisions_item_id", table_name="review_decisions")
    op.drop_table("review_decisions")
    op.drop_table("review_items")
    op.drop_index("ix_incident_reports_reporter_user_id", table_name="incident_reports")
    op.drop_table("incident_reports")
    op.drop_index("ix_release_gate_decisions_capability_id", table_name="release_gate_decisions")
    op.drop_table("release_gate_decisions")
