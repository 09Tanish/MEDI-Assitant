"""
Clinical rule registry (PR 4).

One row per rule version. The validated configuration is stored verbatim with
its checksum; governance fields are separate columns written only by the
review workflow. Rules are not patient data (no ownership, no encryption).
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, Date, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, new_id
from .immutability import protect_reviewed


class ClinicalRuleRecord(Base):
    __tablename__ = "clinical_rule_configs"
    __table_args__ = (
        CheckConstraint("status IN ('draft','approved','retired','rejected')", name="status"),
        CheckConstraint("kind IN ('critical_value','borderline')", name="kind"),
        UniqueConstraint("rule_id", "version", name="uq_clinical_rule_configs_rule_id_version"),
        Index("ix_clinical_rule_configs_test_status", "test_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    rule_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    test_id: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config: Mapped[dict] = mapped_column(JSON, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    created_by: Mapped[str | None] = mapped_column(String(32))  # user id, no FK (survives erasure)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    approver_user_id: Mapped[str | None] = mapped_column(String(32))
    approver_name: Mapped[str | None] = mapped_column(String(200))  # name and qualification as entered
    approval_date: Mapped[datetime | None] = mapped_column(UTCDateTime())
    review_note: Mapped[str | None] = mapped_column(String(1000))
    retired_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    retired_by: Mapped[str | None] = mapped_column(String(32))


protect_reviewed(ClinicalRuleRecord, "rule_id", ("rule_id", "version", "kind", "test_id", "unit", "synthetic", "config",
                                                 "checksum", "effective_date"))
