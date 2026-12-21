"""Add world_metadata to truth_packages and distortion_note to belief_records.

Revision ID: 0002_truth_world_metadata
Revises: 0001_truth_tables
Create Date: 2026-12-21 22:35:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_truth_world_metadata"
down_revision: str | Sequence[str] | None = "0001_truth_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    """Add lossless storage columns for TruthPackage world metadata and belief notes."""
    op.add_column(
        "truth_packages",
        sa.Column(
            "world_metadata",
            _JSON_TYPE,
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        schema="truth",
    )
    op.add_column(
        "belief_records",
        sa.Column("distortion_note", sa.Text(), nullable=True),
        schema="truth",
    )


def downgrade() -> None:
    """Remove world_metadata and distortion_note columns."""
    op.drop_column("belief_records", "distortion_note", schema="truth")
    op.drop_column("truth_packages", "world_metadata", schema="truth")
