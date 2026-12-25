"""Invitations and participants. No name, no answer to a screening question and no address: only digests and a study number."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, new_id


class PilotInvitation(Base):
    __tablename__ = "pilot_invitations"
    __table_args__ = (UniqueConstraint("code_hash", name="uq_pilot_invitations_code_hash"),
                      UniqueConstraint("study_number", name="uq_pilot_invitations_study_number"))

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    email_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)     # keyed digest of the address
    study_number: Mapped[str] = mapped_column(String(20), nullable=False)
    created_by: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    used_by: Mapped[str | None] = mapped_column(String(32), index=True)


class PilotParticipant(Base):
    __tablename__ = "pilot_participants"
    __table_args__ = (CheckConstraint("status IN ('enrolled','withdrawn','excluded')", name="status"),
                      UniqueConstraint("user_id", name="uq_pilot_participants_user_id"))

    study_number: Mapped[str] = mapped_column(String(20), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="enrolled")
    criteria_version: Mapped[str] = mapped_column(String(40), nullable=False)
    consent_version: Mapped[str] = mapped_column(String(40), nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    ended_by: Mapped[str | None] = mapped_column(String(16))        # participant | staff | erasure
