"""Trial ORM models: trials, phases, turns, append-only trial_events, actions, rulings."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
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


class TrialRow(AppBase, TimestampMixin):
    """Trial simulation instance with monotonic state_version."""

    __tablename__ = "trials"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False)
    current_phase: Mapped[str] = mapped_column(
        String(64),
        default="CASE_READY",
        nullable=False,
    )
    state_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, default=dict, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TrialPhaseRow(AppBase):
    """Entered/exited phase history for a trial."""

    __tablename__ = "trial_phases"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trial_id: Mapped[str] = mapped_column(
        ForeignKey("trials.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    phase: Mapped[str] = mapped_column(String(64), nullable=False)
    entered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )
    exited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TrialTurnRow(AppBase):
    """Scheduled deterministic turn with signed token."""

    __tablename__ = "trial_turns"
    __table_args__ = (
        UniqueConstraint("trial_id", "turn_no", name="uq_trial_turns_trial_turn_no"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trial_id: Mapped[str] = mapped_column(
        ForeignKey("trials.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    phase: Mapped[str] = mapped_column(String(64), nullable=False)
    principal_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    turn_no: Mapped[int] = mapped_column(Integer, nullable=False)
    token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class TrialEventRow(AppBase):
    """Append-only authoritative trial event log (INV-04)."""

    __tablename__ = "trial_events"
    __table_args__ = (
        UniqueConstraint("trial_id", "seq", name="uq_trial_events_trial_seq"),
        UniqueConstraint("idempotency_key", name="uq_trial_events_idempotency_key"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trial_id: Mapped[str] = mapped_column(
        ForeignKey("trials.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    principal_scope: Mapped[list[str]] = mapped_column(_JSON_COL, default=list, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, default=dict, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    prev_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


@event.listens_for(TrialEventRow, "before_update")
@event.listens_for(TrialEventRow, "before_delete")
def _reject_trial_event_mutation(_mapper: Any, _connection: Any, _target: Any) -> None:
    """Enforce append-only semantics on trial_events at the ORM layer."""
    raise ValueError("trial_events is append-only; UPDATE and DELETE are forbidden")


class AgentActionRow(AppBase):
    """Proposed agent action bound to a turn and optional model call."""

    __tablename__ = "agent_actions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    turn_id: Mapped[str] = mapped_column(
        ForeignKey("trial_turns.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    principal_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, default=dict, nullable=False)
    model_call_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="proposed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class ValidationRecordRow(AppBase):
    """Per-stage validation outcome recorded by ValidationOrchestrator."""

    __tablename__ = "validation_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    action_id: Mapped[str] = mapped_column(
        ForeignKey("agent_actions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class ObjectionRow(AppBase):
    """Procedural objection raised against a courtroom event."""

    __tablename__ = "objections"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trial_id: Mapped[str] = mapped_column(
        ForeignKey("trials.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    event_id: Mapped[str] = mapped_column(
        ForeignKey("trial_events.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    target_event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    raised_by: Mapped[str] = mapped_column(String(64), nullable=False)
    ground: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class RulingRow(AppBase):
    """Judicial ruling on an objection or procedural matter."""

    __tablename__ = "rulings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trial_id: Mapped[str] = mapped_column(
        ForeignKey("trials.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    objection_id: Mapped[str | None] = mapped_column(
        ForeignKey("objections.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_id: Mapped[str] = mapped_column(
        ForeignKey("trial_events.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    grounds: Mapped[str] = mapped_column(String(64), nullable=False)
    cited_evidence: Mapped[list[dict[str, Any]]] = mapped_column(
        _JSON_COL,
        default=list,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )
