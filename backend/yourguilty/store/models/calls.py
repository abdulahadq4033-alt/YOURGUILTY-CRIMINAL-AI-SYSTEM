"""Model-call audit rows and restricted cassette blob references (DB-013).

``model_calls`` never stores prompt or response text: it stores SHA-256 hashes and
an optional ``raw_ref`` pointing at a row in ``model_cassettes``. The cassette row
itself stores only metadata plus a ``storage_uri`` under restricted storage; the
raw request/response bytes live outside the database (INV-07, INV-09).
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, validates

from yourguilty.domain.enums import RetentionClass
from yourguilty.store.db import AppBase

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_PUBLIC_URL_PREFIXES = ("http://", "https://")


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


def _normalize_sha256(value: str, field_name: str) -> str:
    """Validate and normalize a lowercase SHA-256 hex digest."""
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a hex string")
    cleaned = value.strip().lower()
    if not _SHA256_RE.match(cleaned):
        raise ValueError(f"{field_name} must be a 64-character lowercase SHA-256 hex digest")
    return cleaned


class ModelCassetteRow(AppBase):
    """Metadata for one raw model request/response pair stored in restricted storage."""

    __tablename__ = "model_cassettes"
    __table_args__ = (
        UniqueConstraint(
            "provider",
            "model",
            "request_hash",
            name="uq_model_cassettes_provider_model_request",
        ),
        CheckConstraint(
            "length(request_hash) = 64",
            name="ck_model_cassettes_request_hash_length",
        ),
        CheckConstraint(
            "length(response_hash) = 64",
            name="ck_model_cassettes_response_hash_length",
        ),
        CheckConstraint(
            "length(content_sha256) = 64",
            name="ck_model_cassettes_content_hash_length",
        ),
        CheckConstraint("size_bytes >= 0", name="ck_model_cassettes_size_bytes"),
        CheckConstraint(
            "retention_class IN ('ephemeral','standard','extended')",
            name="ck_model_cassettes_retention_class",
        ),
        Index("ix_model_cassettes_expires_at", "expires_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    response_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    media_type: Mapped[str] = mapped_column(
        String(64), default="application/json", nullable=False
    )
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retention_class: Mapped[str] = mapped_column(
        String(16), default=RetentionClass.STANDARD.value, nullable=False
    )
    contains_private_content: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @validates("request_hash", "response_hash", "content_sha256")
    def _validate_hash(self, key: str, value: str) -> str:
        return _normalize_sha256(value, key)

    @validates("storage_uri")
    def _validate_storage_uri(self, _key: str, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("storage_uri must not be empty")
        if cleaned.lower().startswith(_PUBLIC_URL_PREFIXES):
            raise ValueError(
                "Cassette content must live in restricted storage, not a public URL"
            )
        return cleaned

    @validates("retention_class")
    def _validate_retention_class(self, _key: str, value: str) -> str:
        try:
            return RetentionClass(value).value
        except ValueError as exc:
            allowed = ", ".join(item.value for item in RetentionClass)
            raise ValueError(f"retention_class must be one of: {allowed}") from exc

    @validates("size_bytes")
    def _validate_size_bytes(self, _key: str, value: int) -> int:
        if value < 0:
            raise ValueError("size_bytes must be >= 0")
        return value


class ModelCallRow(AppBase):
    """Audit row for one model invocation: hashes and metrics, never raw text."""

    __tablename__ = "model_calls"
    __table_args__ = (
        CheckConstraint(
            "length(prompt_hash) = 64",
            name="ck_model_calls_prompt_hash_length",
        ),
        CheckConstraint(
            "latency_ms IS NULL OR latency_ms >= 0",
            name="ck_model_calls_latency",
        ),
        CheckConstraint(
            "tokens_in IS NULL OR tokens_in >= 0",
            name="ck_model_calls_tokens_in",
        ),
        CheckConstraint(
            "tokens_out IS NULL OR tokens_out >= 0",
            name="ck_model_calls_tokens_out",
        ),
        CheckConstraint(
            "cost_est IS NULL OR cost_est >= 0",
            name="ck_model_calls_cost",
        ),
        Index("ix_model_calls_principal_created", "principal_id", "created_at"),
        Index("ix_model_calls_provider_model", "provider", "model"),
        Index("ix_model_calls_prompt_hash", "prompt_hash"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    principal_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_out: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_est: Mapped[float | None] = mapped_column(Float, nullable=True)
    raw_ref: Mapped[str | None] = mapped_column(
        ForeignKey("model_cassettes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )

    @validates("prompt_hash")
    def _validate_prompt_hash(self, _key: str, value: str) -> str:
        return _normalize_sha256(value, "prompt_hash")

    @validates("latency_ms", "tokens_in", "tokens_out")
    def _validate_non_negative_int(self, key: str, value: int | None) -> int | None:
        if value is not None and value < 0:
            raise ValueError(f"{key} must be >= 0")
        return value

    @validates("cost_est")
    def _validate_cost(self, _key: str, value: float | None) -> float | None:
        if value is not None and value < 0:
            raise ValueError("cost_est must be >= 0")
        return value
