"""Isolated Hidden Truth repository using the ``truth_rw`` role only (TRU-002, INV-03).

This module lives inside ``yourguilty.truth``, which is protected by ``import-linter``
so agent, harness, governance, retrieval, and orchestration packages cannot import it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from yourguilty.domain.enums import Vote
from yourguilty.store.models.truth import (
    BeliefRecordRow,
    EvidenceOriginRow,
    PlantedContradictionRow,
    PublicationLogRow,
    TrueEventRow,
    TruthPackageRow,
)
from yourguilty.truth.schemas import (
    TRUTH_SCHEMA_VERSION,
    BeliefRecord,
    EvidenceOrigin,
    Place,
    PlantedContradiction,
    PublicationLogEntry,
    TravelEdge,
    TrueEvent,
    TruthCharacterProfile,
    TruthPackage,
    TruthRef,
)

REQUIRED_TRUTH_ROLE = "truth_rw"


class TruthPackageConflictError(ValueError):
    """Raised when saving a TruthPackage whose ID or case_id already exists."""


class TruthNotFoundError(LookupError):
    """Raised when a requested TruthPackage does not exist."""


class SealedTruthError(RuntimeError):
    """Raised when attempting to modify or re-seal an already-sealed TruthPackage."""


def _require_aware(dt: datetime, label: str) -> None:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware")


def _as_utc(dt: datetime | None) -> datetime | None:
    """Ensure DB timestamps are tz-aware (SQLite drops tzinfo on DateTime reads)."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None and dt.utcoffset() is not None else dt.replace(tzinfo=UTC)


def _evidence_origin_row_id(truth_package_id: str, evidence_id: str) -> str:
    digest = hashlib.sha256(f"{truth_package_id}:{evidence_id}".encode()).hexdigest()[:32]
    return f"eo_{digest}"


def _serialize_world_metadata(package: TruthPackage) -> dict[str, Any]:
    return {
        "schema_version": package.schema_version,
        "places": [place.model_dump(mode="json") for place in package.places],
        "travel_matrix": [edge.model_dump(mode="json") for edge in package.travel_matrix],
        "characters": [char.model_dump(mode="json") for char in package.characters],
    }


def _row_to_package(
    row: TruthPackageRow,
    events: list[TrueEventRow],
    beliefs: list[BeliefRecordRow],
    origins: list[EvidenceOriginRow],
    contradictions: list[PlantedContradictionRow],
) -> TruthPackage:
    meta = row.world_metadata or {}
    return TruthPackage(
        schema_version=str(meta.get("schema_version", TRUTH_SCHEMA_VERSION)),
        truth_package_id=row.id,
        case_id=row.case_id,
        seed=row.seed,
        generator_version=row.generator_version,
        culprit_character_id=row.culprit_character_id,
        verdict_truth=Vote(row.verdict_truth),
        summary=row.summary,
        places=tuple(Place.model_validate(item) for item in meta.get("places", ())),
        travel_matrix=tuple(
            TravelEdge.model_validate(item) for item in meta.get("travel_matrix", ())
        ),
        characters=tuple(
            TruthCharacterProfile.model_validate(item) for item in meta.get("characters", ())
        ),
        true_events=tuple(
            TrueEvent(
                event_id=ev.id,
                t_start=_as_utc(ev.t_start),  # type: ignore[arg-type]
                t_end=_as_utc(ev.t_end),
                place_id=ev.place_id,
                actors=tuple(ev.actors),
                action=ev.action,
                objects=tuple(ev.objects),
                visible_to_witnesses=tuple(ev.visible_to_witnesses),
            )
            for ev in events
        ),
        belief_records=tuple(
            BeliefRecord(
                belief_id=b.id,
                holder_character_id=b.holder_character_id,
                about_event_ids=tuple(b.about_event_ids),
                content=b.content,
                source=b.source,  # type: ignore[arg-type]
                confidence=b.confidence,  # type: ignore[arg-type]
                relation_to_truth=b.relation_to_truth,  # type: ignore[arg-type]
                motive=b.motive,
                distortion_note=b.distortion_note,
            )
            for b in beliefs
        ),
        evidence_origins=tuple(
            EvidenceOrigin(
                evidence_id=eo.evidence_id,
                origin_event_ids=tuple(eo.origin_event_ids),
                what_it_truly_shows=eo.what_it_truly_shows,
                authenticity=eo.authenticity,  # type: ignore[arg-type]
                reliability=eo.reliability,
                notes=eo.notes,
            )
            for eo in origins
        ),
        planted_contradictions=tuple(
            PlantedContradiction(
                pc_id=pc.id,
                a_ref=TruthRef.model_validate(pc.a_ref),
                b_ref=TruthRef.model_validate(pc.b_ref),
                explanation=pc.explanation,
                resolvable_by=tuple(TruthRef.model_validate(r) for r in pc.resolvable_by),
            )
            for pc in contradictions
        ),
        sealed_at=_as_utc(row.sealed_at),
    )


def _ensure_truth_role(engine: Engine) -> None:
    if engine.dialect.name == "sqlite":
        return
    username = engine.url.username
    if username != REQUIRED_TRUTH_ROLE:
        raise PermissionError(
            f"TruthRepository requires database role '{REQUIRED_TRUTH_ROLE}', "
            f"got '{username or '<none>'}'"
        )


class TruthRepository:
    """Transactional repository over the isolated ``truth`` schema."""

    def __init__(self, session_factory: Callable[[], AbstractContextManager[Session]]) -> None:
        self._session_factory = session_factory

    @classmethod
    def from_engine(cls, engine: Engine) -> TruthRepository:
        """Construct a repository from a ``truth_rw`` engine (refuses other DB roles)."""
        _ensure_truth_role(engine)
        return cls(sessionmaker(bind=engine, expire_on_commit=False))

    def save_truth_package(self, package: TruthPackage) -> str:
        """Persist a full ``TruthPackage`` atomically across the ``truth.*`` tables."""
        with self._session_factory() as session:
            existing = session.execute(
                select(TruthPackageRow).where(
                    (TruthPackageRow.id == package.truth_package_id)
                    | (TruthPackageRow.case_id == package.case_id)
                )
            ).scalar_one_or_none()
            if existing is not None:
                if existing.sealed_at is not None:
                    raise SealedTruthError(
                        f"Truth package '{existing.id}' for case '{existing.case_id}' is sealed"
                    )
                raise TruthPackageConflictError(
                    f"Truth package already exists for id='{package.truth_package_id}' "
                    f"or case_id='{package.case_id}'"
                )

            session.add(
                TruthPackageRow(
                    id=package.truth_package_id,
                    case_id=package.case_id,
                    seed=package.seed,
                    generator_version=package.generator_version,
                    culprit_character_id=package.culprit_character_id,
                    verdict_truth=package.verdict_truth.value,
                    summary=package.summary,
                    world_metadata=_serialize_world_metadata(package),
                    sealed_at=package.sealed_at,
                )
            )
            for ev in package.true_events:
                session.add(
                    TrueEventRow(
                        id=ev.event_id,
                        truth_package_id=package.truth_package_id,
                        t_start=ev.t_start,
                        t_end=ev.t_end,
                        place_id=ev.place_id,
                        actors=list(ev.actors),
                        action=ev.action,
                        objects=list(ev.objects),
                        visible_to_witnesses=list(ev.visible_to_witnesses),
                    )
                )
            for belief in package.belief_records:
                session.add(
                    BeliefRecordRow(
                        id=belief.belief_id,
                        truth_package_id=package.truth_package_id,
                        holder_character_id=belief.holder_character_id,
                        about_event_ids=list(belief.about_event_ids),
                        content=belief.content,
                        source=belief.source,
                        confidence=belief.confidence,
                        relation_to_truth=belief.relation_to_truth,
                        motive=belief.motive,
                        distortion_note=belief.distortion_note,
                    )
                )
            for origin in package.evidence_origins:
                session.add(
                    EvidenceOriginRow(
                        id=_evidence_origin_row_id(package.truth_package_id, origin.evidence_id),
                        truth_package_id=package.truth_package_id,
                        evidence_id=origin.evidence_id,
                        origin_event_ids=list(origin.origin_event_ids),
                        what_it_truly_shows=origin.what_it_truly_shows,
                        authenticity=origin.authenticity,
                        reliability=origin.reliability,
                        notes=origin.notes,
                    )
                )
            for pc in package.planted_contradictions:
                session.add(
                    PlantedContradictionRow(
                        id=pc.pc_id,
                        truth_package_id=package.truth_package_id,
                        a_ref=pc.a_ref.model_dump(mode="json"),
                        b_ref=pc.b_ref.model_dump(mode="json"),
                        explanation=pc.explanation,
                        resolvable_by=[ref.model_dump(mode="json") for ref in pc.resolvable_by],
                    )
                )
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise TruthPackageConflictError(
                    f"Integrity conflict saving truth package '{package.truth_package_id}'"
                ) from exc
            return package.truth_package_id

    def _load_package(self, session: Session, row: TruthPackageRow | None) -> TruthPackage | None:
        if row is None:
            return None
        events = list(
            session.execute(
                select(TrueEventRow)
                .where(TrueEventRow.truth_package_id == row.id)
                .order_by(TrueEventRow.t_start, TrueEventRow.id)
            ).scalars()
        )
        beliefs = list(
            session.execute(
                select(BeliefRecordRow)
                .where(BeliefRecordRow.truth_package_id == row.id)
                .order_by(BeliefRecordRow.id)
            ).scalars()
        )
        origins = list(
            session.execute(
                select(EvidenceOriginRow)
                .where(EvidenceOriginRow.truth_package_id == row.id)
                .order_by(EvidenceOriginRow.evidence_id)
            ).scalars()
        )
        contradictions = list(
            session.execute(
                select(PlantedContradictionRow)
                .where(PlantedContradictionRow.truth_package_id == row.id)
                .order_by(PlantedContradictionRow.id)
            ).scalars()
        )
        return _row_to_package(row, events, beliefs, origins, contradictions)

    def get_truth_package(self, case_id: str) -> TruthPackage | None:
        """Load the Hidden Truth package for ``case_id``, or ``None`` if absent."""
        with self._session_factory() as session:
            row = session.execute(
                select(TruthPackageRow).where(TruthPackageRow.case_id == case_id)
            ).scalar_one_or_none()
            return self._load_package(session, row)

    def get_truth_package_by_id(self, truth_package_id: str) -> TruthPackage | None:
        """Load a Hidden Truth package by ``truth_package_id``, or ``None`` if absent."""
        with self._session_factory() as session:
            row = session.get(TruthPackageRow, truth_package_id)
            return self._load_package(session, row)

    def seal_truth_package(self, truth_package_id: str, sealed_at: datetime) -> TruthPackage:
        """Seal an unsealed truth package; raises ``SealedTruthError`` if already sealed."""
        _require_aware(sealed_at, "sealed_at")
        with self._session_factory() as session:
            row = session.get(TruthPackageRow, truth_package_id)
            if row is None:
                raise TruthNotFoundError(f"Truth package '{truth_package_id}' not found")
            if row.sealed_at is not None:
                raise SealedTruthError(f"Truth package '{truth_package_id}' is already sealed")
            row.sealed_at = sealed_at
            session.commit()
            loaded = self._load_package(session, row)
            assert loaded is not None
            return loaded

    def record_publication(self, entry: PublicationLogEntry) -> PublicationLogEntry:
        """Append a bundle publication record to ``truth.publication_log``."""
        with self._session_factory() as session:
            pkg = session.get(TruthPackageRow, entry.truth_package_id)
            if pkg is None:
                raise TruthNotFoundError(f"Truth package '{entry.truth_package_id}' not found")
            session.add(
                PublicationLogRow(
                    id=entry.publication_id,
                    truth_package_id=entry.truth_package_id,
                    bundle_sha256=entry.bundle_sha256,
                    published_items=dict(entry.published_items),
                    published_at=entry.published_at,
                )
            )
            try:
                session.commit()
            except IntegrityError as exc:
                session.rollback()
                raise TruthPackageConflictError(
                    f"Publication log entry '{entry.publication_id}' already exists"
                ) from exc
            return entry

    def list_publications(self, truth_package_id: str) -> list[PublicationLogEntry]:
        """Return publication log entries for ``truth_package_id`` ordered chronologically."""
        with self._session_factory() as session:
            rows = list(
                session.execute(
                    select(PublicationLogRow)
                    .where(PublicationLogRow.truth_package_id == truth_package_id)
                    .order_by(PublicationLogRow.published_at, PublicationLogRow.id)
                ).scalars()
            )
            return [
                PublicationLogEntry(
                    publication_id=row.id,
                    truth_package_id=row.truth_package_id,
                    bundle_sha256=row.bundle_sha256,
                    published_items=dict(row.published_items),
                    published_at=_as_utc(row.published_at),  # type: ignore[arg-type]
                )
                for row in rows
            ]


__all__ = [
    "REQUIRED_TRUTH_ROLE",
    "SealedTruthError",
    "TruthNotFoundError",
    "TruthPackageConflictError",
    "TruthRepository",
]
