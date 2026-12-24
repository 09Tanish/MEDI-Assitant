"""
Stored laboratory interpretations (PR 4).

One row per calculation. A new row is written whenever the confirmed input,
the approved rule set or the engine version changes; older rows are kept as
`superseded` so any past result can be reproduced and explained. The record
(inputs snapshot, range used, rule snapshots, result, evidence ids and
limitations) is encrypted. Rows cascade-delete with their observation, so
deleting a report, withdrawing consent or erasing the account removes them.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.crypto import EncryptedJSON
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id


class LabInterpretation(OwnedMixin, Base):
    __tablename__ = "lab_interpretations"
    __table_args__ = (
        CheckConstraint("status IN ('current','superseded')", name="status"),
        Index("ix_lab_interpretations_observation_status", "observation_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    observation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_observations.id", ondelete="CASCADE"), nullable=False
    )
    report_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="current")
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    # Keyed HMAC of (engine version, confirmed input, population, rule checksums): detects changed inputs
    # without storing anything readable.
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    result_state: Mapped[str] = mapped_column(String(32), nullable=False)  # one of engine.RESULT_STATES
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
