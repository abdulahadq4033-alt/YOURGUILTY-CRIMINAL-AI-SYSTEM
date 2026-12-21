"""Repository queries for label-driven chunk indexing (RAG-005).

Raw evidence, document, and chunk ORM access stays inside the repository layer.
Active-generation filtering excludes chunks referenced by ``supersedes_id`` so
indexing never re-embeds or surfaces superseded generations (ING-006).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)


@dataclass(frozen=True, slots=True)
class IndexableChunk:
    """Active extracted chunk joined with the metadata needed for indexing."""

    chunk_id: str
    case_id: str
    evidence_id: str
    evidence_version_id: str
    document_id: str
    chunk_index: int
    text: str
    locator: dict[str, Any]
    source_kind: str
    source_type: str
    extractor: str
    extractor_version: str
    confidence: float | None
    extracted_ts: datetime
    label: Any
    supersedes_id: str | None
    embedding_ref: str | None


class IndexingRepository:
    """Database access for chunk indexing and supersession cleanup."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_evidence_case_id(self, evidence_id: str) -> str | None:
        """Return the owning ``case_id`` for an evidence item, or ``None``."""
        stmt = select(EvidenceRow.case_id).where(EvidenceRow.id == evidence_id)
        return self._session.execute(stmt).scalar_one_or_none()

    def load_current_chunks_for_evidence(self, evidence_id: str) -> list[IndexableChunk]:
        """Return unsuperseded chunks for one evidence item in deterministic order."""
        superseded_ids = (
            select(ExtractedChunkRow.supersedes_id)
            .join(DocumentRow, ExtractedChunkRow.document_id == DocumentRow.id)
            .join(
                EvidenceVersionRow,
                DocumentRow.evidence_version_id == EvidenceVersionRow.id,
            )
            .where(
                EvidenceVersionRow.evidence_id == evidence_id,
                ExtractedChunkRow.supersedes_id.is_not(None),
            )
        )
        stmt = (
            select(
                ExtractedChunkRow,
                DocumentRow.id,
                EvidenceVersionRow.id,
                EvidenceRow.case_id,
                EvidenceRow.kind,
            )
            .join(DocumentRow, ExtractedChunkRow.document_id == DocumentRow.id)
            .join(
                EvidenceVersionRow,
                DocumentRow.evidence_version_id == EvidenceVersionRow.id,
            )
            .join(EvidenceRow, EvidenceVersionRow.evidence_id == EvidenceRow.id)
            .where(
                EvidenceRow.id == evidence_id,
                ExtractedChunkRow.id.not_in(superseded_ids),
            )
            .order_by(
                DocumentRow.id.asc(),
                ExtractedChunkRow.chunk_index.asc(),
                ExtractedChunkRow.id.asc(),
            )
        )
        rows = self._session.execute(stmt).all()
        return [
            IndexableChunk(
                chunk_id=chunk.id,
                case_id=case_id,
                evidence_id=evidence_id,
                evidence_version_id=evidence_version_id,
                document_id=document_id,
                chunk_index=chunk.chunk_index,
                text=chunk.text,
                locator=dict(chunk.locator),
                source_kind=chunk.source_kind,
                source_type=evidence_kind,
                extractor=chunk.extractor,
                extractor_version=chunk.extractor_version,
                confidence=chunk.confidence,
                extracted_ts=chunk.extracted_ts,
                label=chunk.label,
                supersedes_id=chunk.supersedes_id,
                embedding_ref=chunk.embedding_ref,
            )
            for chunk, document_id, evidence_version_id, case_id, evidence_kind in rows
        ]

    def list_superseded_chunk_ids_for_evidence(self, evidence_id: str) -> list[str]:
        """Return chunk IDs that have been superseded for one evidence item."""
        stmt = (
            select(ExtractedChunkRow.supersedes_id)
            .join(DocumentRow, ExtractedChunkRow.document_id == DocumentRow.id)
            .join(
                EvidenceVersionRow,
                DocumentRow.evidence_version_id == EvidenceVersionRow.id,
            )
            .where(
                EvidenceVersionRow.evidence_id == evidence_id,
                ExtractedChunkRow.supersedes_id.is_not(None),
            )
            .distinct()
            .order_by(ExtractedChunkRow.supersedes_id.asc())
        )
        return [chunk_id for chunk_id in self._session.execute(stmt).scalars().all() if chunk_id]

    def list_all_chunk_ids_for_evidence(self, evidence_id: str) -> list[str]:
        """Return every chunk ID (current and superseded) belonging to an evidence item."""
        stmt = (
            select(ExtractedChunkRow.id)
            .join(DocumentRow, ExtractedChunkRow.document_id == DocumentRow.id)
            .join(
                EvidenceVersionRow,
                DocumentRow.evidence_version_id == EvidenceVersionRow.id,
            )
            .where(EvidenceVersionRow.evidence_id == evidence_id)
            .order_by(ExtractedChunkRow.id.asc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def set_chunk_embedding_ref(self, chunk_id: str, embedding_ref: str) -> None:
        """Record the Qdrant point reference for an indexed chunk without committing."""
        chunk = self._session.get(ExtractedChunkRow, chunk_id)
        if chunk is not None:
            chunk.embedding_ref = embedding_ref
            self._session.flush()


__all__ = ["IndexableChunk", "IndexingRepository"]
