"""
Knowledge registry (PR 3): the source of truth for indexed medical reference documents.

The vector store (Chroma) only holds embeddings plus a few filter fields; the
text, provenance and clinical review state live here, so the index can always
be rebuilt from this registry and a vector hit can always be traced back to a
document, version and page.

These are reference documents, not patient data: no OwnedMixin, no encryption.
They must never contain patient information.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.db import UTCDateTime, utcnow
from ..models import Base, new_id

REVIEW_STATUSES = ("pending_review", "approved", "rejected")
DOC_STATUSES = ("active", "superseded", "deleted")


class KnowledgeDocument(Base):
    """One version of a source document. `doc_key` is stable across versions."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint("review_status IN ('pending_review','approved','rejected')", name="review_status"),
        CheckConstraint("status IN ('active','superseded','deleted')", name="status"),
        UniqueConstraint("doc_key", "version", name="uq_knowledge_documents_doc_key_version"),
        Index("ix_knowledge_documents_status_review", "status", "review_status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    doc_key: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    organization: Mapped[str] = mapped_column(String(120), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500))
    publication_date: Mapped[str | None] = mapped_column(String(32))  # as published: YYYY, YYYY-MM or YYYY-MM-DD
    guideline_version: Mapped[str | None] = mapped_column(String(64))
    license: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str | None] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    file_name: Mapped[str | None] = mapped_column(String(255))
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256 of the source bytes
    extra: Mapped[dict | None] = mapped_column(JSON)  # e.g. cited sources of a summary
    ingested_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    ingested_by: Mapped[str | None] = mapped_column(String(32))  # user id, no FK (survives erasure)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending_review")
    reviewer_user_id: Mapped[str | None] = mapped_column(String(32))
    reviewer_name: Mapped[str | None] = mapped_column(String(200))  # professional identity as entered
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    review_note: Mapped[str | None] = mapped_column(String(1000))
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    flagged_chunks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    embedding_model: Mapped[str | None] = mapped_column(String(160))
    indexed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    chunks: Mapped[list[KnowledgeChunk]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True, order_by="KnowledgeChunk.seq"
    )


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    # Stable id: sha256(doc_key | version | seq | text sha)[:32]
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    page: Mapped[int | None] = mapped_column(Integer)
    section: Mapped[str | None] = mapped_column(String(300))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    text_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    flags: Mapped[list | None] = mapped_column(JSON)  # e.g. ["instruction_like"]

    document: Mapped[KnowledgeDocument] = relationship(back_populates="chunks")
