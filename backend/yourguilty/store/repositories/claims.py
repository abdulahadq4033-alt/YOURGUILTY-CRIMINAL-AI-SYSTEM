"""Repository layer for Claim Ledger persistence and provenance events (RAG-011).

All raw ORM access for ``claims``, ``claim_evidence``, ``evidence`` case checks,
and append-only ``trial_events`` status-change entries stays in this module.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from yourguilty.store.models.claims import ClaimEvidenceRow, ClaimRow
from yourguilty.store.models.evidence import EvidenceRow
from yourguilty.store.models.trial import TrialEventRow


class ClaimRepository:
    """Persistence helper for claims, evidence links, and status-change events."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_claim(self, claim_id: str) -> ClaimRow | None:
        """Return a claim row by id, or ``None``."""
        return self._session.get(ClaimRow, claim_id)

    def list_claims_for_case(self, case_id: str) -> list[ClaimRow]:
        """Return all claim rows in *case_id* ordered deterministically."""
        stmt = (
            select(ClaimRow)
            .where(ClaimRow.case_id == case_id)
            .order_by(ClaimRow.created_at.asc(), ClaimRow.id.asc())
        )
        return list(self._session.scalars(stmt).all())

    def insert_claim(self, row: ClaimRow) -> ClaimRow:
        """Persist a new claim row without committing."""
        self._session.add(row)
        self._session.flush()
        return row

    def update_claim_status(self, claim_id: str, new_status: str) -> ClaimRow | None:
        """Update a claim's status column without committing."""
        row = self._session.get(ClaimRow, claim_id)
        if row is None:
            return None
        row.status = new_status
        self._session.flush()
        return row

    def get_evidence_case_id(self, evidence_id: str) -> str | None:
        """Return the owning ``case_id`` for an evidence item, or ``None``."""
        return self._session.scalar(
            select(EvidenceRow.case_id).where(EvidenceRow.id == evidence_id)
        )

    def get_link(
        self,
        claim_id: str,
        evidence_id: str,
        relation: str,
    ) -> ClaimEvidenceRow | None:
        """Return an existing claim-evidence link matching the unique key."""
        stmt = select(ClaimEvidenceRow).where(
            ClaimEvidenceRow.claim_id == claim_id,
            ClaimEvidenceRow.evidence_id == evidence_id,
            ClaimEvidenceRow.relation == relation,
        )
        return self._session.scalar(stmt)

    def insert_link(self, row: ClaimEvidenceRow) -> ClaimEvidenceRow:
        """Persist a new claim-evidence link without committing."""
        self._session.add(row)
        self._session.flush()
        return row

    def list_links_for_claim(self, claim_id: str) -> list[ClaimEvidenceRow]:
        """Return all links for a claim in deterministic order."""
        stmt = (
            select(ClaimEvidenceRow)
            .where(ClaimEvidenceRow.claim_id == claim_id)
            .order_by(ClaimEvidenceRow.created_at.asc(), ClaimEvidenceRow.id.asc())
        )
        return list(self._session.scalars(stmt).all())

    def next_event_seq(self, trial_id: str) -> int:
        """Return the next monotonic sequence number for ``trial_events``."""
        current = self._session.scalar(
            select(func.max(TrialEventRow.seq)).where(TrialEventRow.trial_id == trial_id)
        )
        return int(current or 0) + 1

    def get_event_by_idempotency_key(self, idempotency_key: str) -> TrialEventRow | None:
        """Look up an existing trial event by idempotency key."""
        return self._session.scalar(
            select(TrialEventRow).where(TrialEventRow.idempotency_key == idempotency_key)
        )

    def append_trial_event(
        self,
        *,
        event_id: str,
        trial_id: str,
        event_type: str,
        channel: str,
        principal_scope: list[str],
        payload: dict[str, Any],
        idempotency_key: str,
    ) -> TrialEventRow:
        """Append an immutable event row to ``trial_events`` without committing."""
        existing = self.get_event_by_idempotency_key(idempotency_key)
        if existing is not None:
            return existing
        row = TrialEventRow(
            id=event_id,
            trial_id=trial_id,
            seq=self.next_event_seq(trial_id),
            type=event_type,
            channel=channel,
            principal_scope=principal_scope,
            payload=payload,
            idempotency_key=idempotency_key,
        )
        self._session.add(row)
        self._session.flush()
        return row


__all__ = ["ClaimRepository"]
