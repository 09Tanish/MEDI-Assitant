"""Medical knowledge registry: documents (versioned, review state) and chunks.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-15
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("doc_key", sa.String(120), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("organization", sa.String(120), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("publication_date", sa.String(32), nullable=True),
        sa.Column("guideline_version", sa.String(64), nullable=True),
        sa.Column("license", sa.String(120), nullable=False),
        sa.Column("category", sa.String(64), nullable=True),
        sa.Column("language", sa.String(16), nullable=False),
        sa.Column("file_format", sa.String(16), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=True),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("extra", sa.JSON(), nullable=True),
        sa.Column("ingested_at", TS, nullable=False),
        sa.Column("ingested_by", sa.String(32), nullable=True),
        sa.Column("review_status", sa.String(16), nullable=False),
        sa.Column("reviewer_user_id", sa.String(32), nullable=True),
        sa.Column("reviewer_name", sa.String(200), nullable=True),
        sa.Column("reviewed_at", TS, nullable=True),
        sa.Column("review_note", sa.String(1000), nullable=True),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("flagged_chunks", sa.Integer(), nullable=False),
        sa.Column("embedding_model", sa.String(160), nullable=True),
        sa.Column("indexed_at", TS, nullable=True),
        sa.CheckConstraint("review_status IN ('pending_review','approved','rejected')",
                           name="ck_knowledge_documents_review_status"),
        sa.CheckConstraint("status IN ('active','superseded','deleted')", name="ck_knowledge_documents_status"),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_documents"),
        sa.UniqueConstraint("doc_key", "version", name="uq_knowledge_documents_doc_key_version"),
    )
    op.create_index("ix_knowledge_documents_doc_key", "knowledge_documents", ["doc_key"])
    op.create_index("ix_knowledge_documents_status_review", "knowledge_documents", ["status", "review_status"])

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("document_id", sa.String(32), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("section", sa.String(300), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("text_sha", sa.String(64), nullable=False),
        sa.Column("flags", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["document_id"], ["knowledge_documents.id"],
                                name="fk_knowledge_chunks_document_id_knowledge_documents", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_knowledge_chunks"),
    )
    op.create_index("ix_knowledge_chunks_document_id", "knowledge_chunks", ["document_id"])


def downgrade() -> None:
    op.drop_index("ix_knowledge_chunks_document_id", table_name="knowledge_chunks")
    op.drop_table("knowledge_chunks")
    op.drop_index("ix_knowledge_documents_status_review", table_name="knowledge_documents")
    op.drop_index("ix_knowledge_documents_doc_key", table_name="knowledge_documents")
    op.drop_table("knowledge_documents")
