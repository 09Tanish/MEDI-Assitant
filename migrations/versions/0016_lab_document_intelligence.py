"""Laboratory document intelligence (Phase 21): extraction provenance and document analysis.

Adds two nullable encrypted columns. No existing column or row changes; no data is migrated. Reports processed
before this revision keep NULL in both columns and are shown without source highlighting.

  lab_reports.analysis       document class, image-quality measurements, recorded preprocessing transforms,
                             page analysis (keyed fingerprints only, never names) - encrypted JSON
  lab_observations.evidence  per-observation provenance: page, bounding box in original coordinates, cell text,
                             route, engine and versions, identity class, range structure, method and specimen
                             as printed, field confidence, uncertain fields and field verifications - encrypted JSON

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("lab_reports") as batch:
        batch.add_column(sa.Column("analysis", sa.Text(), nullable=True))   # encrypted JSON
    with op.batch_alter_table("lab_observations") as batch:
        batch.add_column(sa.Column("evidence", sa.Text(), nullable=True))   # encrypted JSON


def downgrade() -> None:
    """Schema reversal only. Downgrading DROPS extraction provenance; restoring it needs a backup taken before the
    downgrade (tools/backup.py). Observations themselves, corrections and confirmations are unaffected."""
    with op.batch_alter_table("lab_observations") as batch:
        batch.drop_column("evidence")
    with op.batch_alter_table("lab_reports") as batch:
        batch.drop_column("analysis")
