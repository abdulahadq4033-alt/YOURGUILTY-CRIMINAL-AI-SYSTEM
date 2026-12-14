"""Create isolated Hidden Truth tables in schema `truth`.

Revision ID: 0001_truth_tables
Revises:
Create Date: 2026-12-13 23:25:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_truth_tables"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    """Create isolated truth.* tables owned by truth_rw."""
    op.create_table(
        "truth_packages",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("generator_version", sa.String(length=64), nullable=False),
        sa.Column("culprit_character_id", sa.String(length=64), nullable=False),
        sa.Column("verdict_truth", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("sealed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id"),
        schema="truth",
    )
    op.create_index(
        "ix_truth_packages_case_id",
        "truth_packages",
        ["case_id"],
        schema="truth",
    )

    op.create_table(
        "true_events",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("truth_package_id", sa.String(length=64), nullable=False),
        sa.Column("t_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("t_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("place_id", sa.String(length=64), nullable=False),
        sa.Column("actors", _JSON_TYPE, nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("objects", _JSON_TYPE, nullable=False),
        sa.Column("visible_to_witnesses", _JSON_TYPE, nullable=False),
        sa.ForeignKeyConstraint(
            ["truth_package_id"],
            ["truth.truth_packages.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="truth",
    )
    op.create_index(
        "ix_true_events_truth_package_id",
        "true_events",
        ["truth_package_id"],
        schema="truth",
    )

    op.create_table(
        "belief_records",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("truth_package_id", sa.String(length=64), nullable=False),
        sa.Column("holder_character_id", sa.String(length=64), nullable=False),
        sa.Column("about_event_ids", _JSON_TYPE, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column("relation_to_truth", sa.String(length=32), nullable=False),
        sa.Column("motive", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["truth_package_id"],
            ["truth.truth_packages.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="truth",
    )
    op.create_index(
        "ix_belief_records_truth_package_id",
        "belief_records",
        ["truth_package_id"],
        schema="truth",
    )
    op.create_index(
        "ix_belief_records_holder_character_id",
        "belief_records",
        ["holder_character_id"],
        schema="truth",
    )

    op.create_table(
        "evidence_origins",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("truth_package_id", sa.String(length=64), nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("origin_event_ids", _JSON_TYPE, nullable=False),
        sa.Column("what_it_truly_shows", sa.Text(), nullable=False),
        sa.Column("authenticity", sa.String(length=32), nullable=False),
        sa.Column("reliability", sa.Float(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["truth_package_id"],
            ["truth.truth_packages.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="truth",
    )
    op.create_index(
        "ix_evidence_origins_truth_package_id",
        "evidence_origins",
        ["truth_package_id"],
        schema="truth",
    )
    op.create_index(
        "ix_evidence_origins_evidence_id",
        "evidence_origins",
        ["evidence_id"],
        schema="truth",
    )

    op.create_table(
        "planted_contradictions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("truth_package_id", sa.String(length=64), nullable=False),
        sa.Column("a_ref", _JSON_TYPE, nullable=False),
        sa.Column("b_ref", _JSON_TYPE, nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("resolvable_by", _JSON_TYPE, nullable=False),
        sa.ForeignKeyConstraint(
            ["truth_package_id"],
            ["truth.truth_packages.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="truth",
    )
    op.create_index(
        "ix_planted_contradictions_truth_package_id",
        "planted_contradictions",
        ["truth_package_id"],
        schema="truth",
    )

    op.create_table(
        "publication_log",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("truth_package_id", sa.String(length=64), nullable=False),
        sa.Column("bundle_sha256", sa.String(length=64), nullable=False),
        sa.Column("published_items", _JSON_TYPE, nullable=False),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["truth_package_id"],
            ["truth.truth_packages.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="truth",
    )
    op.create_index(
        "ix_publication_log_truth_package_id",
        "publication_log",
        ["truth_package_id"],
        schema="truth",
    )

    # Belt-and-suspenders: ensure `app` has zero privileges on newly created truth tables
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA truth FROM PUBLIC;")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA truth FROM app;")


def downgrade() -> None:
    """Drop isolated truth.* tables."""
    op.drop_index(
        "ix_publication_log_truth_package_id",
        table_name="publication_log",
        schema="truth",
    )
    op.drop_table("publication_log", schema="truth")
    op.drop_index(
        "ix_planted_contradictions_truth_package_id",
        table_name="planted_contradictions",
        schema="truth",
    )
    op.drop_table("planted_contradictions", schema="truth")
    op.drop_index("ix_evidence_origins_evidence_id", table_name="evidence_origins", schema="truth")
    op.drop_index(
        "ix_evidence_origins_truth_package_id",
        table_name="evidence_origins",
        schema="truth",
    )
    op.drop_table("evidence_origins", schema="truth")
    op.drop_index(
        "ix_belief_records_holder_character_id",
        table_name="belief_records",
        schema="truth",
    )
    op.drop_index("ix_belief_records_truth_package_id", table_name="belief_records", schema="truth")
    op.drop_table("belief_records", schema="truth")
    op.drop_index("ix_true_events_truth_package_id", table_name="true_events", schema="truth")
    op.drop_table("true_events", schema="truth")
    op.drop_index("ix_truth_packages_case_id", table_name="truth_packages", schema="truth")
    op.drop_table("truth_packages", schema="truth")
