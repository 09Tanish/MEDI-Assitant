"""
Lab report data model (PR 2).

Every table is patient-owned (`OwnedMixin`) and must be read through
`authz.owned_query` / `get_owned_or_404`. Report contents are encrypted:
the original file on disk (see files.EncryptedFileStore) and every field that
holds extracted text or values (EncryptedText / EncryptedJSON). Plain columns
hold only workflow state, counts, warning codes and timestamps.

Three separate layers are kept per observation and never overwrite each other:
  raw          what the extractor read from the report (never changed after extraction)
  user_values  the user's corrections (raw stays as printed)
  confirmed    the snapshot the user confirmed; the only layer later engines may read
Every correction also appends a LabRevision row (before/after), so history is preserved.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..core.crypto import EncryptedJSON, EncryptedText
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id

REPORT_STATUSES = ("uploaded", "processing", "review_required", "confirmed", "failed", "deleted")
OBSERVATION_STATUSES = ("pending", "confirmed", "rejected")
JOB_STATUSES = ("queued", "running", "succeeded", "failed", "cancelled")


def _in(values) -> str:
    return "status IN (" + ",".join(f"'{v}'" for v in values) + ")"


class LabReport(OwnedMixin, Base):
    __tablename__ = "lab_reports"
    __table_args__ = (
        CheckConstraint(_in(REPORT_STATUSES), name="status"),
        CheckConstraint("file_kind IN ('pdf','image')", name="file_kind"),
        Index("ix_lab_reports_user_status", "user_id", "status"),
        Index("uq_lab_reports_user_upload_key", "user_id", "upload_key_hmac", unique=True),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="uploaded")
    original_filename: Mapped[str | None] = mapped_column(EncryptedText())
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_kind: Mapped[str] = mapped_column(String(8), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    # HMAC of the file bytes (keyed), used only to warn about re-uploads of the same file.
    content_hmac: Mapped[str | None] = mapped_column(String(64))
    # Phase 21B: keyed hash of the client's Idempotency-Key header (never the key itself), so a repeated upload
    # request returns the report it already created instead of storing and processing the document twice
    upload_key_hmac: Mapped[str | None] = mapped_column(String(64))
    # Random name of the encrypted file in LAB_STORAGE_DIR; NULL once the file is deleted.
    storage_key: Mapped[str | None] = mapped_column(String(64))
    page_count: Mapped[int | None] = mapped_column(Integer)
    extractor_version: Mapped[str | None] = mapped_column(String(32))
    metadata_raw: Mapped[dict | None] = mapped_column(EncryptedJSON())        # as extracted
    metadata_user: Mapped[dict | None] = mapped_column(EncryptedJSON())       # user corrections
    metadata_confirmed: Mapped[dict | None] = mapped_column(EncryptedJSON())  # snapshot at confirmation
    warnings: Mapped[list | None] = mapped_column(JSON)                       # report-level warning codes only
    error_code: Mapped[str | None] = mapped_column(String(48))
    stats: Mapped[dict | None] = mapped_column(JSON)                          # counts only, no content
    # Phase 21: document class, image quality, recorded preprocessing transforms, page analysis (no names)
    analysis: Mapped[dict | None] = mapped_column(EncryptedJSON())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    observations: Mapped[list[LabObservation]] = relationship(
        back_populates="report", cascade="all, delete-orphan", passive_deletes=True,
        order_by="LabObservation.position")


class LabExtractionJob(OwnedMixin, Base):
    """One processing attempt. Holds status, timings, error code and counts; never report content."""
    __tablename__ = "lab_extraction_jobs"
    __table_args__ = (CheckConstraint(_in(JOB_STATUSES), name="status"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    report_id: Mapped[str] = mapped_column(String(32), ForeignKey("lab_reports.id", ondelete="CASCADE"),
                                           nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    extractor_version: Mapped[str | None] = mapped_column(String(32))
    error_code: Mapped[str | None] = mapped_column(String(48))
    stats: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    # Phase 21B asynchronous processing (labs/jobs.py). One row per attempt; a retry is a new row.
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    worker_id: Mapped[str | None] = mapped_column(String(64))
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    cancel_requested_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class LabObservation(OwnedMixin, Base):
    __tablename__ = "lab_observations"
    __table_args__ = (
        CheckConstraint(_in(OBSERVATION_STATUSES), name="status"),
        Index("ix_lab_observations_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    report_id: Mapped[str] = mapped_column(String(32), ForeignKey("lab_reports.id", ondelete="CASCADE"),
                                           nullable=False, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    raw: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)        # RawObservation
    normalized: Mapped[dict | None] = mapped_column(EncryptedJSON())          # NormalizedObservation of raw
    user_values: Mapped[dict | None] = mapped_column(EncryptedJSON())         # current user corrections
    confirmed: Mapped[dict | None] = mapped_column(EncryptedJSON())           # ConfirmedObservation
    warnings: Mapped[list | None] = mapped_column(JSON)                       # current warning codes
    confidence: Mapped[float | None] = mapped_column(Float)
    source_page: Mapped[int | None] = mapped_column(Integer)
    scorable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Phase 21: provenance (page, box in original coordinates, cells, engine, transforms), field confidence,
    # uncertain fields and the fields the user explicitly verified against the source
    evidence: Mapped[dict | None] = mapped_column(EncryptedJSON())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    report: Mapped[LabReport] = relationship(back_populates="observations")


class LabRevision(OwnedMixin, Base):
    """Append-only correction history for observations and report metadata."""
    __tablename__ = "lab_revisions"
    __table_args__ = (CheckConstraint("kind IN ('observation','metadata')", name="kind"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    report_id: Mapped[str] = mapped_column(String(32), ForeignKey("lab_reports.id", ondelete="CASCADE"),
                                           nullable=False, index=True)
    observation_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("lab_observations.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    changes: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)    # {field: {"from": x, "to": y}}
    reason: Mapped[str | None] = mapped_column(EncryptedText())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
