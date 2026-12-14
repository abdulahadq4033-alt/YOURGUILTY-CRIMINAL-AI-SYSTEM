"""Create claim-ledger and timeline tables.

Revision ID: 0006_claims_and_timeline
Revises: 0005_trial_tables
Create Date: 2026-12-14 16:15:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006_claims_and_timeline"
down_revision: str | Sequence[str] | None = "0005_trial_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    """Create claims, claim_evidence, and events_timeline with required labels."""
    op.create_table(
        "claims",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("trial_id", sa.String(length=64), nullable=True),
        sa.Column("speaker_principal_id", sa.String(length=64), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("structured", _JSON_TYPE, nullable=False),
        sa.Column("source_event_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("label", _JSON_TYPE, nullable=False),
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
        sa.CheckConstraint(
            "status IN ('asserted','supported','contradicted','unproven')",
            name="ck_claims_status",
        ),
        sa.CheckConstraint("length(text) > 0", name="ck_claims_text_nonempty"),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_event_id"], ["trial_events.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["trial_id"], ["trials.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claims_case_id", "claims", ["case_id"])
    op.create_index("ix_claims_case_status", "claims", ["case_id", "status"])
    op.create_index("ix_claims_source_event_id", "claims", ["source_event_id"])
    op.create_index("ix_claims_speaker_principal_id", "claims", ["speaker_principal_id"])
    op.create_index("ix_claims_trial_id", "claims", ["trial_id"])

    op.create_table(
        "claim_evidence",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("claim_id", sa.String(length=64), nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("locator", _JSON_TYPE, nullable=False),
        sa.Column("relation", sa.String(length=32), nullable=False),
        sa.Column("assessed_by", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "relation IN ('supports','contradicts','context')",
            name="ck_claim_evidence_relation",
        ),
        sa.CheckConstraint(
            "assessed_by IN ('rule','llm')",
            name="ck_claim_evidence_assessed_by",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_claim_evidence_confidence",
        ),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "claim_id",
            "evidence_id",
            "relation",
            name="uq_claim_evidence_claim_evidence_relation",
        ),
    )
    op.create_index("ix_claim_evidence_claim_id", "claim_evidence", ["claim_id"])
    op.create_index("ix_claim_evidence_evidence_id", "claim_evidence", ["evidence_id"])

    op.create_table(
        "events_timeline",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("t_original", sa.DateTime(timezone=True), nullable=False),
        sa.Column("t_displayed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("t_confidence", sa.Float(), nullable=True),
        sa.Column("source_ref", _JSON_TYPE, nullable=False),
        sa.Column("label", _JSON_TYPE, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "t_confidence IS NULL OR (t_confidence >= 0 AND t_confidence <= 1)",
            name="ck_events_timeline_confidence",
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_events_timeline_case_id", "events_timeline", ["case_id"])
    op.create_index(
        "ix_events_timeline_case_original",
        "events_timeline",
        ["case_id", "t_original"],
    )


def downgrade() -> None:
    """Drop timeline and claim tables in reverse dependency order."""
    op.drop_index("ix_events_timeline_case_original", table_name="events_timeline")
    op.drop_index("ix_events_timeline_case_id", table_name="events_timeline")
    op.drop_table("events_timeline")
    op.drop_index("ix_claim_evidence_evidence_id", table_name="claim_evidence")
    op.drop_index("ix_claim_evidence_claim_id", table_name="claim_evidence")
    op.drop_table("claim_evidence")
    op.drop_index("ix_claims_trial_id", table_name="claims")
    op.drop_index("ix_claims_speaker_principal_id", table_name="claims")
    op.drop_index("ix_claims_source_event_id", table_name="claims")
    op.drop_index("ix_claims_case_status", table_name="claims")
    op.drop_index("ix_claims_case_id", table_name="claims")
    op.drop_table("claims")
