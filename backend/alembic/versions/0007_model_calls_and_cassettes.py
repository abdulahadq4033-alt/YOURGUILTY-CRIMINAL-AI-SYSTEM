"""Create model-call audit rows and restricted cassette references.

Revision ID: 0007_model_calls_and_cassettes
Revises: 0006_claims_and_timeline
Create Date: 2026-12-14 18:05:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_model_calls_and_cassettes"
down_revision: str | Sequence[str] | None = "0006_claims_and_timeline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create cassette metadata first, then model calls that reference it."""
    op.create_table(
        "model_cassettes",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("response_hash", sa.String(length=64), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("storage_uri", sa.String(length=1024), nullable=False),
        sa.Column("media_type", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("retention_class", sa.String(length=16), nullable=False),
        sa.Column("contains_private_content", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "length(request_hash) = 64",
            name="ck_model_cassettes_request_hash_length",
        ),
        sa.CheckConstraint(
            "length(response_hash) = 64",
            name="ck_model_cassettes_response_hash_length",
        ),
        sa.CheckConstraint(
            "length(content_sha256) = 64",
            name="ck_model_cassettes_content_hash_length",
        ),
        sa.CheckConstraint("size_bytes >= 0", name="ck_model_cassettes_size_bytes"),
        sa.CheckConstraint(
            "retention_class IN ('ephemeral','standard','extended')",
            name="ck_model_cassettes_retention_class",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "provider",
            "model",
            "request_hash",
            name="uq_model_cassettes_provider_model_request",
        ),
    )
    op.create_index(
        "ix_model_cassettes_expires_at", "model_cassettes", ["expires_at"]
    )
    op.create_index(
        "ix_model_cassettes_request_hash", "model_cassettes", ["request_hash"]
    )

    op.create_table(
        "model_calls",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("principal_id", sa.String(length=64), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("prompt_hash", sa.String(length=64), nullable=False),
        sa.Column("schema_name", sa.String(length=128), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=True),
        sa.Column("tokens_out", sa.Integer(), nullable=True),
        sa.Column("cost_est", sa.Float(), nullable=True),
        sa.Column("raw_ref", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(prompt_hash) = 64",
            name="ck_model_calls_prompt_hash_length",
        ),
        sa.CheckConstraint(
            "latency_ms IS NULL OR latency_ms >= 0",
            name="ck_model_calls_latency",
        ),
        sa.CheckConstraint(
            "tokens_in IS NULL OR tokens_in >= 0",
            name="ck_model_calls_tokens_in",
        ),
        sa.CheckConstraint(
            "tokens_out IS NULL OR tokens_out >= 0",
            name="ck_model_calls_tokens_out",
        ),
        sa.CheckConstraint(
            "cost_est IS NULL OR cost_est >= 0",
            name="ck_model_calls_cost",
        ),
        sa.ForeignKeyConstraint(["raw_ref"], ["model_cassettes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_model_calls_principal_created",
        "model_calls",
        ["principal_id", "created_at"],
    )
    op.create_index(
        "ix_model_calls_provider_model", "model_calls", ["provider", "model"]
    )
    op.create_index("ix_model_calls_prompt_hash", "model_calls", ["prompt_hash"])
    op.create_index("ix_model_calls_principal_id", "model_calls", ["principal_id"])
    op.create_index("ix_model_calls_raw_ref", "model_calls", ["raw_ref"])


def downgrade() -> None:
    """Drop model calls before the cassette rows they reference."""
    op.drop_index("ix_model_calls_raw_ref", table_name="model_calls")
    op.drop_index("ix_model_calls_principal_id", table_name="model_calls")
    op.drop_index("ix_model_calls_prompt_hash", table_name="model_calls")
    op.drop_index("ix_model_calls_provider_model", table_name="model_calls")
    op.drop_index("ix_model_calls_principal_created", table_name="model_calls")
    op.drop_table("model_calls")
    op.drop_index("ix_model_cassettes_request_hash", table_name="model_cassettes")
    op.drop_index("ix_model_cassettes_expires_at", table_name="model_cassettes")
    op.drop_table("model_cassettes")
