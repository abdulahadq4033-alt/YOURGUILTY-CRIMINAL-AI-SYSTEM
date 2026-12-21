"""Required audit events for scope mutations (RAG-003).

Copy-on-disclosure and deletion are security-relevant index mutations. The
index requires an :class:`IndexAuditSink` and emits ``started``, ``completed`` or
``failed`` events containing identifiers, counts and error types only. Evidence
text, queries, locators and free-form details are deliberately absent so audit
storage cannot become a content leak (INV-07).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol, runtime_checkable

_REASON_CODE_RE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")


class IndexOperation(StrEnum):
    """Mutating index operations that require an audit trail."""

    COPY_ON_DISCLOSURE = "copy_on_disclosure"
    DELETE_SCOPE = "delete_scope"
    DELETE_POINTS = "delete_points"


class AuditPhase(StrEnum):
    """Lifecycle phase of an audited operation."""

    STARTED = "started"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class IndexAuditEvent:
    """One identifier-only audit record for a guarded index mutation."""

    operation: IndexOperation
    phase: AuditPhase
    case_id: str
    actor_principal_id: str
    occurred_at: datetime
    source_scope: str | None = None
    target_scope: str | None = None
    trigger_event_id: str | None = None
    evidence_ids: tuple[str, ...] = ()
    point_count: int | None = None
    deleted: bool | None = None
    reason_code: str | None = None
    error_type: str | None = None

    def __post_init__(self) -> None:
        if not self.case_id.strip():
            raise ValueError("audit case_id must not be blank")
        if not self.actor_principal_id.strip():
            raise ValueError("audit actor_principal_id must not be blank")
        if self.point_count is not None and self.point_count < 0:
            raise ValueError("audit point_count must not be negative")
        if any(
            value is not None and not value.strip()
            for value in (self.source_scope, self.target_scope)
        ):
            raise ValueError("audit scope values must not be blank")
        if self.trigger_event_id is not None and not self.trigger_event_id.strip():
            raise ValueError("audit trigger_event_id must not be blank")
        if any(not evidence_id.strip() for evidence_id in self.evidence_ids):
            raise ValueError("audit evidence_ids must not contain blanks")
        if self.reason_code is not None and not _REASON_CODE_RE.fullmatch(self.reason_code):
            raise ValueError("audit reason_code must be a short lowercase code")
        if self.error_type is not None and (
            not self.error_type.strip() or len(self.error_type) > 128
        ):
            raise ValueError("audit error_type must be a short non-blank class name")


@runtime_checkable
class IndexAuditSink(Protocol):
    """Durable sink required by :class:`ScopeManager` for every mutation."""

    def record(self, event: IndexAuditEvent) -> None:
        """Persist one audit event or raise; a raise blocks the guarded operation."""
        ...


def validate_reason_code(value: str) -> str:
    """Return a short machine-readable reason code or raise ``ValueError``."""
    if not isinstance(value, str) or not _REASON_CODE_RE.fullmatch(value):
        raise ValueError("reason_code must be a short lowercase code such as 'retention_expired'")
    return value


__all__ = [
    "AuditPhase",
    "IndexAuditEvent",
    "IndexAuditSink",
    "IndexOperation",
    "validate_reason_code",
]
