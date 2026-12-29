"""
PreventVital foundation data model.

Account, consent, audit and deletion structures live here, below every feature package. Each feature keeps its own
tables in its models.py; preventvital/models.py lists them all. Patient-owned tables must use `OwnedMixin` so that
every query can be filtered by owner (see preventvital/core/authz.py).

Any change here needs an Alembic migration; tests/foundation/test_migrations.py
fails if the models and migrations drift apart.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (JSON, BigInteger, CheckConstraint, ForeignKey, Index, Integer, LargeBinary, MetaData,
                        String, event)
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column, relationship

from .crypto import EncryptedJSON, EncryptedText
from .db import UTCDateTime, utcnow

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

ROLE_PATIENT = "patient"
ROLE_CLINICIAN = "clinician"
ROLE_ADMIN = "admin"
ALL_ROLES = (ROLE_PATIENT, ROLE_CLINICIAN, ROLE_ADMIN)
PUBLIC_REGISTRATION_ROLE = ROLE_PATIENT


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class OwnedMixin:
    """Marks a patient-owned resource. Always load these with authz.owned_query()."""

    @declared_attr
    def user_id(cls) -> Mapped[str]:  # noqa: N805
        return mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("status IN ('active','disabled','deleted')", name="status"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    # NULL once the account is erased, so the address can register again.
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    password_changed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    roles: Mapped[list[Role]] = relationship(secondary="user_roles", lazy="selectin")

    @property
    def role_names(self) -> set[str]:
        return {r.name for r in self.roles}


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False, default="")


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[int] = mapped_column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    granted_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    granted_by: Mapped[str | None] = mapped_column(String(32))  # user id; no FK so it survives erasure


class AuthSession(OwnedMixin, Base):
    """Server-side login session. The browser only holds a random token; we store its SHA-256."""
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    user_agent: Mapped[str | None] = mapped_column(String(200))
    # When the second factor was last given in this session. NULL: password only (core/authz.py closes it for staff).
    second_factor_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class StoredFile(Base):
    """An uploaded report when several instances share their files (core/filestore.py). Encrypted with the data keys."""
    __tablename__ = "stored_files"

    key: Mapped[str] = mapped_column(String(32), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, default=utcnow)


class RateLimit(Base):
    """One counter per limited key, shared by every process (core/ratelimit.py). The key (an e-mail address, a network
    address or an account id) is stored only as a keyed digest."""
    __tablename__ = "rate_limits"

    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    started_ms: Mapped[int] = mapped_column(BigInteger(), nullable=False)       # start of the current window
    used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    used_before: Mapped[int] = mapped_column(Integer, nullable=False, default=0)   # in the window before
    noted_until_ms: Mapped[int] = mapped_column(BigInteger(), nullable=False, default=0)
    expires_ms: Mapped[int] = mapped_column(BigInteger(), nullable=False, index=True)


class StaffSecondFactor(Base):
    """The authenticator app of a staff member (accounts/second_factor.py). Secrets are encrypted, the setup code hashed."""
    __tablename__ = "staff_second_factors"

    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    secret: Mapped[str | None] = mapped_column(EncryptedText())
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_step: Mapped[int] = mapped_column(BigInteger(), nullable=False, default=0)   # an app code works once
    pending_secret: Mapped[str | None] = mapped_column(EncryptedText())
    setup_code_hash: Mapped[str | None] = mapped_column(String(64))
    setup_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    setup_issued_by: Mapped[str | None] = mapped_column(String(32))     # user id; no FK so it survives erasure
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class StaffRecoveryCode(OwnedMixin, Base):
    """Single-use codes for a lost authenticator app; only the SHA-256 of 120 random bits is stored."""
    __tablename__ = "staff_recovery_codes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class PasswordResetToken(OwnedMixin, Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class UserProfile(Base):
    """User-declared profile. Health fields are encrypted and need `health_data_storage` consent."""
    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(EncryptedText())
    language: Mapped[str | None] = mapped_column(String(16))
    # Same fields as the existing anonymous MediBot profile: age, sex, allergies,
    # conditions, medications. No new clinical fields are introduced here.
    health_data: Mapped[dict | None] = mapped_column(EncryptedJSON())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)


class ConsentRecord(OwnedMixin, Base):
    """One row per grant. Rows are never deleted; withdrawal and supersession are recorded on them."""
    __tablename__ = "consent_records"
    __table_args__ = (
        CheckConstraint("status IN ('granted','withdrawn','superseded')", name="status"),
        Index("ix_consent_records_user_purpose", "user_id", "purpose"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    purpose: Mapped[str] = mapped_column(String(48), nullable=False)
    notice_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="granted")
    granted_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    withdrawal_reason: Mapped[str | None] = mapped_column(String(48))


class AuditEvent(Base):
    """Append-only security audit trail. Contains ids and outcomes, never health data."""
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True,
                                    autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False, index=True)
    actor_user_id: Mapped[str | None] = mapped_column(String(32), index=True)  # no FK: survives erasure
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(32))
    target_id: Mapped[str | None] = mapped_column(String(64))
    request_id: Mapped[str | None] = mapped_column(String(32))
    ip_hmac: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict | None] = mapped_column(JSON)


class AuditSeal(Base):
    """Phase 24: a keyed digest over a closed range of audit events, chained to the previous seal (core/audit_seal)."""
    __tablename__ = "audit_seals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    last_event_id: Mapped[int] = mapped_column(BigInteger(), nullable=False, unique=True)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    key_id: Mapped[str] = mapped_column(String(16), nullable=False)
    digest: Mapped[str] = mapped_column(String(64), nullable=False)


class RecoveryLock(Base):
    """An open row (`released_at` is empty) keeps a restored database closed (core/recovery.py). `details`: what was
    checked, by whom and when. No health data."""
    __tablename__ = "recovery_locks"
    __table_args__ = (CheckConstraint("source IN ('restore','detected')", name="source"),)

    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    opened_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    released_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    released_by: Mapped[str | None] = mapped_column(String(120))


class DataDeletionRequest(Base):
    __tablename__ = "data_deletion_requests"
    __table_args__ = (
        CheckConstraint("status IN ('scheduled','completed','cancelled','failed')", name="status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    # Kept after erasure (pseudonymous id) as evidence the request was honoured.
    user_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(String(32), nullable=False, default="account")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="scheduled")
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    summary: Mapped[dict | None] = mapped_column(JSON)


class DeletionEntry(Base):
    """A line of the list of deletions (privacy/ledger.py), saved together with the deletion. It names no person."""
    __tablename__ = "deletion_entries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    line: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


@event.listens_for(AuditEvent, "before_update")
@event.listens_for(AuditEvent, "before_delete")
def _audit_is_append_only(*_args):
    raise PermissionError("audit_events is append-only")
