"""Data-quality tables (Phase 20, migration 0015).

All three tables are patient-owned (`OwnedMixin`; read only through owner-scoped queries) and hold no plain-text
health data: every value, reason and observation reference is in an encrypted column. Plain columns are ids,
workflow states, codes, sequence numbers and timestamps.

  dq_review_items      one possible duplicate or conflict (a group of observations), and its review state
  dq_review_decisions  append-only decisions on a review item (who, when, what, why), numbered per item
  lab_amendments       append-only corrections made AFTER a report was confirmed; each keeps the confirmed
                       snapshot before and after, so no version is lost. The raw extraction is never touched.

Rows are never updated by application code except to re-encrypt them during key rotation (and the review item's
`status`, which mirrors its latest decision). They are deleted only by report deletion, consent withdrawal and
account erasure.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..core.crypto import EncryptedJSON, EncryptedText
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id

REVIEW_KINDS = ("duplicate_upload", "duplicate_candidate", "conflict")
REVIEW_STATUSES = ("open", "resolved")
DECISIONS = ("confirmed_duplicate", "distinct_measurements", "conflict_resolved_by_correction",
             "conflict_kept_with_exclusion", "reopened")


def _in(values) -> str:
    return "IN (" + ",".join(f"'{v}'" for v in values) + ")"


class DataQualityReviewItem(OwnedMixin, Base):
    __tablename__ = "dq_review_items"
    __table_args__ = (
        CheckConstraint("kind " + _in(REVIEW_KINDS), name="kind"),
        CheckConstraint("status " + _in(REVIEW_STATUSES), name="status"),
        UniqueConstraint("user_id", "fingerprint", name="uq_dq_review_items_fingerprint"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    # Keyed HMAC of the sorted observation ids and kind: idempotent detection, reveals nothing about values.
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)   # observation ids, reason codes
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class DataQualityDecision(OwnedMixin, Base):
    __tablename__ = "dq_review_decisions"
    __table_args__ = (
        CheckConstraint("decision " + _in(DECISIONS), name="decision"),
        UniqueConstraint("item_id", "sequence", name="uq_dq_review_decisions_sequence"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    item_id: Mapped[str] = mapped_column(String(32), ForeignKey("dq_review_items.id", ondelete="CASCADE"),
                                         nullable=False, index=True)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_user_id: Mapped[str] = mapped_column(String(32), nullable=False)  # no FK: survives actor erasure
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)    # kept / excluded ids
    reason: Mapped[str | None] = mapped_column(EncryptedText())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class LabAmendment(OwnedMixin, Base):
    __tablename__ = "lab_amendments"
    __table_args__ = (UniqueConstraint("observation_id", "sequence", name="uq_lab_amendments_sequence"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    report_id: Mapped[str] = mapped_column(String(32), ForeignKey("lab_reports.id", ondelete="CASCADE"),
                                           nullable=False, index=True)
    observation_id: Mapped[str] = mapped_column(String(32), ForeignKey("lab_observations.id", ondelete="CASCADE"),
                                                nullable=False, index=True)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)       # 1, 2, ... per observation
    actor_user_id: Mapped[str] = mapped_column(String(32), nullable=False)
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)  # before, after, fields, invalidated
    reason: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


ENCRYPTED_COLUMNS = {
    DataQualityReviewItem: ("record",),
    DataQualityDecision: ("record", "reason"),
    LabAmendment: ("record", "reason"),
}
