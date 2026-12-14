"""Create durable ingestion jobs with retry and error audit.

Revision ID: 0008_ingestion_jobs
Revises: 0007_model_calls_and_cassettes
Create Date: 2026-12-14 19:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0008_ingestion_jobs"
down_revision: str | Sequence[str] | None = "0007_model_calls_and_cassettes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    """Create the ingestion job queue and its idempotency constraint."""
    op.create_table(
        "ingestion_jobs",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("evidence_version_id", sa.String(length=64), nullable=False),
        sa.Column("handler_name", sa.String(length=64), nullable=False),
        sa.Column("handler_version", sa.String(length=64), nullable=False),
        sa.Column("stage", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("timeout_seconds", sa.Float(), nullable=False),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.Column("last_error_detail", sa.Text(), nullable=True),
        sa.Column("result_summary", _JSON_TYPE, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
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
            "stage IN ('extract','chunk','index')",
            name="ck_ingestion_jobs_stage",
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','succeeded','failed')",
            name="ck_ingestion_jobs_status",
        ),
        sa.CheckConstraint("attempts >= 0", name="ck_ingestion_jobs_attempts"),
        sa.CheckConstraint("max_attempts >= 1", name="ck_ingestion_jobs_max_attempts"),
        sa.CheckConstraint("timeout_seconds > 0", name="ck_ingestion_jobs_timeout"),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["evidence_version_id"],
            ["evidence_versions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "idempotency_key",
            name="uq_ingestion_jobs_idempotency_key",
        ),
    )
    op.create_index("ix_ingestion_jobs_case_id", "ingestion_jobs", ["case_id"])
    op.create_index("ix_ingestion_jobs_evidence_id", "ingestion_jobs", ["evidence_id"])
    op.create_index(
        "ix_ingestion_jobs_evidence_version_id",
        "ingestion_jobs",
        ["evidence_version_id"],
    )
    op.create_index(
        "ix_ingestion_jobs_status_created",
        "ingestion_jobs",
        ["status", "created_at"],
    )
    op.create_index(
        "ix_ingestion_jobs_version_stage",
        "ingestion_jobs",
        ["evidence_version_id", "stage"],
    )


def downgrade() -> None:
    """Drop the ingestion job queue."""
    op.drop_index("ix_ingestion_jobs_version_stage", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_status_created", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_evidence_version_id", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_evidence_id", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_case_id", table_name="ingestion_jobs")
    op.drop_table("ingestion_jobs")
