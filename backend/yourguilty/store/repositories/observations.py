"""Persistence and metadata lookups for derived observations (ING-009).

Raw evidence, chunk, and observation ORM access stays inside the repository
layer (DB-009). Provenance helpers delegate persistence and metadata traversal
queries here instead of touching protected rows directly. Metadata returned by
this module never includes observation text or chunk text.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.domain.models import Observation
from yourguilty.store.models.evidence import (
    DerivedObservationRow,
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)


class ObservationRepositoryError(ValueError):
    """Invalid observation persistence input or stored observation payload."""


@dataclass(frozen=True)
class ArtifactMetadata:
    """Metadata-only description of one provenance artifact (no content/text)."""

    node_id: str
    kind: str
    metadata: dict[str, Any]


def _iso(value: datetime | None) -> str | None:
    """Return an ISO-8601 string for JSON-safe metadata."""
    return value.isoformat() if isinstance(value, datetime) else None


def _as_dict(value: Any) -> dict[str, Any]:
    """Return a JSON-column mapping as a plain dict."""
    return dict(value) if isinstance(value, Mapping) else {}


class ObservationRepository:
    """Persistence and metadata access for derived observations and provenance."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # ------------------------------------------------------------- observations

    def insert_observation(self, observation: Observation) -> Observation:
        """Validate and insert one derived observation row without committing."""
        if not isinstance(observation, Observation):
            raise TypeError("observation must be an Observation")

        existing = self._session.get(DerivedObservationRow, observation.observation_id)
        if existing is not None:
            raise ObservationRepositoryError(
                f"observation already exists: {observation.observation_id}"
            )
        version = self._session.get(EvidenceVersionRow, observation.evidence_version_id)
        if version is None:
            raise ObservationRepositoryError("evidence version does not exist")
        if observation.supersedes_id is not None:
            if observation.supersedes_id == observation.observation_id:
                raise ObservationRepositoryError("an observation cannot supersede itself")
            superseded = self._session.get(DerivedObservationRow, observation.supersedes_id)
            if superseded is None:
                raise ObservationRepositoryError("superseded observation does not exist")
            if superseded.evidence_version_id != observation.evidence_version_id:
                raise ObservationRepositoryError(
                    "superseded observation must belong to the same evidence version"
                )

        row = DerivedObservationRow(
            id=observation.observation_id,
            evidence_version_id=observation.evidence_version_id,
            kind=observation.kind,
            content=observation.text,
            locator=observation.locator.model_dump(mode="json", exclude_none=True),
            provenance=observation.provenance.model_dump(mode="json"),
            label=observation.label.model_dump(mode="json"),
            confidence=observation.confidence,
            extracted_ts=observation.extracted_ts,
            supersedes_id=observation.supersedes_id,
        )
        self._session.add(row)
        self._session.flush()
        return observation

    def get_observation(self, observation_id: str) -> Observation | None:
        """Load one observation as a validated domain object, or None when missing."""
        if not isinstance(observation_id, str) or not observation_id:
            return None
        row = self._session.get(DerivedObservationRow, observation_id)
        if row is None:
            return None
        return self._observation_from_row(row)

    @staticmethod
    def _observation_from_row(row: DerivedObservationRow) -> Observation:
        """Validate a stored observation row into the pure domain model."""
        try:
            return Observation.model_validate(
                {
                    "observation_id": row.id,
                    "evidence_version_id": row.evidence_version_id,
                    "kind": row.kind,
                    "text": row.content,
                    "locator": row.locator,
                    "provenance": row.provenance,
                    "label": row.label,
                    "confidence": row.confidence,
                    "extracted_ts": row.extracted_ts,
                    "supersedes_id": row.supersedes_id,
                }
            )
        except (ValidationError, TypeError, ValueError) as exc:
            raise ObservationRepositoryError(
                f"Invalid stored observation {row.id!r}: {exc}"
            ) from exc

    # -------------------------------------------------------------- provenance

    def get_observation_metadata(self, observation_id: str) -> ArtifactMetadata | None:
        """Return metadata-only observation fields (never ``content``)."""
        if not isinstance(observation_id, str) or not observation_id:
            return None
        record = self._session.execute(
            select(
                DerivedObservationRow.id,
                DerivedObservationRow.evidence_version_id,
                DerivedObservationRow.kind,
                DerivedObservationRow.locator,
                DerivedObservationRow.provenance,
                DerivedObservationRow.label,
                DerivedObservationRow.confidence,
                DerivedObservationRow.extracted_ts,
                DerivedObservationRow.supersedes_id,
            ).where(DerivedObservationRow.id == observation_id)
        ).first()
        if record is None:
            return None
        (
            obs_id,
            version_id,
            kind,
            locator,
            provenance,
            label,
            confidence,
            extracted_ts,
            supersedes_id,
        ) = record
        prov = _as_dict(provenance)
        raw_inputs = prov.get("inputs", [])
        inputs = [str(item) for item in raw_inputs] if isinstance(raw_inputs, list | tuple) else []
        metadata: dict[str, Any] = {
            "evidence_version_id": version_id,
            "observation_kind": kind,
            "locator": _as_dict(locator),
            "label": _as_dict(label),
            "confidence": confidence,
            "extracted_ts": _iso(extracted_ts),
            "supersedes_id": supersedes_id,
            "source_evidence_version_id": prov.get("source_evidence_version_id"),
            "inputs": inputs,
            "provenance": prov,
        }
        return ArtifactMetadata(node_id=obs_id, kind="observation", metadata=metadata)

    def list_superseding_observation_ids(self, observation_id: str) -> tuple[str, ...]:
        """Return ids of observations that supersede ``observation_id``."""
        rows = self._session.scalars(
            select(DerivedObservationRow.id)
            .where(DerivedObservationRow.supersedes_id == observation_id)
            .order_by(DerivedObservationRow.created_at, DerivedObservationRow.id)
        )
        return tuple(rows)

    def get_artifact_metadata(self, artifact_id: str) -> ArtifactMetadata | None:
        """Resolve an artifact id to metadata-only provenance node data."""
        if not isinstance(artifact_id, str) or not artifact_id:
            return None
        if artifact_id.startswith("evv_"):
            return self._get_evidence_version_metadata(artifact_id)
        if artifact_id.startswith("ev_"):
            return self._get_evidence_metadata(artifact_id)
        if artifact_id.startswith("doc_"):
            return self._get_document_metadata(artifact_id)
        if artifact_id.startswith("chk_"):
            return self._get_chunk_metadata(artifact_id)
        if artifact_id.startswith("obs_"):
            return self.get_observation_metadata(artifact_id)
        return None

    def _get_evidence_version_metadata(self, version_id: str) -> ArtifactMetadata | None:
        record = self._session.execute(
            select(
                EvidenceVersionRow.id,
                EvidenceVersionRow.evidence_id,
                EvidenceVersionRow.case_id,
                EvidenceVersionRow.sha256,
                EvidenceVersionRow.file_uri,
                EvidenceVersionRow.size_bytes,
                EvidenceVersionRow.recorded_at,
                EvidenceVersionRow.document_created_at,
                EvidenceVersionRow.uploaded_at,
                EvidenceVersionRow.clock_offset_note,
            ).where(EvidenceVersionRow.id == version_id)
        ).first()
        if record is None:
            return None
        (
            row_id,
            evidence_id,
            case_id,
            sha256,
            file_uri,
            size_bytes,
            recorded_at,
            document_created_at,
            uploaded_at,
            clock_offset_note,
        ) = record
        return ArtifactMetadata(
            node_id=row_id,
            kind="evidence_version",
            metadata={
                "evidence_id": evidence_id,
                "case_id": case_id,
                "sha256": sha256,
                "file_uri": file_uri,
                "size_bytes": size_bytes,
                "recorded_at": _iso(recorded_at),
                "document_created_at": _iso(document_created_at),
                "uploaded_at": _iso(uploaded_at),
                "clock_offset_note": clock_offset_note,
            },
        )

    def _get_evidence_metadata(self, evidence_id: str) -> ArtifactMetadata | None:
        record = self._session.execute(
            select(
                EvidenceRow.id,
                EvidenceRow.case_id,
                EvidenceRow.kind,
                EvidenceRow.title,
                EvidenceRow.media_type,
                EvidenceRow.owner_principal_id,
                EvidenceRow.current_version_id,
                EvidenceRow.created_by,
            ).where(EvidenceRow.id == evidence_id)
        ).first()
        if record is None:
            return None
        (
            row_id,
            case_id,
            kind,
            title,
            media_type,
            owner_principal_id,
            current_version_id,
            created_by,
        ) = record
        return ArtifactMetadata(
            node_id=row_id,
            kind="evidence",
            metadata={
                "case_id": case_id,
                "evidence_kind": kind,
                "title": title,
                "media_type": media_type,
                "owner_principal_id": owner_principal_id,
                "current_version_id": current_version_id,
                "created_by": created_by,
            },
        )

    def _get_document_metadata(self, document_id: str) -> ArtifactMetadata | None:
        record = self._session.execute(
            select(
                DocumentRow.id,
                DocumentRow.evidence_version_id,
                DocumentRow.page_count,
                DocumentRow.parse_status,
                DocumentRow.parser_name,
                DocumentRow.parser_version,
            ).where(DocumentRow.id == document_id)
        ).first()
        if record is None:
            return None
        (
            row_id,
            evidence_version_id,
            page_count,
            parse_status,
            parser_name,
            parser_version,
        ) = record
        return ArtifactMetadata(
            node_id=row_id,
            kind="document",
            metadata={
                "evidence_version_id": evidence_version_id,
                "page_count": page_count,
                "parse_status": parse_status,
                "parser_name": parser_name,
                "parser_version": parser_version,
            },
        )

    def _get_chunk_metadata(self, chunk_id: str) -> ArtifactMetadata | None:
        record = self._session.execute(
            select(
                ExtractedChunkRow.id,
                ExtractedChunkRow.document_id,
                ExtractedChunkRow.chunk_index,
                ExtractedChunkRow.locator,
                ExtractedChunkRow.source_kind,
                ExtractedChunkRow.extractor,
                ExtractedChunkRow.extractor_version,
                ExtractedChunkRow.confidence,
                ExtractedChunkRow.extracted_ts,
                ExtractedChunkRow.supersedes_id,
                ExtractedChunkRow.label,
                DocumentRow.evidence_version_id,
                EvidenceVersionRow.evidence_id,
            )
            .join(DocumentRow, DocumentRow.id == ExtractedChunkRow.document_id)
            .join(EvidenceVersionRow, EvidenceVersionRow.id == DocumentRow.evidence_version_id)
            .where(ExtractedChunkRow.id == chunk_id)
        ).first()
        if record is None:
            return None
        (
            row_id,
            document_id,
            chunk_index,
            locator,
            source_kind,
            extractor,
            extractor_version,
            confidence,
            extracted_ts,
            supersedes_id,
            label,
            evidence_version_id,
            evidence_id,
        ) = record
        return ArtifactMetadata(
            node_id=row_id,
            kind="chunk",
            metadata={
                "document_id": document_id,
                "evidence_version_id": evidence_version_id,
                "evidence_id": evidence_id,
                "chunk_index": chunk_index,
                "locator": _as_dict(locator),
                "source_kind": source_kind,
                "extractor": extractor,
                "extractor_version": extractor_version,
                "confidence": confidence,
                "extracted_ts": _iso(extracted_ts),
                "supersedes_id": supersedes_id,
                "label": _as_dict(label),
            },
        )


__all__ = [
    "ArtifactMetadata",
    "ObservationRepository",
    "ObservationRepositoryError",
]
