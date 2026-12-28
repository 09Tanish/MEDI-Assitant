"""The emergency stop names an application (SEP-5). Every entry made before counts for both.

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-28
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

VALUES = "application IN ('both','preventvital','medibot')"


def upgrade() -> None:
    if "application" in {c["name"] for c in sa.inspect(op.get_bind()).get_columns("service_controls")}:
        return
    with op.batch_alter_table("service_controls") as t:
        t.add_column(sa.Column("application", sa.String(16), nullable=False, server_default="both"))
        t.create_check_constraint(op.f("ck_service_controls_application"), VALUES)


def downgrade() -> None:
    rows = op.get_bind().execute(sa.text("SELECT action, application FROM service_controls ORDER BY seq")).all()
    state = {a: next((r.action for r in reversed(rows) if r.application in (a, "both")), None) for a in ("preventvital", "medibot")}
    if rows and rows[-1].action == "resumed" and "suspended" in state.values():
        # the release before this one reads only the newest entry and would open the application that is still stopped
        raise RuntimeError("one application is still stopped; start or stop both before going back")
    with op.batch_alter_table("service_controls") as t:
        t.drop_constraint(op.f("ck_service_controls_application"), type_="check")
        t.drop_column("application")
