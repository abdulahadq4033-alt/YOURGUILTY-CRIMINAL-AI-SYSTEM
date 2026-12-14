"""Create access-control tables: grants, disclosures, submissions, admissibility.

Revision ID: 0004_access_control_tables
Revises: 0003_evidence_tables
Create Date: 2026-12-13 23:05:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_access_control_tables"
down_revision: str | Sequence[str] | None = "0003_evidence_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create authoritative ACL and procedural admissibility tables."""
    op.create_table(
        "evidence_grants",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("principal_id", sa.String(length=64), nullable=False),
        sa.Column("granted_by_event_id", sa.String(length=64), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_event_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_grants_evidence_id", "evidence_grants", ["evidence_id"])
    op.create_index(
        "ix_evidence_grants_principal_evidence",
        "evidence_grants",
        ["principal_id", "evidence_id"],
    )
    op.create_index(
        "uq_evidence_grants_active",
        "evidence_grants",
        ["evidence_id", "principal_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )

    op.create_table(
        "disclosure_events",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("to_principal_id", sa.String(length=64), nullable=False),
        sa.Column("ruling_id", sa.String(length=64), nullable=True),
        sa.Column("trial_event_id", sa.String(length=64), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_disclosure_events_evidence_id", "disclosure_events", ["evidence_id"])
    op.create_index(
        "ix_disclosure_events_to_principal_id",
        "disclosure_events",
        ["to_principal_id"],
    )

    op.create_table(
        "evidence_submissions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("submitted_by", sa.String(length=64), nullable=False),
        sa.Column("trial_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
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
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_evidence_submissions_evidence_id",
        "evidence_submissions",
        ["evidence_id"],
    )
    op.create_index(
        "ix_evidence_submissions_submitted_by",
        "evidence_submissions",
        ["submitted_by"],
    )
    op.create_index("ix_evidence_submissions_trial_id", "evidence_submissions", ["trial_id"])

    op.create_table(
        "admissibility_decisions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("submission_id", sa.String(length=64), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("ruling_id", sa.String(length=64), nullable=True),
        sa.Column("reasoning_ref", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["submission_id"],
            ["evidence_submissions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("submission_id"),
    )


def downgrade() -> None:
    """Drop authoritative ACL and procedural admissibility tables."""
    op.drop_table("admissibility_decisions")
    op.drop_index("ix_evidence_submissions_trial_id", table_name="evidence_submissions")
    op.drop_index("ix_evidence_submissions_submitted_by", table_name="evidence_submissions")
    op.drop_index("ix_evidence_submissions_evidence_id", table_name="evidence_submissions")
    op.drop_table("evidence_submissions")
    op.drop_index("ix_disclosure_events_to_principal_id", table_name="disclosure_events")
    op.drop_index("ix_disclosure_events_evidence_id", table_name="disclosure_events")
    op.drop_table("disclosure_events")
    op.drop_index("uq_evidence_grants_active", table_name="evidence_grants")
    op.drop_index("ix_evidence_grants_principal_evidence", table_name="evidence_grants")
    op.drop_index("ix_evidence_grants_evidence_id", table_name="evidence_grants")
    op.drop_table("evidence_grants")
