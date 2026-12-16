"""Evidence register: investigated sources, claim-level records, ingestion errors (PR 8).

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)
REVIEW = "review_status IN ('pending_review','approved','rejected')"


def upgrade() -> None:
    op.create_table(
        "knowledge_sources",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("source_id", sa.String(120), nullable=False),
        sa.Column("doc_key", sa.String(120), nullable=True),
        sa.Column("method", sa.String(32), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("organization", sa.String(200), nullable=False),
        sa.Column("authors", sa.JSON(), nullable=True),
        sa.Column("journal", sa.String(300), nullable=True),
        sa.Column("url", sa.String(500), nullable=True),
        sa.Column("doi", sa.String(200), nullable=True),
        sa.Column("pmid", sa.String(20), nullable=True),
        sa.Column("pmcid", sa.String(20), nullable=True),
        sa.Column("publication_date", sa.String(32), nullable=True),
        sa.Column("guideline_version", sa.String(64), nullable=True),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("topics", sa.JSON(), nullable=True),
        sa.Column("population", sa.JSON(), nullable=True),
        sa.Column("geography", sa.JSON(), nullable=True),
        sa.Column("country", sa.String(64), nullable=True),
        sa.Column("study_type", sa.String(120), nullable=True),
        sa.Column("evidence_grade", sa.String(120), nullable=True),
        sa.Column("clinical_applicability", sa.String(1000), nullable=True),
        sa.Column("limitations", sa.Text(), nullable=True),
        sa.Column("copyright_status", sa.String(300), nullable=True),
        sa.Column("licensing_status", sa.String(32), nullable=False),
        sa.Column("license", sa.String(300), nullable=True),
        sa.Column("blocked_reason", sa.String(1000), nullable=True),
        sa.Column("acquisition_status", sa.String(16), nullable=False),
        sa.Column("retrieval_date", sa.String(32), nullable=True),
        sa.Column("source_sha256", sa.String(64), nullable=True),
        sa.Column("corpus_sha256", sa.String(64), nullable=True),
        sa.Column("last_error", sa.String(300), nullable=True),
        sa.Column("manifest_file", sa.String(120), nullable=True),
        sa.Column("updated_at", TS, nullable=False),
        sa.CheckConstraint("licensing_status IN ('public_domain','cc_by','summary_only','metadata_only',"
                           "'blocked_licence','blocked_access')", name="ck_knowledge_sources_licensing_status"),
        sa.CheckConstraint("acquisition_status IN ('pending','acquired','metadata_only','blocked','failed')",
                           name="ck_knowledge_sources_acquisition_status"),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_sources"),
        sa.UniqueConstraint("source_id", name="uq_knowledge_sources_source_id"),
    )
    op.create_index("ix_knowledge_sources_doc_key", "knowledge_sources", ["doc_key"])
    op.create_index("ix_knowledge_sources_category_status", "knowledge_sources", ["category", "acquisition_status"])

    op.create_table(
        "knowledge_claims",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("claim_key", sa.String(120), nullable=False),
        sa.Column("source_id", sa.String(120), nullable=False),
        sa.Column("claim_type", sa.String(32), nullable=False),
        sa.Column("topic", sa.String(64), nullable=True),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("statement_sha", sa.String(64), nullable=False),
        sa.Column("location", sa.String(300), nullable=True),
        sa.Column("population", sa.JSON(), nullable=True),
        sa.Column("verified_in_source", sa.Boolean(), nullable=False),
        sa.Column("review_status", sa.String(16), nullable=False),
        sa.Column("reviewer_user_id", sa.String(32), nullable=True),
        sa.Column("reviewer_name", sa.String(200), nullable=True),
        sa.Column("reviewed_at", TS, nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint(REVIEW, name="ck_knowledge_claims_review_status"),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_claims"),
        sa.UniqueConstraint("claim_key", name="uq_knowledge_claims_claim_key"),
    )
    op.create_index("ix_knowledge_claims_source_id", "knowledge_claims", ["source_id"])

    op.create_table(
        "knowledge_ingestion_errors",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("stage", sa.String(16), nullable=False),
        sa.Column("source_id", sa.String(120), nullable=True),
        sa.Column("doc_key", sa.String(120), nullable=True),
        sa.Column("error_code", sa.String(64), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("occurred_at", TS, nullable=False),
        sa.Column("resolved_at", TS, nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_ingestion_errors"),
    )
    op.create_index("ix_knowledge_ingestion_errors_source_id", "knowledge_ingestion_errors", ["source_id"])


def downgrade() -> None:
    op.drop_index("ix_knowledge_ingestion_errors_source_id", table_name="knowledge_ingestion_errors")
    op.drop_table("knowledge_ingestion_errors")
    op.drop_index("ix_knowledge_claims_source_id", table_name="knowledge_claims")
    op.drop_table("knowledge_claims")
    op.drop_index("ix_knowledge_sources_category_status", table_name="knowledge_sources")
    op.drop_index("ix_knowledge_sources_doc_key", table_name="knowledge_sources")
    op.drop_table("knowledge_sources")
