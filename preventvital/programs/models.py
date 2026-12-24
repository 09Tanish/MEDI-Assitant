"""
Preventive program storage (PR 7).

program_configs                one row per program version (governed; not patient data)
program_prioritization_policies one row per policy version (governed; not patient data)
program_evaluations            one encrypted eligibility run per user (all programs, risk and score evidence, the
                               policy used and the selection). Older rows are kept as `superseded`.
program_evaluation_inputs      observations / reports a run read, directly or through the risk evaluation or
                               Vital Score it used. Deleting a report deletes the runs that read it.
program_enrollments            user-controlled participation. Everything about the program and the user's goals is in
                               the encrypted `record`; `program_key` is a keyed HMAC of the program id so that one
                               open enrollment per program can be enforced without storing the program id in clear.
program_activity_records       completed activities and goal check-ins (encrypted), deleted with the enrollment.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (JSON, Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from ..clinical.immutability import protect_reviewed
from ..core.crypto import EncryptedJSON
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id


class _GovernedColumns:
    version: Mapped[int] = mapped_column(Integer, nullable=False)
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


_STATUS = "status IN ('draft','approved','retired','rejected','demo_active')"


class ProgramConfigRecord(_GovernedColumns, Base):
    __tablename__ = "program_configs"
    __table_args__ = (
        CheckConstraint(_STATUS, name="status"),
        UniqueConstraint("program_id", "version", name="uq_program_configs_program_id_version"),
        Index("ix_program_configs_category_status", "category", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    program_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)


class PrioritizationPolicyRecord(_GovernedColumns, Base):
    __tablename__ = "program_prioritization_policies"
    __table_args__ = (
        CheckConstraint(_STATUS, name="status"),
        UniqueConstraint("policy_id", "version", name="uq_program_prioritization_policies_policy_id_version"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    policy_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)


_FROZEN = ("version", "synthetic", "config", "checksum", "effective_date", "expiry_date")
protect_reviewed(ProgramConfigRecord, "program_id", ("program_id", "category") + _FROZEN)
protect_reviewed(PrioritizationPolicyRecord, "policy_id", ("policy_id",) + _FROZEN)


class ProgramEvaluation(OwnedMixin, Base):
    __tablename__ = "program_evaluations"
    __table_args__ = (
        CheckConstraint("status IN ('current','superseded')", name="status"),
        Index("ix_program_evaluations_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="current")
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    program_count: Mapped[int] = mapped_column(Integer, nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)  # keyed HMAC
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class ProgramEvaluationInput(OwnedMixin, Base):
    __tablename__ = "program_evaluation_inputs"
    __table_args__ = (UniqueConstraint("evaluation_id", "observation_id",
                                       name="uq_program_evaluation_inputs_eval_obs"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    evaluation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("program_evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_observations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )


class ProgramEnrollment(OwnedMixin, Base):
    __tablename__ = "program_enrollments"
    __table_args__ = (
        CheckConstraint("status IN ('active','paused','left')", name="status"),
        CheckConstraint("basis IN ('eligible','self_selected')", name="basis"),
        CheckConstraint("evidence_status IN ('recorded','invalidated','none')", name="evidence_status"),
        CheckConstraint("(status = 'left' AND open_slot IS NULL) OR (status <> 'left' AND open_slot = 'open')",
                        name="open_slot"),
        # NULLs never collide, so this allows many left enrollments but one open one per program.
        UniqueConstraint("user_id", "program_key", "open_slot", name="uq_program_enrollments_open"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    program_key: Mapped[str] = mapped_column(String(64), nullable=False)
    open_slot: Mapped[str | None] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    basis: Mapped[str] = mapped_column(String(16), nullable=False)
    evidence_status: Mapped[str] = mapped_column(String(16), nullable=False)
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    left_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class ProgramActivityRecord(OwnedMixin, Base):
    __tablename__ = "program_activity_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    enrollment_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("program_enrollments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
