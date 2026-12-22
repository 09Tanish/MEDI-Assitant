"""Asynchronous laboratory extraction (Phase 21B): job leases, attempts, cancellation and upload idempotency.

  lab_extraction_jobs.attempt              1-based attempt number (a retry is a new row)
  lab_extraction_jobs.worker_id            opaque worker identifier holding the lease (host/pid, no user data)
  lab_extraction_jobs.lease_expires_at     a running job whose lease expired is recovered by the next worker
  lab_extraction_jobs.cancel_requested_at  set by the owner; the worker stops at its next checkpoint
  lab_extraction_jobs.status               adds 'cancelled'
  lab_reports.upload_key_hmac              keyed hash of the Idempotency-Key header, unique per user

No existing row changes meaning: existing jobs get attempt 1 and no lease.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-22
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

_OLD = "status IN ('queued','running','succeeded','failed')"
_NEW = "status IN ('queued','running','succeeded','failed','cancelled')"


def upgrade() -> None:
    with op.batch_alter_table("lab_extraction_jobs") as batch:
        batch.add_column(sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("worker_id", sa.String(64), nullable=True))
        batch.add_column(sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True))
        batch.drop_constraint("ck_lab_extraction_jobs_status", type_="check")
        batch.create_check_constraint("ck_lab_extraction_jobs_status", _NEW)
    with op.batch_alter_table("lab_reports") as batch:
        batch.add_column(sa.Column("upload_key_hmac", sa.String(64), nullable=True))
        batch.create_index("uq_lab_reports_user_upload_key", ["user_id", "upload_key_hmac"], unique=True)


def downgrade() -> None:
    """Schema reversal. Cancelled job rows are rewritten as failed (error code kept) so the old constraint holds."""
    op.execute("UPDATE lab_extraction_jobs SET status='failed' WHERE status='cancelled'")
    with op.batch_alter_table("lab_reports") as batch:
        batch.drop_index("uq_lab_reports_user_upload_key")
        batch.drop_column("upload_key_hmac")
    with op.batch_alter_table("lab_extraction_jobs") as batch:
        batch.drop_constraint("ck_lab_extraction_jobs_status", type_="check")
        batch.create_check_constraint("ck_lab_extraction_jobs_status", _OLD)
        batch.drop_column("cancel_requested_at")
        batch.drop_column("lease_expires_at")
        batch.drop_column("worker_id")
        batch.drop_column("attempt")
