"""Care-plan notebook (Phase 22, UX-15): appointments, reminders and questions the user typed. Owner-scoped.

Clear columns are only what ordering and filtering need (kind, status, due time). The title, place and notes are in the
encrypted `record`. An entry is never created by the system and never says that a check-up is needed.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.crypto import EncryptedJSON
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id

KINDS = ("appointment", "reminder", "question")
STATUSES = ("planned", "done", "cancelled")


class CareItem(OwnedMixin, Base):
    __tablename__ = "care_items"
    __table_args__ = (
        CheckConstraint("kind IN ('appointment','reminder','question')", name="kind"),
        CheckConstraint("status IN ('planned','done','cancelled')", name="status"),
        CheckConstraint("kind = 'question' OR due_at IS NOT NULL", name="due"),
        Index("ix_care_items_user_due", "user_id", "due_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="planned")
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    record: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)
