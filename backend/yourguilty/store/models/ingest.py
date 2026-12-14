"""Durable ingestion job rows for the in-process worker (ING-003)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, validates

from yourguilty.domain.enums import IngestionJobStatus, IngestionStage
from yourguilty.store.db import AppBase
from yourguilty.store.models.core import TimestampMixin

_JSON_COL = JSON().with_variant(JSONB(), "postgresql")


class IngestionJobRow(AppBase, TimestampMixin):
    """One idempotent ingestion stage execution with retry and error audit."""

    __tablename__ = "ingestion_jobs"
    __table_args__ = (
        CheckConstraint(
            "stage IN ('extract','chunk','index')",
            name="ck_ingestion_jobs_stage",
        ),
        CheckConstraint(
            "status IN ('queued','running','succeeded','failed')",
            name="ck_ingestion_jobs_status",
        ),
        CheckConstraint("attempts >= 0", name="ck_ingestion_jobs_attempts"),
        CheckConstraint("max_attempts >= 1", name="ck_ingestion_jobs_max_attempts"),
        CheckConstraint("timeout_seconds > 0", name="ck_ingestion_jobs_timeout"),
        UniqueConstraint("idempotency_key", name="uq_ingestion_jobs_idempotency_key"),
        Index("ix_ingestion_jobs_status_created", "status", "created_at"),
        Index("ix_ingestion_jobs_version_stage", "evidence_version_id", "stage"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    evidence_id: Mapped[str] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    evidence_version_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    handler_name: Mapped[str] = mapped_column(String(64), nullable=False)
    handler_version: Mapped[str] = mapped_column(String(64), nullable=False)
    stage: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        default=IngestionJobStatus.QUEUED.value,
        nullable=False,
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    timeout_seconds: Mapped[float] = mapped_column(Float, default=60.0, nullable=False)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(
        _JSON_COL, nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @validates("stage")
    def _validate_stage(self, _key: str, value: str) -> str:
        try:
            return IngestionStage(value).value
        except ValueError as exc:
            raise ValueError("stage must be one of: extract, chunk, index") from exc

    @validates("status")
    def _validate_status(self, _key: str, value: str) -> str:
        try:
            return IngestionJobStatus(value).value
        except ValueError as exc:
            allowed = ", ".join(item.value for item in IngestionJobStatus)
            raise ValueError(f"status must be one of: {allowed}") from exc

    @validates("attempts")
    def _validate_attempts(self, _key: str, value: int) -> int:
        if value < 0:
            raise ValueError("attempts must be >= 0")
        return value

    @validates("max_attempts")
    def _validate_max_attempts(self, _key: str, value: int) -> int:
        if value < 1:
            raise ValueError("max_attempts must be >= 1")
        return value

    @validates("timeout_seconds")
    def _validate_timeout(self, _key: str, value: float) -> float:
        if value <= 0:
            raise ValueError("timeout_seconds must be > 0")
        return float(value)

    @validates("idempotency_key")
    def _validate_idempotency_key(self, _key: str, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or len(cleaned) > 255:
            raise ValueError("idempotency_key must contain 1..255 characters")
        return cleaned

    @validates("handler_name", "handler_version")
    def _validate_handler_part(self, key: str, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError(f"{key} must not be empty")
        return cleaned

    @validates("result_summary")
    def _validate_result_summary(
        self, _key: str, value: dict[str, Any] | None
    ) -> dict[str, Any] | None:
        if value is None:
            return None
        if not isinstance(value, dict):
            raise ValueError("result_summary must be a dict or None")
        return dict(value)


__all__ = ["IngestionJobRow"]
