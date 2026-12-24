"""
Vital Score storage (PR 5).

scoring_configs        one row per formula version: the validated configuration verbatim, its
                       checksum and governance columns written only by the review workflow.
                       Not patient data (no owner, no encryption).
vital_score_snapshots  one row per calculation for one user. The full record (input snapshot,
                       configuration snapshot, domain breakdown, parameter contributions, coverage,
                       explanation) is encrypted. Older rows are kept as `superseded` so a past
                       score can be reproduced. Only non-identifying metadata is in clear columns.
vital_score_inputs     which confirmed observations / reports a snapshot used. Deleting a lab
                       report deletes every snapshot that used it (see service.on_report_deleted);
                       the FKs also cascade at database level.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..clinical.immutability import protect_reviewed
from ..core.crypto import EncryptedJSON
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id


class ScoringConfigRecord(Base):
    __tablename__ = "scoring_configs"
    __table_args__ = (
        CheckConstraint("status IN ('draft','approved','retired','rejected','demo_active')", name="status"),
        UniqueConstraint("formula_id", "version", name="uq_scoring_configs_formula_id_version"),
        Index("ix_scoring_configs_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    formula_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config: Mapped[dict] = mapped_column(JSON, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    created_by: Mapped[str | None] = mapped_column(String(32))  # user id, no FK (survives erasure)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    approver_user_id: Mapped[str | None] = mapped_column(String(32))
    approver_name: Mapped[str | None] = mapped_column(String(200))  # name and qualification as entered
    approval_date: Mapped[datetime | None] = mapped_column(UTCDateTime())
    review_note: Mapped[str | None] = mapped_column(String(1000))
    retired_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    retired_by: Mapped[str | None] = mapped_column(String(32))


protect_reviewed(ScoringConfigRecord, "formula_id", ("formula_id", "version", "synthetic", "config", "checksum",
                                                    "effective_date", "expiry_date"))


class VitalScoreSnapshot(OwnedMixin, Base):
    __tablename__ = "vital_score_snapshots"
    __table_args__ = (
        CheckConstraint("status IN ('current','superseded')", name="status"),
        Index("ix_vital_score_snapshots_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="current")
    # Result state, e.g. calculated / insufficient_data. "scoring_configuration_unavailable" is never stored.
    score_status: Mapped[str] = mapped_column(String(40), nullable=False)
    formula_id: Mapped[str] = mapped_column(String(80), nullable=False)
    formula_version: Mapped[int] = mapped_column(Integer, nullable=False)
    config_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)  # keyed HMAC, not readable
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class VitalScoreInput(OwnedMixin, Base):
    __tablename__ = "vital_score_inputs"
    __table_args__ = (UniqueConstraint("snapshot_id", "observation_id", name="uq_vital_score_inputs_snapshot_obs"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    snapshot_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("vital_score_snapshots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_observations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
