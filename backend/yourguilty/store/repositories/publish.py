"""Write-side repository helpers for publishing bundle evidence and initial grants."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.store.models.access import EvidenceGrantRow
from yourguilty.store.models.evidence import EvidenceRow


def ensure_evidence_item(
    session: Session,
    *,
    evidence_id: str,
    case_id: str,
    kind: str,
    title: str,
    media_type: str,
    owner_principal_id: str,
    created_by: str,
) -> bool:
    """Insert an evidence metadata row if absent; return ``True`` when inserted."""
    if session.get(EvidenceRow, evidence_id) is not None:
        return False
    session.add(
        EvidenceRow(
            id=evidence_id,
            case_id=case_id,
            kind=kind,
            title=title,
            media_type=media_type,
            owner_principal_id=owner_principal_id,
            current_version_id=None,
            created_by=created_by,
        )
    )
    return True


def ensure_active_grant(
    session: Session,
    *,
    grant_id: str,
    evidence_id: str,
    principal_id: str,
) -> bool:
    """Insert an active principal read grant if absent; return ``True`` when inserted."""
    existing = session.execute(
        select(EvidenceGrantRow).where(
            EvidenceGrantRow.evidence_id == evidence_id,
            EvidenceGrantRow.principal_id == principal_id,
            EvidenceGrantRow.revoked_at.is_(None),
        )
    ).scalar_one_or_none()
    if existing is not None:
        return False
    session.add(
        EvidenceGrantRow(
            id=grant_id,
            evidence_id=evidence_id,
            principal_id=principal_id,
            granted_by_event_id=None,
            revoked_at=None,
            revoked_by_event_id=None,
        )
    )
    return True


__all__ = ["ensure_active_grant", "ensure_evidence_item"]
