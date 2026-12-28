"""
Clinical-assurance records (Phase 9B).

release_gate_decisions   append-only human attestations that one release gate of one capability passed, failed or
                         was revoked: who (user id, name, app role), on what evidence, and for which capability
                         definition (fingerprint). A decision for a changed capability definition is stale.
incident_reports         safety incidents reported by users or staff. The free-text description and triage notes are
                         encrypted. Reporting never changes any model, rule or index (no automatic retraining).
review_items             governance items put up for clinician review (documents, claims, emergency guidance,
                         mappings, rules, scores, risk models, programs, illustrations, evaluation cases). No patient
                         data: items carry governance content only.
review_decisions         one independent decision per reviewer per item version, with a conflict-of-interest
                         declaration. A review decision never approves anything by itself: approvals stay in their
                         own workflows (knowledge review, clinical configuration review, release gates).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..core.crypto import EncryptedJSON, EncryptedText
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, new_id

GATE_DECISIONS = ("passed", "failed", "revoked")
INCIDENT_CATEGORIES = ("missed_emergency", "false_emergency", "incorrect_information", "lab_extraction_error",
                       "privacy_concern", "security_concern", "usability", "other")
INCIDENT_SEVERITIES = ("unsure", "no_harm", "potential_harm", "harm_occurred")
INCIDENT_STATUSES = ("new", "triaged", "investigating", "closed")
REVIEW_ITEM_TYPES = ("document", "claim", "emergency_guidance", "terminology_mapping", "clinical_rule", "score",
                     "risk_model", "program", "illustration", "evaluation_case")
REVIEW_DECISIONS = ("approve", "reject", "changes_requested")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN (" + ",".join(f"'{v}'" for v in values) + ")"


class ReleaseGateDecision(Base):
    __tablename__ = "release_gate_decisions"
    __table_args__ = (CheckConstraint(_in("decision", GATE_DECISIONS), name="decision"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    capability_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    gate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    capability_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(500), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    decided_by: Mapped[str] = mapped_column(String(32), nullable=False)  # user id; no FK: the record must survive
    decider_name: Mapped[str] = mapped_column(String(200), nullable=False)
    decider_role: Mapped[str] = mapped_column(String(32), nullable=False)
    attested: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class IncidentReport(Base):
    __tablename__ = "incident_reports"
    __table_args__ = (
        CheckConstraint(_in("category", INCIDENT_CATEGORIES), name="category"),
        CheckConstraint(_in("reported_severity", INCIDENT_SEVERITIES), name="reported_severity"),
        CheckConstraint(_in("status", INCIDENT_STATUSES), name="status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    reporter_user_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("users.id", ondelete="SET NULL"),
                                                         index=True)
    capability_id: Mapped[str | None] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    reported_severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="new")
    description: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    triage: Mapped[dict | None] = mapped_column(EncryptedJSON())
    triaged_by: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow, nullable=False)


class ReviewItem(Base):
    __tablename__ = "review_items"
    __table_args__ = (
        CheckConstraint(_in("item_type", REVIEW_ITEM_TYPES), name="item_type"),
        CheckConstraint("status IN ('open','closed')", name="status"),
        UniqueConstraint("item_type", "ref", "version", name="uq_review_items_item_type"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    item_type: Mapped[str] = mapped_column(String(32), nullable=False)
    ref: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[dict] = mapped_column(JSON, nullable=False)
    content_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    required_reviewers: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    created_by: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    # Set by the server when the item reviews one stored content (assurance/dual_review.py). NULL: approves nothing.
    subject_kind: Mapped[str | None] = mapped_column(String(32))
    subject_key: Mapped[str | None] = mapped_column(String(160))
    subject_version: Mapped[int | None] = mapped_column(Integer)
    subject_digest: Mapped[str | None] = mapped_column(String(64))
    subject_authors: Mapped[list | None] = mapped_column(JSON)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    revoked_by: Mapped[str | None] = mapped_column(String(32))


class ReviewDecision(Base):
    __tablename__ = "review_decisions"
    __table_args__ = (
        CheckConstraint(_in("decision", REVIEW_DECISIONS), name="decision"),
        CheckConstraint("kind IN ('review','adjudication')", name="kind"),
        UniqueConstraint("item_id", "reviewer_user_id", name="uq_review_decisions_item_id"),
        UniqueConstraint("item_id", "slot", name="uq_review_decisions_item_slot"),
        UniqueConstraint("item_id", "identity_key", name="uq_review_decisions_item_identity"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    item_id: Mapped[str] = mapped_column(String(32), ForeignKey("review_items.id", ondelete="CASCADE"),
                                         nullable=False, index=True)
    reviewer_user_id: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(200), nullable=False)
    qualification: Mapped[str] = mapped_column(String(200), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    comments: Mapped[str | None] = mapped_column(Text)
    coi_declared: Mapped[bool] = mapped_column(Boolean, nullable=False)
    coi_details: Mapped[str | None] = mapped_column(Text)
    content_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    # Who the reviewer was, from the verified qualification. `slot`: the place among the counted decisions; NULL: not counted.
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="review")
    slot: Mapped[int | None] = mapped_column(Integer)
    credential_id: Mapped[str | None] = mapped_column(String(32))
    identity_key: Mapped[str | None] = mapped_column(String(64))


ENCRYPTED_COLUMNS = {IncidentReport: ("description", "triage")}


# ------------------------------------------------------------------ Phase 18B: clinical evidence review workflow
REVIEW_EVENTS = ("assigned", "unassigned", "retired", "closed", "reopened_as_new_version", "submitted", "decided",
                 "disputed", "superseded", "revoked")
CREDENTIAL_STATUSES = ("verified", "revoked")


class ReviewerCredential(Base):
    """A reviewer's professional qualification as verified by a second (admin) person.

    The verifier must be a different account; the record holds the qualification and the registering body and a
    reference to the evidence seen (e.g. "NMC register checked 2026-12-18"), never copies of documents."""

    __tablename__ = "reviewer_credentials"
    __table_args__ = (CheckConstraint(_in("status", CREDENTIAL_STATUSES), name="status"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    qualification: Mapped[str] = mapped_column(String(200), nullable=False)
    registration_body: Mapped[str] = mapped_column(String(200), nullable=False)
    verification_ref: Mapped[str] = mapped_column(String(300), nullable=False)
    scope: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # review item types they may review
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="verified")
    verified_by: Mapped[str] = mapped_column(String(32), nullable=False)
    verified_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    expires_on: Mapped[str | None] = mapped_column(String(10))
    revoked_reason: Mapped[str | None] = mapped_column(String(300))
    # The person, not the account. NULL on records from before: such a qualification has to be verified again.
    full_name: Mapped[str | None] = mapped_column(String(200))
    identity_key: Mapped[str | None] = mapped_column(String(64), index=True)    # digest of council and number
    number_key: Mapped[str | None] = mapped_column(String(64))                  # digest of the number alone


class ReviewAssignment(Base):
    __tablename__ = "review_assignments"
    __table_args__ = (UniqueConstraint("item_id", "reviewer_user_id", name="uq_review_assignments_item_id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    item_id: Mapped[str] = mapped_column(String(32), ForeignKey("review_items.id", ondelete="CASCADE"),
                                         nullable=False, index=True)
    reviewer_user_id: Mapped[str] = mapped_column(String(32), nullable=False)
    assigned_by: Mapped[str] = mapped_column(String(32), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class ReviewItemEvent(Base):
    """Append-only workflow history of a review item (assignment, retirement, closure)."""

    __tablename__ = "review_item_events"
    __table_args__ = (CheckConstraint(_in("event", REVIEW_EVENTS), name="event"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    item_id: Mapped[str] = mapped_column(String(32), ForeignKey("review_items.id", ondelete="CASCADE"),
                                         nullable=False, index=True)
    event: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_user_id: Mapped[str] = mapped_column(String(32), nullable=False)
    detail: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


class ServiceControl(Base):
    """Append-only history of the emergency stop. The newest row that names an application, or both, says whether it is
    suspended."""

    __tablename__ = "service_controls"
    __table_args__ = (CheckConstraint("action IN ('suspended','resumed')", name="action"),
                      CheckConstraint("application IN ('both','preventvital','medibot')", name="application"))

    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    application: Mapped[str] = mapped_column(String(16), nullable=False, default="both", server_default="both")
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    actor_user_id: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
