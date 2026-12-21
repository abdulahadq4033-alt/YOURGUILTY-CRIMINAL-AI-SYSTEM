"""Isolated Hidden Truth ORM models in the `truth` schema (TruthBase)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from yourguilty.store.db import TruthBase

_JSON_COL = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(UTC)


class TruthPackageRow(TruthBase):
    """Top-level hidden ground truth package for a fictional case."""

    __tablename__ = "truth_packages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    generator_version: Mapped[str] = mapped_column(String(64), nullable=False)
    culprit_character_id: Mapped[str] = mapped_column(String(64), nullable=False)
    verdict_truth: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    world_metadata: Mapped[dict[str, Any]] = mapped_column(
        _JSON_COL,
        default=dict,
        nullable=False,
    )
    sealed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )


class TrueEventRow(TruthBase):
    """Objective ground-truth timeline event (never exposed to ordinary agents)."""

    __tablename__ = "true_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    truth_package_id: Mapped[str] = mapped_column(
        ForeignKey("truth.truth_packages.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    t_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    t_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    place_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actors: Mapped[list[str]] = mapped_column(_JSON_COL, default=list, nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    objects: Mapped[list[str]] = mapped_column(_JSON_COL, default=list, nullable=False)
    visible_to_witnesses: Mapped[list[str]] = mapped_column(
        _JSON_COL,
        default=list,
        nullable=False,
    )


class BeliefRecordRow(TruthBase):
    """Hidden truth model of a character's belief and its relation to truth."""

    __tablename__ = "belief_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    truth_package_id: Mapped[str] = mapped_column(
        ForeignKey("truth.truth_packages.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    holder_character_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    about_event_ids: Mapped[list[str]] = mapped_column(_JSON_COL, default=list, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[str] = mapped_column(String(32), nullable=False)
    relation_to_truth: Mapped[str] = mapped_column(String(32), nullable=False)
    motive: Mapped[str | None] = mapped_column(Text, nullable=True)
    distortion_note: Mapped[str | None] = mapped_column(Text, nullable=True)


class EvidenceOriginRow(TruthBase):
    """Hidden authenticity and reliability metadata for an evidence item."""

    __tablename__ = "evidence_origins"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    truth_package_id: Mapped[str] = mapped_column(
        ForeignKey("truth.truth_packages.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    evidence_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    origin_event_ids: Mapped[list[str]] = mapped_column(_JSON_COL, default=list, nullable=False)
    what_it_truly_shows: Mapped[str] = mapped_column(Text, nullable=False)
    authenticity: Mapped[str] = mapped_column(String(32), nullable=False)
    reliability: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class PlantedContradictionRow(TruthBase):
    """Planted contradiction in the case bundle for solvability and evaluation."""

    __tablename__ = "planted_contradictions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    truth_package_id: Mapped[str] = mapped_column(
        ForeignKey("truth.truth_packages.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    a_ref: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    b_ref: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    resolvable_by: Mapped[list[dict[str, Any]]] = mapped_column(
        _JSON_COL,
        default=list,
        nullable=False,
    )


class PublicationLogRow(TruthBase):
    """Audit log of Truth Engine case bundle publications and hashes."""

    __tablename__ = "publication_log"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    truth_package_id: Mapped[str] = mapped_column(
        ForeignKey("truth.truth_packages.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    bundle_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    published_items: Mapped[dict[str, Any]] = mapped_column(_JSON_COL, default=dict, nullable=False)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        server_default=func.now(),
        nullable=False,
    )
