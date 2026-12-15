"""Lab report intelligence: reports, extraction jobs, observations, correction history.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-15
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def _owner(table: str) -> list:
    return [
        sa.Column("user_id", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=f"fk_{table}_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=f"pk_{table}"),
    ]


def upgrade() -> None:
    op.create_table(
        "lab_reports",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("original_filename", sa.Text(), nullable=True),     # encrypted
        sa.Column("content_type", sa.String(64), nullable=False),
        sa.Column("file_kind", sa.String(8), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("content_hmac", sa.String(64), nullable=True),
        sa.Column("storage_key", sa.String(64), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("extractor_version", sa.String(32), nullable=True),
        sa.Column("metadata_raw", sa.Text(), nullable=True),          # encrypted JSON
        sa.Column("metadata_user", sa.Text(), nullable=True),         # encrypted JSON
        sa.Column("metadata_confirmed", sa.Text(), nullable=True),    # encrypted JSON
        sa.Column("warnings", sa.JSON(), nullable=True),
        sa.Column("error_code", sa.String(48), nullable=True),
        sa.Column("stats", sa.JSON(), nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("processed_at", TS, nullable=True),
        sa.Column("confirmed_at", TS, nullable=True),
        sa.Column("deleted_at", TS, nullable=True),
        sa.CheckConstraint("status IN ('uploaded','processing','review_required','confirmed','failed','deleted')",
                           name="ck_lab_reports_status"),
        sa.CheckConstraint("file_kind IN ('pdf','image')", name="ck_lab_reports_file_kind"),
        *_owner("lab_reports"),
    )
    op.create_index("ix_lab_reports_user_id", "lab_reports", ["user_id"])
    op.create_index("ix_lab_reports_user_status", "lab_reports", ["user_id", "status"])

    op.create_table(
        "lab_extraction_jobs",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("report_id", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("extractor_version", sa.String(32), nullable=True),
        sa.Column("error_code", sa.String(48), nullable=True),
        sa.Column("stats", sa.JSON(), nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("started_at", TS, nullable=True),
        sa.Column("finished_at", TS, nullable=True),
        sa.CheckConstraint("status IN ('queued','running','succeeded','failed')",
                           name="ck_lab_extraction_jobs_status"),
        sa.ForeignKeyConstraint(["report_id"], ["lab_reports.id"], name="fk_lab_extraction_jobs_report_id_lab_reports",
                                ondelete="CASCADE"),
        *_owner("lab_extraction_jobs"),
    )
    op.create_index("ix_lab_extraction_jobs_report_id", "lab_extraction_jobs", ["report_id"])
    op.create_index("ix_lab_extraction_jobs_user_id", "lab_extraction_jobs", ["user_id"])

    op.create_table(
        "lab_observations",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("report_id", sa.String(32), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("raw", sa.Text(), nullable=False),                  # encrypted JSON
        sa.Column("normalized", sa.Text(), nullable=True),            # encrypted JSON
        sa.Column("user_values", sa.Text(), nullable=True),           # encrypted JSON
        sa.Column("confirmed", sa.Text(), nullable=True),             # encrypted JSON
        sa.Column("warnings", sa.JSON(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.Column("scorable", sa.Boolean(), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
        sa.Column("confirmed_at", TS, nullable=True),
        sa.CheckConstraint("status IN ('pending','confirmed','rejected')", name="ck_lab_observations_status"),
        sa.ForeignKeyConstraint(["report_id"], ["lab_reports.id"], name="fk_lab_observations_report_id_lab_reports",
                                ondelete="CASCADE"),
        *_owner("lab_observations"),
    )
    op.create_index("ix_lab_observations_report_id", "lab_observations", ["report_id"])
    op.create_index("ix_lab_observations_user_id", "lab_observations", ["user_id"])
    op.create_index("ix_lab_observations_user_status", "lab_observations", ["user_id", "status"])

    op.create_table(
        "lab_revisions",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("report_id", sa.String(32), nullable=False),
        sa.Column("observation_id", sa.String(32), nullable=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("changes", sa.Text(), nullable=False),              # encrypted JSON
        sa.Column("reason", sa.Text(), nullable=True),                # encrypted
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint("kind IN ('observation','metadata')", name="ck_lab_revisions_kind"),
        sa.ForeignKeyConstraint(["report_id"], ["lab_reports.id"], name="fk_lab_revisions_report_id_lab_reports",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["observation_id"], ["lab_observations.id"],
                                name="fk_lab_revisions_observation_id_lab_observations", ondelete="CASCADE"),
        *_owner("lab_revisions"),
    )
    op.create_index("ix_lab_revisions_report_id", "lab_revisions", ["report_id"])
    op.create_index("ix_lab_revisions_observation_id", "lab_revisions", ["observation_id"])
    op.create_index("ix_lab_revisions_user_id", "lab_revisions", ["user_id"])


def downgrade() -> None:
    for ix in ("ix_lab_revisions_user_id", "ix_lab_revisions_observation_id", "ix_lab_revisions_report_id"):
        op.drop_index(ix, table_name="lab_revisions")
    op.drop_table("lab_revisions")
    for ix in ("ix_lab_observations_user_status", "ix_lab_observations_user_id", "ix_lab_observations_report_id"):
        op.drop_index(ix, table_name="lab_observations")
    op.drop_table("lab_observations")
    for ix in ("ix_lab_extraction_jobs_user_id", "ix_lab_extraction_jobs_report_id"):
        op.drop_index(ix, table_name="lab_extraction_jobs")
    op.drop_table("lab_extraction_jobs")
    for ix in ("ix_lab_reports_user_status", "ix_lab_reports_user_id"):
        op.drop_index(ix, table_name="lab_reports")
    op.drop_table("lab_reports")
