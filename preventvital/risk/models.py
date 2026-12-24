"""
Health Risk Engine storage (PR 6).

risk_rule_configs       one row per rule version: the validated configuration verbatim, its checksum and
                        governance columns written only by the review workflow. Not patient data. Once a row
                        leaves draft its configuration and checksum cannot be changed through the ORM: a change
                        is a new version, and the checksum is re-verified at every use.
risk_evaluations        one row per evaluation run for one user (all applicable rules at once). The record
                        (inputs, rule snapshots, interpretation snapshots, per-rule results, critical notices)
                        is encrypted. Older rows are kept as `superseded` for reproducibility.
risk_evaluation_inputs  which confirmed observations / reports a run read. Deleting a lab report deletes
                        every run that read it; the FKs also cascade at database level.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (JSON, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from ..core.crypto import EncryptedJSON
from ..clinical.immutability import protect_reviewed
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id


class RiskRuleRecord(Base):
    __tablename__ = "risk_rule_configs"
    __table_args__ = (
        CheckConstraint("status IN ('draft','approved','retired','rejected','demo_active')", name="status"),
        UniqueConstraint("rule_id", "version", name="uq_risk_rule_configs_rule_id_version"),
        Index("ix_risk_rule_configs_category_status", "category", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    rule_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config: Mapped[dict] = mapped_column(JSON, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    created_by: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    approver_user_id: Mapped[str | None] = mapped_column(String(32))
    approver_name: Mapped[str | None] = mapped_column(String(200))
    approval_date: Mapped[datetime | None] = mapped_column(UTCDateTime())
    review_note: Mapped[str | None] = mapped_column(String(1000))
    retired_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    retired_by: Mapped[str | None] = mapped_column(String(32))


protect_reviewed(RiskRuleRecord, "rule_id", ("rule_id", "version", "category", "synthetic", "config", "checksum",
                                             "effective_date", "expiry_date"))


class RiskEvaluation(OwnedMixin, Base):
    __tablename__ = "risk_evaluations"
    __table_args__ = (
        CheckConstraint("status IN ('current','superseded')", name="status"),
        Index("ix_risk_evaluations_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="current")
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    rule_count: Mapped[int] = mapped_column(Integer, nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)  # keyed HMAC, not readable
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class RiskEvaluationInput(OwnedMixin, Base):
    __tablename__ = "risk_evaluation_inputs"
    __table_args__ = (UniqueConstraint("evaluation_id", "observation_id", name="uq_risk_evaluation_inputs_eval_obs"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    evaluation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("risk_evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_observations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
