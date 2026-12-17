"""Evidence register: allow licensing status 'reuse_permitted' (Phase 18).

Phase 18 acquires Indian government documents (ICMR, NHM) whose publishers' website terms permit reproduction
with acknowledgement. The evidence register records them with licensing_status 'reuse_permitted' and the
permission basis in the manifest. This migration only widens the CHECK constraint; no data changes.

Downgrade refuses to run while any register row uses the new value, rather than rewriting licence data.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-17
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

OLD = "('public_domain','cc_by','summary_only','metadata_only','blocked_licence','blocked_access')"
NEW = "('public_domain','cc_by','summary_only','metadata_only','blocked_licence','blocked_access','reuse_permitted')"
NAME = "ck_knowledge_sources_ck_knowledge_sources_licensing_status"


def _swap(values: str) -> None:
    with op.batch_alter_table("knowledge_sources", recreate="always") as batch:
        batch.drop_constraint(op.f(NAME), type_="check")
        batch.create_check_constraint(op.f(NAME), sa.text(f"licensing_status IN {values}"))


def upgrade() -> None:
    _swap(NEW)


def downgrade() -> None:
    used = op.get_bind().execute(
        sa.text("SELECT COUNT(*) FROM knowledge_sources WHERE licensing_status = 'reuse_permitted'")
    ).scalar()
    if used:
        raise RuntimeError(
            f"{used} evidence-register rows use licensing_status 'reuse_permitted'; remove or re-licence them "
            "before downgrading (licence data is never rewritten by a migration)."
        )
    _swap(OLD)
