"""Principal-mandatory reads for evidence, chunks, and trial events.

Every public method takes a principal and delegates to PermissionService before
returning content, re-checking authorization on the fetched rows (INV-01/INV-02).
Missing and unauthorized entities are indistinguishable: ``None`` for single
lookups and an empty list for collections.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.domain.ids import PrincipalId
from yourguilty.permissions import PermissionService
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialEventRow
from yourguilty.store.repositories.views import ChunkView, EventView, EvidenceView


class PrincipalScopedRepository:
    """Evidence/chunk/event reads that require a principal and trial context."""

    def __init__(
        self,
        session: Session,
        permissions: PermissionService | None = None,
    ) -> None:
        self._session = session
        self._permissions = permissions if permissions is not None else PermissionService(session)

    # ------------------------------------------------------------------ evidence

    def get_evidence(
        self,
        principal: PrincipalId | str,
        evidence_id: str,
        trial_id: str,
    ) -> EvidenceView | None:
        """Return authorized evidence metadata, or None for missing/unauthorized."""
        if not self._permissions.can_read_evidence(principal, evidence_id, trial_id):
            return None
        row = self._session.get(EvidenceRow, evidence_id)
        if row is None:
            return None
        if not self._permissions.can_read_evidence(principal, row.id, trial_id):
            return None
        return EvidenceView.model_validate(row)

    def list_evidence(
        self,
        principal: PrincipalId | str,
        trial_id: str,
    ) -> list[EvidenceView]:
        """Return only evidence the principal may read, with no withheld counts."""
        allowed = self._permissions.allowed_evidence_ids(principal, trial_id)
        if not allowed:
            return []
        rows = self._session.scalars(
            select(EvidenceRow).where(EvidenceRow.id.in_(allowed)).order_by(EvidenceRow.id)
        )
        return [
            EvidenceView.model_validate(row)
            for row in rows
            if self._permissions.can_read_evidence(principal, row.id, trial_id)
        ]

    # ------------------------------------------------------------------ chunks

    def get_chunk(
        self,
        principal: PrincipalId | str,
        chunk_id: str,
        trial_id: str,
    ) -> ChunkView | None:
        """Return an authorized chunk, or None for missing/unauthorized content."""
        if not self._permissions.can_read_chunk(principal, chunk_id, trial_id):
            return None
        row = self._session.get(ExtractedChunkRow, chunk_id)
        if row is None:
            return None
        evidence_id = self._chunk_evidence_id(row.id)
        if evidence_id is None:
            return None
        if not self._permissions.can_read_chunk(principal, row.id, trial_id):
            return None
        return ChunkView(
            **{
                field: getattr(row, field)
                for field in ChunkView.model_fields
                if field in ExtractedChunkRow.__table__.columns
            },
            evidence_id=evidence_id,
        )

    def list_chunks_for_evidence(
        self,
        principal: PrincipalId | str,
        evidence_id: str,
        trial_id: str,
    ) -> list[ChunkView]:
        """Return authorized chunks of one evidence item (empty when unauthorized)."""
        if not self._permissions.can_read_evidence(principal, evidence_id, trial_id):
            return []
        rows = self._session.scalars(
            select(ExtractedChunkRow)
            .join(DocumentRow, DocumentRow.id == ExtractedChunkRow.document_id)
            .join(EvidenceVersionRow, EvidenceVersionRow.id == DocumentRow.evidence_version_id)
            .where(EvidenceVersionRow.evidence_id == evidence_id)
            .order_by(ExtractedChunkRow.chunk_index)
        )
        views: list[ChunkView] = []
        for row in rows:
            if not self._permissions.can_read_chunk(principal, row.id, trial_id):
                continue
            views.append(
                ChunkView(
                    **{
                        field: getattr(row, field)
                        for field in ChunkView.model_fields
                        if field in ExtractedChunkRow.__table__.columns
                    },
                    evidence_id=evidence_id,
                )
            )
        return views

    # ------------------------------------------------------------------ events

    def get_event(
        self,
        principal: PrincipalId | str,
        event_id: str,
    ) -> EventView | None:
        """Return an authorized trial event, or None for missing/unauthorized."""
        if not self._permissions.can_read_event(principal, event_id):
            return None
        row = self._session.get(TrialEventRow, event_id)
        if row is None:
            return None
        if not self._permissions.can_read_event(principal, row.id):
            return None
        return EventView.model_validate(row)

    def list_events(
        self,
        principal: PrincipalId | str,
        trial_id: str,
        *,
        after_seq: int = 0,
        limit: int | None = None,
    ) -> list[EventView]:
        """Return visible events ordered by seq, optionally after a cursor."""
        if after_seq < 0:
            raise ValueError("after_seq must be >= 0")
        if limit is not None and limit < 0:
            raise ValueError("limit must be >= 0 or None")
        rows = self._session.scalars(
            select(TrialEventRow)
            .where(
                TrialEventRow.trial_id == trial_id,
                TrialEventRow.seq > after_seq,
            )
            .order_by(TrialEventRow.seq)
        )
        views: list[EventView] = []
        for row in rows:
            if not self._permissions.can_read_event(principal, row.id):
                continue
            views.append(EventView.model_validate(row))
            if limit is not None and len(views) >= limit:
                break
        return views

    # ------------------------------------------------------------------ helpers

    def _chunk_evidence_id(self, chunk_id: str) -> str | None:
        return self._session.scalar(
            select(EvidenceRow.id)
            .join(EvidenceVersionRow, EvidenceVersionRow.evidence_id == EvidenceRow.id)
            .join(DocumentRow, DocumentRow.evidence_version_id == EvidenceVersionRow.id)
            .join(ExtractedChunkRow, ExtractedChunkRow.document_id == DocumentRow.id)
            .where(ExtractedChunkRow.id == chunk_id)
        )


def evidence_ids(views: Sequence[EvidenceView]) -> list[str]:
    """Convenience helper for tests and callers that only need ids."""
    return [view.id for view in views]
