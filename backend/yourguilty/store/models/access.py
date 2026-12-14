"""Access-control ORM models: grants, disclosures, submissions, and admissibility."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from yourguilty.store.db import AppBase
from yourguilty.store.models.core import TimestampMixin


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


class EvidenceGrantRow(AppBase):
    """Authoritative principal read-access grant (supports revocation with history)."""

    __tablename__ = "evidence_grants"
    __table_args__ = (
        Index("ix_evidence_grants_principal_evidence", "principal_id", "evidence_id"),
        Index(
            "uq_evidence_grants_active",
            "evidence_id",
            "principal_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
            sqlite_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    granted_by_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class DisclosureEventRow(AppBase):
    """Explicit disclosure event granting access to an opposing side or principal."""

    __tablename__ = "disclosure_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    to_principal_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    ruling_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trial_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class EvidenceSubmissionRow(AppBase, TimestampMixin):
    """Procedural submission of an evidence item for admissibility review."""

    __tablename__ = "evidence_submissions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evidence_id: Mapped[str] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    submitted_by: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    trial_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="submitted", nullable=False)


class AdmissibilityDecisionRow(AppBase):
    """Judicial admissibility ruling independent of visibility grants (ADR-010)."""

    __tablename__ = "admissibility_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    submission_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_submissions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    ruling_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reasoning_ref: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )
