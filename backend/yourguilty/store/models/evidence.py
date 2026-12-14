"""Evidence ORM models: evidence, immutable versions, documents, chunks, and observations."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from yourguilty.store.db import AppBase
from yourguilty.store.models.core import TimestampMixin

_JSON_COL = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


class EvidenceRow(AppBase, TimestampMixin):
    """Logical evidence item belonging to a case."""

    __tablename__ = "evidence"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    media_type: Mapped[str] = mapped_column(String(32), nullable=False)
    owner_principal_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    current_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)


class EvidenceVersionRow(AppBase):
    """Immutable binary/source version of an evidence item with separate timestamps."""

    __tablename__ = "evidence_versions"
    __table_args__ = (
        UniqueConstraint("case_id", "sha256", name="uq_evidence_versions_case_sha256"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)

    # Separate timestamp columns (never conflated per EVIDENCE_PROVENANCE.md)
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    document_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        nullable=False,
    )
    clock_offset_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


@event.listens_for(EvidenceVersionRow, "before_update")
def _reject_evidence_version_update(_mapper: Any, _connection: Any, _target: Any) -> None:
    """Enforce immutability of evidence_versions rows at the ORM layer."""
    raise ValueError("evidence_versions rows are immutable after creation")


class DocumentRow(AppBase, TimestampMixin):
    """Parsed document record linked to a specific evidence version."""

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_version_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    parse_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    parser_name: Mapped[str] = mapped_column(String(64), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(64), nullable=False)


class ExtractedChunkRow(AppBase):
    """Chunk extracted from a parsed document with locator, provenance, and label."""

    __tablename__ = "extracted_chunks"
    __table_args__ = (
        Index("ix_extracted_chunks_document_chunk", "document_id", "chunk_index"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    locator: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    extractor: Mapped[str] = mapped_column(String(64), nullable=False)
    extractor_version: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    extracted_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    embedding_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    supersedes_id: Mapped[str | None] = mapped_column(
        ForeignKey("extracted_chunks.id", ondelete="SET NULL"),
        nullable=True,
    )
    label: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class DerivedObservationRow(AppBase):
    """Derived observation (OCR, image caption, ASR segment) with provenance and label."""

    __tablename__ = "derived_observations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_version_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    locator: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    provenance: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    label: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    extracted_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    supersedes_id: Mapped[str | None] = mapped_column(
        ForeignKey("derived_observations.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )
