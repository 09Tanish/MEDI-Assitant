"""Cardiovascular model approvals (Phase 23, CR-13).

cardio_model_approvals   one row per approval request for one registry model version. It uses the shared clinical
                         governance columns and workflow (clinical.governance.Registry): drafts on import only,
                         clinician review by someone other than the submitter, synthetic rows never approved, checksum
                         re-verified at every use. Not patient data. No row exists today; no model is approved.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, Date, Integer, String, UniqueConstraint, event, inspect
from sqlalchemy.orm import Mapped, mapped_column

from ..core.db import UTCDateTime, utcnow
from ..models import Base, new_id


class CardioModelApproval(Base):
    __tablename__ = "cardio_model_approvals"
    __table_args__ = (
        CheckConstraint("status IN ('draft','approved','retired','rejected','demo_active')", name="status"),
        UniqueConstraint("model_id", "version", name="uq_cardio_model_approvals_model_id_version"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    model_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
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


_FROZEN = ("model_id", "version", "synthetic", "config", "checksum", "effective_date", "expiry_date")


@event.listens_for(CardioModelApproval, "before_update")
def _reviewed_approvals_are_immutable(_mapper, _conn, target):
    state = inspect(target)
    hist = state.attrs.status.history
    previous = hist.deleted[0] if hist.deleted else target.status
    if previous == "draft":
        return
    for name in _FROZEN:
        if state.attrs[name].history.has_changes():
            raise PermissionError(f"cardio model approval {target.model_id} v{target.version} is {previous}; "
                                  "its content cannot be modified")
