"""
Personal health data storage (PR 9). Every table is owner-scoped (`OwnedMixin`) and every value is encrypted.

health_observations           one vital-sign measurement (blood pressure is one row with two components). Clear
                              columns are only what ordering, filtering and provenance need: kind, source kind,
                              confirmation status, current/superseded, measured_at. Values, units, method,
                              context, device and notes are in the encrypted `record`. Corrections never overwrite:
                              a correction is a new row that `supersedes_id` the old one, which becomes `superseded`.
health_provenance_events      what happened to an observation, by whom and through which channel (created, imported,
                              confirmed, corrected); encrypted details. Deleted with the observation.
health_calculations           deterministic derived values (BMI) with formula version, inputs, units, timestamp and
                              limitations in the encrypted record. Deleted when any input is deleted or superseded.
health_calculation_inputs     which observations a calculation read.
health_lifestyle_records      one questionnaire answer set for one lifestyle domain (encrypted answers).
health_history_entries        user-reported medical history (conditions, medicines, cardiac events, allergies) or an
                              explicit "none to report" for a category.
health_family_history         user-reported family history entries (relationship category only, never names) and the
                              user's answer to the premature-heart-disease question.
health_goals / health_goal_checkins   user-defined goals and manual check-ins.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.crypto import EncryptedJSON
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id

_SOURCE = "source_kind IN ('self_reported','device_imported','clinician_recorded')"


class HealthObservation(OwnedMixin, Base):
    __tablename__ = "health_observations"
    __table_args__ = (
        CheckConstraint(_SOURCE, name="source_kind"),
        CheckConstraint("confirmation IN ('user_confirmed','pending_confirmation')", name="confirmation"),
        CheckConstraint("status IN ('current','superseded')", name="status"),
        Index("ix_health_observations_user_kind_time", "user_id", "kind", "measured_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    source_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    confirmation: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="current")
    measured_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    supersedes_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("health_observations.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(32))  # user id; no FK so it survives erasure of the actor


class HealthProvenanceEvent(OwnedMixin, Base):
    __tablename__ = "health_provenance_events"
    __table_args__ = (
        CheckConstraint("action IN ('created','imported','confirmed','corrected','superseded')", name="action"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    observation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("health_observations.id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_user_id: Mapped[str | None] = mapped_column(String(32))
    channel: Mapped[str] = mapped_column(String(24), nullable=False)
    details: Mapped[dict | None] = mapped_column(EncryptedJSON())
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class HealthCalculation(OwnedMixin, Base):
    __tablename__ = "health_calculations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    formula_version: Mapped[str] = mapped_column(String(40), nullable=False)
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class HealthCalculationInput(OwnedMixin, Base):
    __tablename__ = "health_calculation_inputs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    calculation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("health_calculations.id", ondelete="CASCADE"), nullable=False, index=True)
    observation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("health_observations.id", ondelete="CASCADE"), nullable=False, index=True)


class HealthLifestyleRecord(OwnedMixin, Base):
    __tablename__ = "health_lifestyle_records"
    __table_args__ = (Index("ix_health_lifestyle_records_user_domain", "user_id", "domain"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    domain: Mapped[str] = mapped_column(String(32), nullable=False)
    recorded_for: Mapped[date] = mapped_column(Date, nullable=False)
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class HealthHistoryEntry(OwnedMixin, Base):
    __tablename__ = "health_history_entries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class HealthFamilyHistory(OwnedMixin, Base):
    __tablename__ = "health_family_history"
    __table_args__ = (CheckConstraint("entry_type IN ('relative_condition','premature_cvd_answer')",
                                      name="entry_type"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    entry_type: Mapped[str] = mapped_column(String(24), nullable=False)
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class HealthGoal(OwnedMixin, Base):
    __tablename__ = "health_goals"
    __table_args__ = (CheckConstraint("status IN ('active','completed','stopped')", name="status"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class HealthGoalCheckin(OwnedMixin, Base):
    __tablename__ = "health_goal_checkins"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    goal_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("health_goals.id", ondelete="CASCADE"), nullable=False, index=True)
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


ENCRYPTED_COLUMNS = {
    HealthObservation: ("record",), HealthProvenanceEvent: ("details",), HealthCalculation: ("record",),
    HealthLifestyleRecord: ("record",), HealthHistoryEntry: ("record",), HealthFamilyHistory: ("record",),
    HealthGoal: ("record",), HealthGoalCheckin: ("record",),
}
