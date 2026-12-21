"""Deterministic, server-side authorization for evidence, chunks, and trial events.

The service resolves role defaults plus grants, disclosures, and admissibility at
call time (AGENT_PERMISSIONS.md). Results are cached only under keys containing
the principal id and the trial state_version, so no cross-principal or stale
result can leak (INV-01, INV-02, INV-08).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from yourguilty.domain.enums import (
    AdmissionStatus,
    Channel,
    PrincipalKind,
    Role,
)
from yourguilty.domain.ids import EvidenceId, PrincipalId
from yourguilty.domain.models import AccessLabel
from yourguilty.permissions.labels import (
    RECORD_FACING_ROLES,
    coerce_label,
    label_allows,
    restrict_labels,
)
from yourguilty.store.models.access import (
    AdmissibilityDecisionRow,
    DisclosureEventRow,
    EvidenceGrantRow,
    EvidenceSubmissionRow,
)
from yourguilty.store.models.core import AgentRow
from yourguilty.store.models.evidence import (
    DocumentRow,
    EvidenceRow,
    EvidenceVersionRow,
    ExtractedChunkRow,
)
from yourguilty.store.models.trial import TrialEventRow, TrialRow

SPECTATOR_PRINCIPAL_ID = "spectator"
SYSTEM_PRINCIPAL_ID = "system"

# Statuses a judge may inspect while an item is before the court (including excluded).
_JUDGE_SUBMISSION_STATUSES = frozenset(
    {
        AdmissionStatus.SUBMITTED.value,
        AdmissionStatus.UNDER_REVIEW.value,
        AdmissionStatus.ADMITTED.value,
        AdmissionStatus.EXCLUDED.value,
    }
)


@dataclass(frozen=True)
class PrincipalContext:
    """Resolved principal identity for one trial's case."""

    principal_id: str
    kind: PrincipalKind
    role: Role | None = None
    case_id: str | None = None


class PermissionService:
    """Authoritative permission resolution bound to one SQLAlchemy session."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._evidence_cache: dict[tuple[str, str, int, str], frozenset[str]] = {}
        self._cursor_cache: dict[tuple[str, str, int], int] = {}

    # ------------------------------------------------------------------ public API

    def allowed_evidence_ids(
        self,
        principal: PrincipalId | str,
        trial_id: str,
        purpose: str = "general",
    ) -> set[EvidenceId]:
        """Return the evidence ids the principal may read in this trial state."""
        resolved = self._resolve_for_trial(principal, trial_id)
        if resolved is None:
            return set()
        trial, context = resolved
        key = (context.principal_id, trial_id, trial.state_version, purpose)
        cached = self._evidence_cache.get(key)
        if cached is not None:
            return set(cached)

        allowed = frozenset(self._compute_allowed_evidence(context, trial))
        self._evidence_cache[key] = allowed
        return set(allowed)

    def can_read_evidence(
        self,
        principal: PrincipalId | str,
        evidence_id: str,
        trial_id: str,
    ) -> bool:
        """Return whether the principal may read the evidence item; no existence hints."""
        return evidence_id in self.allowed_evidence_ids(principal, trial_id)

    def can_read_chunk(
        self,
        principal: PrincipalId | str,
        chunk_id: str,
        trial_id: str,
    ) -> bool:
        """Authorize a chunk by its parent evidence and its inherited label."""
        resolved = self._resolve_for_trial(principal, trial_id)
        if resolved is None:
            return False
        _trial, context = resolved
        if context.kind is PrincipalKind.SPECTATOR:
            return False

        chunk = self._session.get(ExtractedChunkRow, chunk_id)
        if chunk is None:
            return False

        evidence_id = self._session.scalar(
            select(EvidenceRow.id)
            .join(EvidenceVersionRow, EvidenceVersionRow.evidence_id == EvidenceRow.id)
            .join(DocumentRow, DocumentRow.evidence_version_id == EvidenceVersionRow.id)
            .join(ExtractedChunkRow, ExtractedChunkRow.document_id == DocumentRow.id)
            .where(ExtractedChunkRow.id == chunk_id)
        )
        if evidence_id is None:
            return False
        if not self.can_read_evidence(context.principal_id, evidence_id, trial_id):
            return False

        try:
            label = coerce_label(chunk.label)
        except ValueError:
            return False
        return label_allows(label, context.principal_id, context.role, kind=context.kind)

    def can_read_event(self, principal: PrincipalId | str, event_id: str) -> bool:
        """Authorize a trial event by channel and principal scope."""
        event = self._session.get(TrialEventRow, event_id)
        if event is None:
            return False
        trial = self._session.get(TrialRow, event.trial_id)
        if trial is None:
            return False
        context = self._resolve_principal(principal, trial)
        if context is None:
            return False
        return self._event_visible(event.channel, event.principal_scope, context)

    def visible_record_cursor(self, principal: PrincipalId | str, trial_id: str) -> int:
        """Return the highest visible event sequence, or 0 when nothing is visible."""
        resolved = self._resolve_for_trial(principal, trial_id)
        if resolved is None:
            return 0
        trial, context = resolved
        key = (context.principal_id, trial_id, trial.state_version)
        cached = self._cursor_cache.get(key)
        if cached is not None:
            return cached

        rows = self._session.execute(
            select(TrialEventRow.seq, TrialEventRow.channel, TrialEventRow.principal_scope).where(
                TrialEventRow.trial_id == trial_id,
                TrialEventRow.channel.in_((Channel.PUBLIC.value, Channel.RECORD.value)),
            )
        ).all()
        cursor = max(
            (seq for seq, channel, scope in rows if self._event_visible(channel, scope, context)),
            default=0,
        )
        self._cursor_cache[key] = cursor
        return cursor

    def label_for(self, source_labels: Sequence[AccessLabel | dict[str, Any]]) -> AccessLabel:
        """Return the most restrictive label inherited from the given sources."""
        return restrict_labels(source_labels)

    def resolve_principal_context(
        self,
        principal: PrincipalId | str,
        trial_id: str,
    ) -> PrincipalContext | None:
        """Return the resolved principal context for a trial, or ``None`` if unauthorized."""
        resolved = self._resolve_for_trial(principal, trial_id)
        if resolved is None:
            return None
        _trial, context = resolved
        return context

    def clear_cache(self) -> None:
        """Drop cached resolutions (mainly for tests and long-lived services)."""
        self._evidence_cache.clear()
        self._cursor_cache.clear()

    # ------------------------------------------------------------------ resolution

    def _resolve_for_trial(
        self,
        principal: PrincipalId | str,
        trial_id: str,
    ) -> tuple[TrialRow, PrincipalContext] | None:
        trial = self._session.get(TrialRow, trial_id)
        if trial is None:
            return None
        context = self._resolve_principal(principal, trial)
        if context is None:
            return None
        return trial, context

    def _resolve_principal(
        self,
        principal: PrincipalId | str,
        trial: TrialRow,
    ) -> PrincipalContext | None:
        principal_id = str(principal)
        if principal_id == SPECTATOR_PRINCIPAL_ID:
            return PrincipalContext(
                principal_id=principal_id,
                kind=PrincipalKind.SPECTATOR,
                case_id=trial.case_id,
            )
        if principal_id == SYSTEM_PRINCIPAL_ID:
            return PrincipalContext(
                principal_id=principal_id,
                kind=PrincipalKind.SYSTEM,
                case_id=trial.case_id,
            )

        agent = self._session.scalar(
            select(AgentRow).where(
                AgentRow.case_id == trial.case_id,
                AgentRow.principal_id == principal_id,
            )
        )
        if agent is None:
            return None
        try:
            role = Role(agent.role)
        except ValueError:
            return None
        return PrincipalContext(
            principal_id=principal_id,
            kind=PrincipalKind.AGENT,
            role=role,
            case_id=trial.case_id,
        )

    def _compute_allowed_evidence(
        self,
        context: PrincipalContext,
        trial: TrialRow,
    ) -> set[str]:
        if context.kind is PrincipalKind.SPECTATOR:
            return set()
        if context.kind is PrincipalKind.SYSTEM:
            return self._case_evidence_ids(trial.case_id)

        allowed = self._granted_evidence_ids(context.principal_id, trial.case_id)
        allowed |= self._disclosed_evidence_ids(context.principal_id, trial.case_id)

        if context.role in (Role.PROSECUTOR, Role.DEFENSE, Role.JUROR):
            allowed |= self._admitted_evidence_ids(trial.id, trial.case_id)
        elif context.role is Role.JUDGE:
            allowed |= self._admitted_evidence_ids(trial.id, trial.case_id)
            allowed |= self._submitted_evidence_ids(trial.id, trial.case_id)
        elif context.role in (Role.WITNESS, Role.SUSPECT):
            allowed |= self._owned_evidence_ids(context.principal_id, trial.case_id)

        return allowed

    # ------------------------------------------------------------------ queries

    def _case_evidence_ids(self, case_id: str) -> set[str]:
        return set(
            self._session.scalars(select(EvidenceRow.id).where(EvidenceRow.case_id == case_id))
        )

    def _granted_evidence_ids(self, principal_id: str, case_id: str) -> set[str]:
        stmt = (
            select(EvidenceGrantRow.evidence_id)
            .join(EvidenceRow, EvidenceRow.id == EvidenceGrantRow.evidence_id)
            .where(
                EvidenceGrantRow.principal_id == principal_id,
                EvidenceGrantRow.revoked_at.is_(None),
                EvidenceRow.case_id == case_id,
            )
        )
        return set(self._session.scalars(stmt))

    def _disclosed_evidence_ids(self, principal_id: str, case_id: str) -> set[str]:
        stmt = (
            select(DisclosureEventRow.evidence_id)
            .join(EvidenceRow, EvidenceRow.id == DisclosureEventRow.evidence_id)
            .where(
                DisclosureEventRow.to_principal_id == principal_id,
                EvidenceRow.case_id == case_id,
            )
        )
        return set(self._session.scalars(stmt))

    def _admitted_evidence_ids(self, trial_id: str, case_id: str) -> set[str]:
        stmt = (
            select(EvidenceSubmissionRow.evidence_id)
            .join(
                AdmissibilityDecisionRow,
                AdmissibilityDecisionRow.submission_id == EvidenceSubmissionRow.id,
            )
            .join(EvidenceRow, EvidenceRow.id == EvidenceSubmissionRow.evidence_id)
            .where(
                EvidenceSubmissionRow.trial_id == trial_id,
                AdmissibilityDecisionRow.decision == AdmissionStatus.ADMITTED.value,
                EvidenceRow.case_id == case_id,
            )
        )
        return set(self._session.scalars(stmt))

    def _submitted_evidence_ids(self, trial_id: str, case_id: str) -> set[str]:
        stmt = (
            select(EvidenceSubmissionRow.evidence_id)
            .join(EvidenceRow, EvidenceRow.id == EvidenceSubmissionRow.evidence_id)
            .where(
                EvidenceSubmissionRow.trial_id == trial_id,
                EvidenceSubmissionRow.status.in_(_JUDGE_SUBMISSION_STATUSES),
                EvidenceRow.case_id == case_id,
            )
        )
        return set(self._session.scalars(stmt))

    def _owned_evidence_ids(self, principal_id: str, case_id: str) -> set[str]:
        stmt = select(EvidenceRow.id).where(
            EvidenceRow.case_id == case_id,
            EvidenceRow.owner_principal_id == principal_id,
        )
        return set(self._session.scalars(stmt))

    # ------------------------------------------------------------------ event rules

    def _event_visible(
        self,
        channel: str,
        principal_scope: Sequence[str] | None,
        context: PrincipalContext,
    ) -> bool:
        try:
            resolved_channel = Channel(channel)
        except ValueError:
            return False

        if context.kind is PrincipalKind.SYSTEM:
            return True

        scope = set(principal_scope or ())
        if context.principal_id in scope or "all" in scope:
            return True
        if resolved_channel is Channel.PUBLIC:
            return True
        if context.kind is PrincipalKind.SPECTATOR:
            return False
        if resolved_channel is Channel.RECORD:
            return context.role in RECORD_FACING_ROLES
        # Private events require explicit principal scope.
        return False
