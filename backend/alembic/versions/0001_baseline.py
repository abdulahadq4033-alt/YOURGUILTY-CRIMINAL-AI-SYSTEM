"""Baseline database extensions and application schema readiness.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-13 22:35:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Establish baseline Alembic revision for the public application schema."""
    op.execute("SELECT 1;")


def downgrade() -> None:
    """Revert baseline Alembic revision."""
    op.execute("SELECT 1;")
