"""Two independent clinical reviews of one content, and the controls for an invited pilot (RB-2, RB-3, Phase 15).

* review_items: link to the stored content (subject_*), withdrawal. Rows from before keep NULL and approve nothing.
* review_decisions: kind, place, and the verified qualification used. Rows from before keep NULL and are not counted.
* reviewer_credentials: the person behind the account. Rows from before have to be verified again.
* review_item_events: new kinds of event.
* service_controls: append-only history of the emergency stop.
* pilot_invitations, pilot_participants: empty; the pilot mode is off and cannot be switched on for real people.

No approval is created, copied or changed by this migration.

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None

OLD = ("assigned", "unassigned", "retired", "closed", "reopened_as_new_version")
NEW = (*OLD, "submitted", "decided", "disputed", "superseded", "revoked")
EVENT = "ck_review_item_events_ck_review_item_events_event"      # the name that 0014 gave it
TIME = sa.DateTime(timezone=True)


def _events(values: tuple[str, ...]) -> None:
    listed = ",".join(f"'{v}'" for v in values)
    with op.batch_alter_table("review_item_events", recreate="auto") as batch:
        batch.drop_constraint(op.f(EVENT), type_="check")
        batch.create_check_constraint(op.f(EVENT), sa.text(f"event IN ({listed})"))


def upgrade() -> None:
    with op.batch_alter_table("review_items") as batch:
        batch.add_column(sa.Column("subject_kind", sa.String(32)))
        batch.add_column(sa.Column("subject_key", sa.String(160)))
        batch.add_column(sa.Column("subject_version", sa.Integer()))
        batch.add_column(sa.Column("subject_digest", sa.String(64)))
        batch.add_column(sa.Column("subject_authors", sa.JSON()))
        batch.add_column(sa.Column("revoked_at", TIME))
        batch.add_column(sa.Column("revoked_by", sa.String(32)))
    with op.batch_alter_table("review_decisions") as batch:
        batch.add_column(sa.Column("kind", sa.String(16), nullable=False, server_default="review"))
        batch.add_column(sa.Column("slot", sa.Integer()))
        batch.add_column(sa.Column("credential_id", sa.String(32)))
        batch.add_column(sa.Column("identity_key", sa.String(64)))
        batch.create_check_constraint(op.f("ck_review_decisions_kind"), sa.text("kind IN ('review','adjudication')"))
        batch.create_unique_constraint("uq_review_decisions_item_slot", ["item_id", "slot"])
        batch.create_unique_constraint("uq_review_decisions_item_identity", ["item_id", "identity_key"])
    with op.batch_alter_table("reviewer_credentials") as batch:
        batch.add_column(sa.Column("full_name", sa.String(200)))
        batch.add_column(sa.Column("identity_key", sa.String(64)))
        batch.add_column(sa.Column("number_key", sa.String(64)))
    op.create_index("ix_reviewer_credentials_identity_key", "reviewer_credentials", ["identity_key"])
    _events(NEW)

    op.create_table(
        "service_controls",
        sa.Column("seq", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("actor_user_id", sa.String(32), nullable=False),
        sa.Column("created_at", TIME, nullable=False),
        sa.CheckConstraint("action IN ('suspended','resumed')", name=op.f("ck_service_controls_action")),
        sa.PrimaryKeyConstraint("seq", name="pk_service_controls"),
    )
    op.create_table(
        "pilot_invitations",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("email_hash", sa.String(64), nullable=False),
        sa.Column("study_number", sa.String(20), nullable=False),
        sa.Column("created_by", sa.String(32), nullable=False),
        sa.Column("created_at", TIME, nullable=False),
        sa.Column("expires_at", TIME, nullable=False),
        sa.Column("revoked_at", TIME),
        sa.Column("used_at", TIME),
        sa.Column("used_by", sa.String(32)),
        sa.PrimaryKeyConstraint("id", name="pk_pilot_invitations"),
        sa.UniqueConstraint("code_hash", name="uq_pilot_invitations_code_hash"),
        sa.UniqueConstraint("study_number", name="uq_pilot_invitations_study_number"),
    )
    op.create_index("ix_pilot_invitations_email_hash", "pilot_invitations", ["email_hash"])
    op.create_index("ix_pilot_invitations_used_by", "pilot_invitations", ["used_by"])
    op.create_table(
        "pilot_participants",
        sa.Column("study_number", sa.String(20), nullable=False),
        sa.Column("user_id", sa.String(32)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("criteria_version", sa.String(40), nullable=False),
        sa.Column("consent_version", sa.String(40), nullable=False),
        sa.Column("enrolled_at", TIME, nullable=False),
        sa.Column("ended_at", TIME),
        sa.Column("ended_by", sa.String(16)),
        sa.CheckConstraint("status IN ('enrolled','withdrawn','excluded')", name=op.f("ck_pilot_participants_status")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_pilot_participants_user_id_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("study_number", name="pk_pilot_participants"),
        sa.UniqueConstraint("user_id", name="uq_pilot_participants_user_id"),
    )


def downgrade() -> None:
    op.drop_table("pilot_participants")
    op.drop_index("ix_pilot_invitations_used_by", table_name="pilot_invitations")
    op.drop_index("ix_pilot_invitations_email_hash", table_name="pilot_invitations")
    op.drop_table("pilot_invitations")
    op.drop_table("service_controls")
    # The release before this one does not know these kinds of event; the audit log keeps the same steps.
    op.execute(sa.text("DELETE FROM review_item_events WHERE event IN ('submitted','decided','disputed','superseded','revoked')"))
    _events(OLD)
    op.drop_index("ix_reviewer_credentials_identity_key", table_name="reviewer_credentials")
    with op.batch_alter_table("reviewer_credentials") as batch:
        for name in ("number_key", "identity_key", "full_name"):
            batch.drop_column(name)
    with op.batch_alter_table("review_decisions") as batch:
        batch.drop_constraint("uq_review_decisions_item_identity", type_="unique")
        batch.drop_constraint("uq_review_decisions_item_slot", type_="unique")
        batch.drop_constraint(op.f("ck_review_decisions_kind"), type_="check")
        for name in ("identity_key", "credential_id", "slot", "kind"):
            batch.drop_column(name)
    with op.batch_alter_table("review_items") as batch:
        for name in ("revoked_by", "revoked_at", "subject_authors", "subject_digest", "subject_version", "subject_key",
                     "subject_kind"):
            batch.drop_column(name)
