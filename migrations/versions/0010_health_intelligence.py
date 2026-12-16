"""Personal health data: vital observations, provenance, calculations, lifestyle, history, family history, goals.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-17
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def _id():
    return sa.Column("id", sa.String(32), nullable=False)


def _user():
    return sa.Column("user_id", sa.String(32), nullable=False)


def _fk(table: str, col: str, ref: str, ondelete: str = "CASCADE"):
    return sa.ForeignKeyConstraint([col], [f"{ref}.id"], name=f"fk_{table}_{col}_{ref}", ondelete=ondelete)


def _owned(table: str, *cols, extra=()) -> None:
    op.create_table(table, _id(), _user(), *cols, _fk(table, "user_id", "users"),
                    sa.PrimaryKeyConstraint("id", name=f"pk_{table}"), *extra)
    op.create_index(f"ix_{table}_user_id", table, ["user_id"])


def _stamps():
    return (sa.Column("created_at", TS, nullable=False), sa.Column("updated_at", TS, nullable=False))


def upgrade() -> None:
    _owned(
        "health_observations",
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("source_kind", sa.String(24), nullable=False),
        sa.Column("confirmation", sa.String(24), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("measured_at", TS, nullable=False),
        sa.Column("record", sa.Text(), nullable=False),  # encrypted JSON
        sa.Column("supersedes_id", sa.String(32), nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("created_by", sa.String(32), nullable=True),
        extra=(
            sa.CheckConstraint("source_kind IN ('self_reported','device_imported','clinician_recorded')",
                               name="ck_health_observations_source_kind"),
            sa.CheckConstraint("confirmation IN ('user_confirmed','pending_confirmation')",
                               name="ck_health_observations_confirmation"),
            sa.CheckConstraint("status IN ('current','superseded')", name="ck_health_observations_status"),
            _fk("health_observations", "supersedes_id", "health_observations", "SET NULL"),
        ),
    )
    op.create_index("ix_health_observations_user_kind_time", "health_observations", ["user_id", "kind", "measured_at"])
    op.create_index("ix_health_observations_supersedes_id", "health_observations", ["supersedes_id"])

    _owned(
        "health_provenance_events",
        sa.Column("observation_id", sa.String(32), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("actor_user_id", sa.String(32), nullable=True),
        sa.Column("channel", sa.String(24), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("at", TS, nullable=False),
        extra=(
            sa.CheckConstraint("action IN ('created','imported','confirmed','corrected','superseded')",
                               name="ck_health_provenance_events_action"),
            _fk("health_provenance_events", "observation_id", "health_observations"),
        ),
    )
    op.create_index("ix_health_provenance_events_observation_id", "health_provenance_events", ["observation_id"])

    _owned(
        "health_calculations",
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("formula_version", sa.String(40), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),
        sa.Column("calculated_at", TS, nullable=False),
    )
    _owned(
        "health_calculation_inputs",
        sa.Column("calculation_id", sa.String(32), nullable=False),
        sa.Column("observation_id", sa.String(32), nullable=False),
        extra=(_fk("health_calculation_inputs", "calculation_id", "health_calculations"),
               _fk("health_calculation_inputs", "observation_id", "health_observations")),
    )
    op.create_index("ix_health_calculation_inputs_calculation_id", "health_calculation_inputs", ["calculation_id"])
    op.create_index("ix_health_calculation_inputs_observation_id", "health_calculation_inputs", ["observation_id"])

    _owned(
        "health_lifestyle_records",
        sa.Column("domain", sa.String(32), nullable=False),
        sa.Column("recorded_for", sa.Date(), nullable=False),
        sa.Column("record", sa.Text(), nullable=False),
        *_stamps(),
    )
    op.create_index("ix_health_lifestyle_records_user_domain", "health_lifestyle_records", ["user_id", "domain"])

    _owned("health_history_entries", sa.Column("category", sa.String(24), nullable=False),
           sa.Column("record", sa.Text(), nullable=False), *_stamps())
    _owned("health_family_history", sa.Column("entry_type", sa.String(24), nullable=False),
           sa.Column("record", sa.Text(), nullable=False), *_stamps(),
           extra=(sa.CheckConstraint("entry_type IN ('relative_condition','premature_cvd_answer')",
                                     name="ck_health_family_history_entry_type"),))
    _owned("health_goals", sa.Column("status", sa.String(16), nullable=False),
           sa.Column("record", sa.Text(), nullable=False), *_stamps(),
           extra=(sa.CheckConstraint("status IN ('active','completed','stopped')", name="ck_health_goals_status"),))
    _owned("health_goal_checkins", sa.Column("goal_id", sa.String(32), nullable=False),
           sa.Column("record", sa.Text(), nullable=False), sa.Column("at", TS, nullable=False),
           extra=(_fk("health_goal_checkins", "goal_id", "health_goals"),))
    op.create_index("ix_health_goal_checkins_goal_id", "health_goal_checkins", ["goal_id"])


def downgrade() -> None:
    op.drop_index("ix_health_goal_checkins_goal_id", table_name="health_goal_checkins")
    for table in ("health_goal_checkins", "health_goals", "health_family_history", "health_history_entries"):
        op.drop_index(f"ix_{table}_user_id", table_name=table)
        op.drop_table(table)
    op.drop_index("ix_health_lifestyle_records_user_domain", table_name="health_lifestyle_records")
    op.drop_index("ix_health_lifestyle_records_user_id", table_name="health_lifestyle_records")
    op.drop_table("health_lifestyle_records")
    for col in ("observation_id", "calculation_id", "user_id"):
        op.drop_index(f"ix_health_calculation_inputs_{col}", table_name="health_calculation_inputs")
    op.drop_table("health_calculation_inputs")
    op.drop_index("ix_health_calculations_user_id", table_name="health_calculations")
    op.drop_table("health_calculations")
    op.drop_index("ix_health_provenance_events_observation_id", table_name="health_provenance_events")
    op.drop_index("ix_health_provenance_events_user_id", table_name="health_provenance_events")
    op.drop_table("health_provenance_events")
    for name in ("supersedes_id", "user_kind_time", "user_id"):
        op.drop_index(f"ix_health_observations_{name}", table_name="health_observations")
    op.drop_table("health_observations")
