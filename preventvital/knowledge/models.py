"""
Knowledge registry (PR 3): the source of truth for indexed medical reference documents.

The vector index (KnowledgeVector) only holds embeddings plus a few filter fields; the
text, provenance and clinical review state live here, so the index can always
be rebuilt from this registry and a vector hit can always be traced back to a
document, version and page.

These are reference documents, not patient data: no OwnedMixin, no encryption.
They must never contain patient information.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    ColumnElement,
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, new_id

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


class KnowledgeVector(Base):
    """Audit package 6: the search index, derived from the chunks (knowledge/vectorstore.py). No text, no patient data.

    No foreign key on purpose: the index can be rebuilt, and `reindex` removes rows without a chunk."""

    __tablename__ = "knowledge_vectors"
    __table_args__ = (
        Index("ix_knowledge_vectors_stamp", "space", "collection", "stamp"),
        Index("ix_knowledge_vectors_doc_key", "doc_key"),
    )

    space: Mapped[str] = mapped_column(String(80), primary_key=True)        # fingerprint of the embedding model
    collection: Mapped[str] = mapped_column(String(24), primary_key=True)
    chunk_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    doc_key: Mapped[str] = mapped_column(String(120), nullable=False)
    organization: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    stamp: Mapped[int] = mapped_column(BigInteger, nullable=False)          # time of writing in ns; shows a change
    vector: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)      # little-endian float32, normalised


# ---------------------------------------------------------------------------------------------- PR 8: evidence register
LICENSING_STATUSES = ("public_domain", "cc_by", "summary_only", "metadata_only", "blocked_licence", "blocked_access")
ACQUISITION_STATUSES = ("pending", "acquired", "metadata_only", "blocked", "failed")


class KnowledgeSource(Base):
    """One investigated source (evidence register entry): provenance, licence and acquisition state.

    Mirrors a record of knowledge/manifests/*_sources.json plus what acquisition did. It carries no approval
    fields on purpose: clinical approval applies to an exact document version (KnowledgeDocument) and is given by a
    clinician through the review workflow, never by a manifest or an import.
    """

    __tablename__ = "knowledge_sources"
    __table_args__ = (
        CheckConstraint("licensing_status IN ('public_domain','cc_by','summary_only','metadata_only',"
                        "'blocked_licence','blocked_access','reuse_permitted')", name="licensing_status"),
        CheckConstraint("acquisition_status IN ('pending','acquired','metadata_only','blocked','failed')",
                        name="acquisition_status"),
        Index("ix_knowledge_sources_category_status", "category", "acquisition_status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    doc_key: Mapped[str | None] = mapped_column(String(120), index=True)
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    organization: Mapped[str] = mapped_column(String(200), nullable=False)
    authors: Mapped[list | None] = mapped_column(JSON)
    journal: Mapped[str | None] = mapped_column(String(300))
    url: Mapped[str | None] = mapped_column(String(500))
    doi: Mapped[str | None] = mapped_column(String(200))
    pmid: Mapped[str | None] = mapped_column(String(20))
    pmcid: Mapped[str | None] = mapped_column(String(20))
    publication_date: Mapped[str | None] = mapped_column(String(32))
    guideline_version: Mapped[str | None] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    topics: Mapped[list | None] = mapped_column(JSON)
    population: Mapped[list | None] = mapped_column(JSON)
    geography: Mapped[list | None] = mapped_column(JSON)
    country: Mapped[str | None] = mapped_column(String(64))
    study_type: Mapped[str | None] = mapped_column(String(120))
    evidence_grade: Mapped[str | None] = mapped_column(String(120))  # only as reported by the source itself
    clinical_applicability: Mapped[str | None] = mapped_column(String(1000))
    limitations: Mapped[str | None] = mapped_column(Text)
    copyright_status: Mapped[str | None] = mapped_column(String(300))
    licensing_status: Mapped[str] = mapped_column(String(32), nullable=False)
    license: Mapped[str | None] = mapped_column(String(300))
    blocked_reason: Mapped[str | None] = mapped_column(String(1000))
    acquisition_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    retrieval_date: Mapped[str | None] = mapped_column(String(32))
    source_sha256: Mapped[str | None] = mapped_column(String(64))
    corpus_sha256: Mapped[str | None] = mapped_column(String(64))
    last_error: Mapped[str | None] = mapped_column(String(300))
    manifest_file: Mapped[str | None] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)


class KnowledgeClaim(Base):
    """A claim-level evidence record: one statement, where it comes from, and its own review state.

    Used for statements that need exact traceability (e.g. the adult cardiac arrest action pathway and the original
    summaries of WHO fact sheets). `verified_in_source` records an automated check that the wording or numbers appear
    in the fetched source text; it is not clinical approval.
    """

    __tablename__ = "knowledge_claims"
    __table_args__ = (
        CheckConstraint("review_status IN ('pending_review','approved','rejected')", name="review_status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    claim_key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    source_id: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    claim_type: Mapped[str] = mapped_column(String(32), nullable=False)
    topic: Mapped[str | None] = mapped_column(String(64))
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    statement_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    location: Mapped[str | None] = mapped_column(String(300))  # section heading / page in the source
    population: Mapped[list | None] = mapped_column(JSON)
    verified_in_source: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending_review")
    reviewer_user_id: Mapped[str | None] = mapped_column(String(32))
    reviewer_name: Mapped[str | None] = mapped_column(String(200))
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class KnowledgeIngestionError(Base):
    """An acquisition, import or indexing failure kept for the admin dashboard (never contains patient data)."""

    __tablename__ = "knowledge_ingestion_errors"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    stage: Mapped[str] = mapped_column(String(16), nullable=False)  # acquire | import | index
    source_id: Mapped[str | None] = mapped_column(String(120), index=True)
    doc_key: Mapped[str | None] = mapped_column(String(120))
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


#: MediBot's own 78 entries. They are registered here for their clinical review only; since F11 (owner, 2026-12-28) PreventVital
#: and VITA neither search, list nor cite them.
MEDIBOT_PREFIX = "medibot-kb/"


def own_library() -> ColumnElement[bool]:
    """Condition: a document of PreventVital's library."""
    return KnowledgeDocument.doc_key.not_like(MEDIBOT_PREFIX + "%")
