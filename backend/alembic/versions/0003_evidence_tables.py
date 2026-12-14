"""Create evidence, evidence_versions (immutable), documents, chunks, and observations.

Revision ID: 0003_evidence_tables
Revises: 0002_core_tables
Create Date: 2026-12-13 22:55:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_evidence_tables"
down_revision: str | Sequence[str] | None = "0002_core_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    """Create evidence tables and immutability trigger on evidence_versions."""
    op.create_table(
        "evidence",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("media_type", sa.String(length=32), nullable=False),
        sa.Column("owner_principal_id", sa.String(length=64), nullable=False),
        sa.Column("current_version_id", sa.String(length=64), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=False),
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
    op.create_index("ix_evidence_case_id", "evidence", ["case_id"], unique=False)
    op.create_index(
        "ix_evidence_owner_principal_id",
        "evidence",
        ["owner_principal_id"],
        unique=False,
    )

    op.create_table(
        "evidence_versions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("evidence_id", sa.String(length=64), nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("file_uri", sa.String(length=1024), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("document_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("clock_offset_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id", "sha256", name="uq_evidence_versions_case_sha256"),
    )
    op.create_index("ix_evidence_versions_case_id", "evidence_versions", ["case_id"], unique=False)
    op.create_index(
        "ix_evidence_versions_evidence_id",
        "evidence_versions",
        ["evidence_id"],
        unique=False,
    )

    # DB-level immutability guard for evidence_versions
    op.execute(
        """
        CREATE OR REPLACE FUNCTION reject_evidence_version_update()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'evidence_versions rows are immutable after creation';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_evidence_versions_immutable
        BEFORE UPDATE ON evidence_versions
        FOR EACH ROW
        EXECUTE FUNCTION reject_evidence_version_update();
        """
    )

    op.create_table(
        "documents",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("evidence_version_id", sa.String(length=64), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("parse_status", sa.String(length=32), nullable=False),
        sa.Column("parser_name", sa.String(length=64), nullable=False),
        sa.Column("parser_version", sa.String(length=64), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["evidence_version_id"],
            ["evidence_versions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_documents_evidence_version_id",
        "documents",
        ["evidence_version_id"],
        unique=False,
    )

    op.create_table(
        "extracted_chunks",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("document_id", sa.String(length=64), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("locator", _JSON_TYPE, nullable=False),
        sa.Column("source_kind", sa.String(length=32), nullable=False),
        sa.Column("extractor", sa.String(length=64), nullable=False),
        sa.Column("extractor_version", sa.String(length=64), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("extracted_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("embedding_ref", sa.String(length=255), nullable=True),
        sa.Column("supersedes_id", sa.String(length=64), nullable=True),
        sa.Column("label", _JSON_TYPE, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["supersedes_id"],
            ["extracted_chunks.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_extracted_chunks_document_chunk",
        "extracted_chunks",
        ["document_id", "chunk_index"],
        unique=False,
    )

    op.create_table(
        "derived_observations",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("evidence_version_id", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("locator", _JSON_TYPE, nullable=False),
        sa.Column("provenance", _JSON_TYPE, nullable=False),
        sa.Column("label", _JSON_TYPE, nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("extracted_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("supersedes_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["evidence_version_id"],
            ["evidence_versions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_id"],
            ["derived_observations.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_derived_observations_evidence_version_id",
        "derived_observations",
        ["evidence_version_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop evidence tables and immutability trigger."""
    op.drop_index("ix_derived_observations_evidence_version_id", table_name="derived_observations")
    op.drop_table("derived_observations")
    op.drop_index("ix_extracted_chunks_document_chunk", table_name="extracted_chunks")
    op.drop_table("extracted_chunks")
    op.drop_index("ix_documents_evidence_version_id", table_name="documents")
    op.drop_table("documents")
    op.execute("DROP TRIGGER IF EXISTS trg_evidence_versions_immutable ON evidence_versions;")
    op.execute("DROP FUNCTION IF EXISTS reject_evidence_version_update();")
    op.drop_index("ix_evidence_versions_evidence_id", table_name="evidence_versions")
    op.drop_index("ix_evidence_versions_case_id", table_name="evidence_versions")
    op.drop_table("evidence_versions")
    op.drop_index("ix_evidence_owner_principal_id", table_name="evidence")
    op.drop_index("ix_evidence_case_id", table_name="evidence")
    op.drop_table("evidence")
