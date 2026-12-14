"""Claim-ledger and timeline ORM models with mandatory labels and provenance."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, validates

from yourguilty.domain.enums import ClaimStatus
from yourguilty.domain.models import AccessLabel
from yourguilty.store.db import AppBase
from yourguilty.store.models.core import TimestampMixin

_JSON_COL = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


def _normalize_label(value: Any) -> dict[str, Any]:
    """Validate a visibility label with the shared domain model and store JSON."""
    label = value if isinstance(value, AccessLabel) else AccessLabel.model_validate(value)
    return label.model_dump(mode="json")


def _normalize_source_ref(value: Any) -> dict[str, Any]:
    """Require a non-empty structured source reference for timeline rows."""
    if not isinstance(value, dict) or not value:
        raise ValueError("source_ref must be a non-empty mapping")
    return value


class ClaimRow(AppBase, TimestampMixin):
    """A recorded assertion with mandatory visibility label and source event."""

    __tablename__ = "claims"
    __table_args__ = (
        Index("ix_claims_case_status", "case_id", "status"),
        CheckConstraint(
            "status IN ('asserted','supported','contradicted','unproven')",
            name="ck_claims_status",
        ),
        CheckConstraint("length(text) > 0", name="ck_claims_text_nonempty"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    trial_id: Mapped[str | None] = mapped_column(
        ForeignKey("trials.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    speaker_principal_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    structured: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, default=dict, nullable=False)
    source_event_id: Mapped[str] = mapped_column(
        ForeignKey("trial_events.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default=ClaimStatus.ASSERTED.value,
        nullable=False,
    )
    label: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)

    @validates("label")
    def _validate_label(self, _key: str, value: Any) -> dict[str, Any]:
        return _normalize_label(value)


class ClaimEvidenceRow(AppBase):
    """Evidence link for a claim with an enum-constrained relation."""

    __tablename__ = "claim_evidence"
    __table_args__ = (
        UniqueConstraint(
            "claim_id",
            "evidence_id",
            "relation",
            name="uq_claim_evidence_claim_evidence_relation",
        ),
        CheckConstraint(
            "relation IN ('supports','contradicts','context')",
            name="ck_claim_evidence_relation",
        ),
        CheckConstraint(
            "assessed_by IN ('rule','llm')",
            name="ck_claim_evidence_assessed_by",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_claim_evidence_confidence",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    claim_id: Mapped[str] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    evidence_id: Mapped[str] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    locator: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    relation: Mapped[str] = mapped_column(String(32), nullable=False)
    assessed_by: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class TimelineEventRow(AppBase):
    """Authorized/observed timeline entry (the hidden truth timeline stays in `truth`)."""

    __tablename__ = "events_timeline"
    __table_args__ = (
        Index("ix_events_timeline_case_original", "case_id", "t_original"),
        CheckConstraint(
            "t_confidence IS NULL OR (t_confidence >= 0 AND t_confidence <= 1)",
            name="ck_events_timeline_confidence",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    t_original: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    t_displayed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    t_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_ref: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    label: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )

    @validates("source_ref")
    def _validate_source_ref(self, _key: str, value: Any) -> dict[str, Any]:
        return _normalize_source_ref(value)

    @validates("label")
    def _validate_label(self, _key: str, value: Any) -> dict[str, Any]:
        return _normalize_label(value)
