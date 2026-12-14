"""Create trial tables and append-only event log trigger.

Revision ID: 0005_trial_tables
Revises: 0004_access_control_tables
Create Date: 2026-12-13 23:15:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_trial_tables"
down_revision: str | Sequence[str] | None = "0004_access_control_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    """Create trial lifecycle tables and enforce append-only trial_events."""
    op.create_table(
        "trials",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("current_phase", sa.String(length=64), nullable=False),
        sa.Column("state_version", sa.Integer(), nullable=False),
        sa.Column("config_snapshot", _JSON_TYPE, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trials_case_id", "trials", ["case_id"])

    op.create_table(
        "trial_phases",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("trial_id", sa.String(length=64), nullable=False),
        sa.Column("phase", sa.String(length=64), nullable=False),
        sa.Column(
            "entered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("exited_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trial_phases_trial_id", "trial_phases", ["trial_id"])

    op.create_table(
        "trial_turns",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("trial_id", sa.String(length=64), nullable=False),
        sa.Column("phase", sa.String(length=64), nullable=False),
        sa.Column("principal_id", sa.String(length=64), nullable=False),
        sa.Column("turn_no", sa.Integer(), nullable=False),
        sa.Column("token", sa.String(length=128), nullable=False),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token"),
        sa.UniqueConstraint("trial_id", "turn_no", name="uq_trial_turns_trial_turn_no"),
    )
    op.create_index("ix_trial_turns_trial_id", "trial_turns", ["trial_id"])
    op.create_index("ix_trial_turns_principal_id", "trial_turns", ["principal_id"])

    op.create_table(
        "trial_events",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("trial_id", sa.String(length=64), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("principal_scope", _JSON_TYPE, nullable=False),
        sa.Column("payload", _JSON_TYPE, nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("prev_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_trial_events_idempotency_key"),
        sa.UniqueConstraint("trial_id", "seq", name="uq_trial_events_trial_seq"),
    )
    op.create_index("ix_trial_events_trial_id", "trial_events", ["trial_id"])

    op.execute(
        """
        CREATE OR REPLACE FUNCTION reject_trial_event_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'trial_events is append-only; UPDATE and DELETE are forbidden';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_trial_events_append_only
        BEFORE UPDATE OR DELETE ON trial_events
        FOR EACH ROW
        EXECUTE FUNCTION reject_trial_event_mutation();
        """
    )

    op.create_table(
        "agent_actions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("turn_id", sa.String(length=64), nullable=False),
        sa.Column("principal_id", sa.String(length=64), nullable=False),
        sa.Column("action_type", sa.String(length=64), nullable=False),
        sa.Column("payload", _JSON_TYPE, nullable=False),
        sa.Column("model_call_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["turn_id"], ["trial_turns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_actions_turn_id", "agent_actions", ["turn_id"])
    op.create_index("ix_agent_actions_principal_id", "agent_actions", ["principal_id"])

    op.create_table(
        "validation_records",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("action_id", sa.String(length=64), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("detail", _JSON_TYPE, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["action_id"], ["agent_actions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_validation_records_action_id", "validation_records", ["action_id"])

    op.create_table(
        "objections",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("trial_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("target_event_id", sa.String(length=64), nullable=False),
        sa.Column("raised_by", sa.String(length=64), nullable=False),
        sa.Column("ground", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["event_id"], ["trial_events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_objections_trial_id", "objections", ["trial_id"])
    op.create_index("ix_objections_event_id", "objections", ["event_id"])

    op.create_table(
        "rulings",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("trial_id", sa.String(length=64), nullable=False),
        sa.Column("objection_id", sa.String(length=64), nullable=True),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("grounds", sa.String(length=64), nullable=False),
        sa.Column("cited_evidence", _JSON_TYPE, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["event_id"], ["trial_events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["objection_id"], ["objections.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rulings_trial_id", "rulings", ["trial_id"])
    op.create_index("ix_rulings_event_id", "rulings", ["event_id"])


def downgrade() -> None:
    """Drop trial lifecycle tables and append-only trigger."""
    op.drop_index("ix_rulings_event_id", table_name="rulings")
    op.drop_index("ix_rulings_trial_id", table_name="rulings")
    op.drop_table("rulings")
    op.drop_index("ix_objections_event_id", table_name="objections")
    op.drop_index("ix_objections_trial_id", table_name="objections")
    op.drop_table("objections")
    op.drop_index("ix_validation_records_action_id", table_name="validation_records")
    op.drop_table("validation_records")
    op.drop_index("ix_agent_actions_principal_id", table_name="agent_actions")
    op.drop_index("ix_agent_actions_turn_id", table_name="agent_actions")
    op.drop_table("agent_actions")
    op.execute("DROP TRIGGER IF EXISTS trg_trial_events_append_only ON trial_events;")
    op.execute("DROP FUNCTION IF EXISTS reject_trial_event_mutation();")
    op.drop_index("ix_trial_events_trial_id", table_name="trial_events")
    op.drop_table("trial_events")
    op.drop_index("ix_trial_turns_principal_id", table_name="trial_turns")
    op.drop_index("ix_trial_turns_trial_id", table_name="trial_turns")
    op.drop_table("trial_turns")
    op.drop_index("ix_trial_phases_trial_id", table_name="trial_phases")
    op.drop_table("trial_phases")
    op.drop_index("ix_trials_case_id", table_name="trials")
    op.drop_table("trials")
