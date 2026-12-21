"""Claim ledger service with source-intersection labels and provenance events (RAG-011).

Visibility guarantees (CLAIM_LEDGER.md, INV-01, INV-02, INV-05, INV-11):
- Every claim's ``label`` is the most restrictive intersection of its source
  labels via ``PermissionService.label_for(...)``.
- Every claim-evidence link (including contradictions) is visible **only** to a
  principal who can read **both** the claim and the linked evidence item.
- ``visible_status`` is derived strictly from the links visible to the caller, so
  a contradiction caused solely by private prosecution evidence never leaks to
  the defense or jury through the status field.
- Status transitions record immutable, label-scoped events in ``trial_events``
  with actor, trigger event, previous status, new status, and reason.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from yourguilty.domain.enums import (
    AccessScopeKind,
    Channel,
    ClaimAssessment,
    ClaimRelation,
    ClaimStatus,
    PrincipalKind,
)
from yourguilty.domain.ids import make_id
from yourguilty.domain.models import AccessLabel, Locator
from yourguilty.permissions.labels import coerce_label, label_allows
from yourguilty.permissions.service import PermissionService
from yourguilty.store.models.claims import ClaimEvidenceRow, ClaimRow
from yourguilty.store.repositories.claims import ClaimRepository


class ClaimLedgerError(ValueError):
    """Invalid claim, link, status transition, or visibility violation."""


@dataclass(frozen=True, slots=True)
class ClaimRecord:
    """Stored claim summary returned after creation."""

    claim_id: str
    case_id: str
    trial_id: str | None
    speaker_principal_id: str
    text: str
    structured: dict[str, Any]
    source_event_id: str
    status: ClaimStatus
    label: AccessLabel


@dataclass(frozen=True, slots=True)
class ClaimEvidenceRecord:
    """Stored claim-evidence link with validated locator and provenance."""

    link_id: str
    claim_id: str
    evidence_id: str
    locator: dict[str, Any]
    relation: ClaimRelation
    assessed_by: ClaimAssessment
    confidence: float | None


@dataclass(frozen=True, slots=True)
class ClaimStatusChange:
    """Outcome of one audited claim status transition."""

    claim_id: str
    previous_status: ClaimStatus
    new_status: ClaimStatus
    actor_principal_id: str
    reason: str
    trigger_event_id: str | None
    provenance_event_id: str | None


@dataclass(frozen=True, slots=True)
class PrincipalClaimView:
    """Principal-scoped view of one claim with filtered links and derived status."""

    claim_id: str
    case_id: str
    trial_id: str | None
    speaker_principal_id: str
    text: str
    structured: dict[str, Any]
    source_event_id: str
    visible_status: ClaimStatus
    label: AccessLabel
    links: tuple[ClaimEvidenceRecord, ...]


def _event_channel_and_scope(label: AccessLabel) -> tuple[str, list[str]]:
    """Map a claim's AccessLabel to a non-widening trial-event channel and scope."""
    if label.scope_kind is AccessScopeKind.PUBLIC:
        return Channel.PUBLIC.value, ["all"]
    if label.scope_kind is AccessScopeKind.RECORD:
        return Channel.RECORD.value, []
    return Channel.PRIVATE.value, sorted(label.principals)


def _to_claim_record(row: ClaimRow) -> ClaimRecord:
    return ClaimRecord(
        claim_id=row.id,
        case_id=row.case_id,
        trial_id=row.trial_id,
        speaker_principal_id=row.speaker_principal_id,
        text=row.text,
        structured=dict(row.structured),
        source_event_id=row.source_event_id,
        status=ClaimStatus(row.status),
        label=coerce_label(row.label),
    )


def _to_link_record(row: ClaimEvidenceRow) -> ClaimEvidenceRecord:
    return ClaimEvidenceRecord(
        link_id=row.id,
        claim_id=row.claim_id,
        evidence_id=row.evidence_id,
        locator=dict(row.locator),
        relation=ClaimRelation(row.relation),
        assessed_by=ClaimAssessment(row.assessed_by),
        confidence=row.confidence,
    )


def _derive_visible_status(
    stored_status: ClaimStatus,
    visible_links: Sequence[ClaimEvidenceRecord],
) -> ClaimStatus:
    """Derive a leak-free status strictly from the links visible to the caller."""
    relations = {link.relation for link in visible_links}
    if ClaimRelation.CONTRADICTS in relations:
        return ClaimStatus.CONTRADICTED
    if ClaimRelation.SUPPORTS in relations:
        return ClaimStatus.SUPPORTED
    # Never leak a hidden CONTRADICTED/SUPPORTED status to a caller lacking its links.
    if stored_status is ClaimStatus.UNPROVEN:
        return ClaimStatus.UNPROVEN
    return ClaimStatus.ASSERTED


class ClaimLedgerService:
    """Persist and query claims/links with intersection labels and provenance events."""

    def __init__(self, session: Session, permissions: PermissionService) -> None:
        if not isinstance(permissions, PermissionService):
            raise TypeError("permissions must be a PermissionService")
        self._repo = ClaimRepository(session)
        self._permissions = permissions

    def create_claim(
        self,
        *,
        case_id: str,
        trial_id: str | None,
        speaker_principal_id: str,
        text: str,
        source_event_id: str,
        source_labels: Sequence[AccessLabel | Mapping[str, Any]],
        structured: Mapping[str, Any] | None = None,
        claim_id: str | None = None,
        status: ClaimStatus = ClaimStatus.ASSERTED,
    ) -> ClaimRecord:
        """Create a claim whose label is the intersection of *source_labels*."""
        if not isinstance(text, str) or not text.strip():
            raise ClaimLedgerError("claim text must be non-blank")
        if not source_labels:
            raise ClaimLedgerError("source_labels must not be empty")
        if not isinstance(status, ClaimStatus):
            raise ClaimLedgerError("status must be a ClaimStatus")

        label = self._permissions.label_for(
            [dict(lbl) if isinstance(lbl, Mapping) else lbl for lbl in source_labels]
        )
        if label.scope_kind is AccessScopeKind.PRINCIPALS and not label.principals:
            raise ClaimLedgerError(
                "source_labels have no common authorized principals"
            )

        resolved_id = claim_id or make_id("clm_")
        row = ClaimRow(
            id=resolved_id,
            case_id=case_id,
            trial_id=trial_id,
            speaker_principal_id=speaker_principal_id,
            text=text.strip(),
            structured=dict(structured) if structured is not None else {},
            source_event_id=source_event_id,
            status=status.value,
            label=label.model_dump(mode="json"),
        )
        self._repo.insert_claim(row)
        if trial_id is not None:
            channel, scope = _event_channel_and_scope(label)
            self._repo.append_trial_event(
                event_id=make_id("evt_"),
                trial_id=trial_id,
                event_type="claim_created",
                channel=channel,
                principal_scope=scope,
                payload={
                    "claim_id": resolved_id,
                    "speaker_principal_id": speaker_principal_id,
                    "source_event_id": source_event_id,
                    "status": status.value,
                },
                idempotency_key=f"claim_created:{resolved_id}",
            )
        return _to_claim_record(row)

    def link_evidence(
        self,
        *,
        claim_id: str,
        evidence_id: str,
        locator: Locator | Mapping[str, Any],
        relation: ClaimRelation,
        assessed_by: ClaimAssessment,
        confidence: float | None = None,
        link_id: str | None = None,
    ) -> ClaimEvidenceRecord:
        """Link an evidence item to a claim with strict case and enum validation."""
        claim = self._repo.get_claim(claim_id)
        if claim is None:
            raise ClaimLedgerError(f"claim not found: {claim_id!r}")
        ev_case_id = self._repo.get_evidence_case_id(evidence_id)
        if ev_case_id is None:
            raise ClaimLedgerError(f"evidence not found: {evidence_id!r}")
        if ev_case_id != claim.case_id:
            raise ClaimLedgerError("cannot link evidence from a different case")
        if not isinstance(relation, ClaimRelation):
            raise ClaimLedgerError("relation must be a ClaimRelation")
        if not isinstance(assessed_by, ClaimAssessment):
            raise ClaimLedgerError("assessed_by must be a ClaimAssessment")
        if confidence is not None:
            if (
                isinstance(confidence, bool)
                or not isinstance(confidence, (int, float))
                or not math.isfinite(float(confidence))
                or not 0.0 <= float(confidence) <= 1.0
            ):
                raise ClaimLedgerError("confidence must be between 0.0 and 1.0")
        if self._repo.get_link(claim_id, evidence_id, relation.value) is not None:
            raise ClaimLedgerError("claim-evidence link with this relation already exists")

        validated_locator = (
            locator if isinstance(locator, Locator) else Locator.model_validate(dict(locator))
        )
        row = ClaimEvidenceRow(
            id=link_id or make_id("clm_"),
            claim_id=claim_id,
            evidence_id=evidence_id,
            locator=validated_locator.model_dump(mode="json", exclude_none=True),
            relation=relation.value,
            assessed_by=assessed_by.value,
            confidence=float(confidence) if confidence is not None else None,
        )
        self._repo.insert_link(row)
        return _to_link_record(row)

    def update_status(
        self,
        *,
        claim_id: str,
        new_status: ClaimStatus,
        actor_principal_id: str,
        reason: str,
        trigger_event_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> ClaimStatusChange:
        """Transition claim status and append a label-scoped provenance event."""
        if not isinstance(new_status, ClaimStatus):
            raise ClaimLedgerError("new_status must be a ClaimStatus")
        if not isinstance(reason, str) or not reason.strip():
            raise ClaimLedgerError("status change reason must be non-blank")

        claim = self._repo.get_claim(claim_id)
        if claim is None:
            raise ClaimLedgerError(f"claim not found: {claim_id!r}")

        prev_status = ClaimStatus(claim.status)
        self._repo.update_claim_status(claim_id, new_status.value)

        provenance_event_id: str | None = None
        if claim.trial_id is not None:
            label = coerce_label(claim.label)
            channel, scope = _event_channel_and_scope(label)
            key = idempotency_key or (
                f"claim_status:{claim_id}:{prev_status.value}->{new_status.value}:"
                f"{trigger_event_id or 'manual'}"
            )
            event = self._repo.append_trial_event(
                event_id=make_id("evt_"),
                trial_id=claim.trial_id,
                event_type="claim_status_changed",
                channel=channel,
                principal_scope=scope,
                payload={
                    "claim_id": claim_id,
                    "previous_status": prev_status.value,
                    "new_status": new_status.value,
                    "actor_principal_id": actor_principal_id,
                    "reason": reason.strip(),
                    "trigger_event_id": trigger_event_id,
                },
                idempotency_key=key,
            )
            provenance_event_id = event.id

        return ClaimStatusChange(
            claim_id=claim_id,
            previous_status=prev_status,
            new_status=new_status,
            actor_principal_id=actor_principal_id,
            reason=reason.strip(),
            trigger_event_id=trigger_event_id,
            provenance_event_id=provenance_event_id,
        )

    def get_claim_view(
        self,
        principal_id: str,
        claim_id: str,
        trial_id: str,
    ) -> PrincipalClaimView | None:
        """Return a principal-scoped claim view, or ``None`` with no existence hint."""
        context = self._permissions.resolve_principal_context(principal_id, trial_id)
        if context is None or context.kind is PrincipalKind.SPECTATOR:
            return None

        claim = self._repo.get_claim(claim_id)
        if claim is None or claim.case_id != context.case_id:
            return None

        label = coerce_label(claim.label)
        if not label_allows(label, context.principal_id, context.role, kind=context.kind):
            return None

        allowed_evidence = self._permissions.allowed_evidence_ids(principal_id, trial_id)
        visible_links = tuple(
            _to_link_record(link)
            for link in self._repo.list_links_for_claim(claim.id)
            if link.evidence_id in allowed_evidence
        )
        return PrincipalClaimView(
            claim_id=claim.id,
            case_id=claim.case_id,
            trial_id=claim.trial_id,
            speaker_principal_id=claim.speaker_principal_id,
            text=claim.text,
            structured=dict(claim.structured),
            source_event_id=claim.source_event_id,
            visible_status=_derive_visible_status(ClaimStatus(claim.status), visible_links),
            label=label,
            links=visible_links,
        )

    def list_claims_for_principal(
        self,
        principal_id: str,
        trial_id: str,
    ) -> list[PrincipalClaimView]:
        """Return all claims visible to *principal_id* in *trial_id*."""
        context = self._permissions.resolve_principal_context(principal_id, trial_id)
        if context is None or context.kind is PrincipalKind.SPECTATOR or context.case_id is None:
            return []
        views: list[PrincipalClaimView] = []
        for claim in self._repo.list_claims_for_case(context.case_id):
            view = self.get_claim_view(principal_id, claim.id, trial_id)
            if view is not None:
                views.append(view)
        return views

    def list_contradictions_for_principal(
        self,
        principal_id: str,
        trial_id: str,
    ) -> list[PrincipalClaimView]:
        """Return only claims where the caller can see both the claim and a contradiction link."""
        return [
            view
            for view in self.list_claims_for_principal(principal_id, trial_id)
            if any(link.relation is ClaimRelation.CONTRADICTS for link in view.links)
        ]


__all__ = [
    "ClaimEvidenceRecord",
    "ClaimLedgerError",
    "ClaimLedgerService",
    "ClaimRecord",
    "ClaimStatusChange",
    "PrincipalClaimView",
]
