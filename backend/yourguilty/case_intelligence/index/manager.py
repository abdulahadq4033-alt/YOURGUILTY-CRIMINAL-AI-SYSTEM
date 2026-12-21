"""Audited scope mutations: copy-on-disclosure and deletion (RAG-003).

Disclosure or admission copies the affected points into the target scope and
keeps the source intact, so a later exclusion or expiry cannot silently erase
the record copy. Every mutation requires an :class:`IndexAuditSink`; a failure
to write the ``started`` event blocks the operation, and a failure after the
mutation is reported as ``failed`` without leaking evidence text.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from pydantic import TypeAdapter, ValidationError

from yourguilty.domain.ids import EventId

from .audit import (
    AuditPhase,
    IndexAuditEvent,
    IndexAuditSink,
    IndexOperation,
    validate_reason_code,
)
from .errors import IndexAuditError, ScopeError
from .qdrant_index import (
    RESERVED_PAYLOAD_KEYS,
    IndexPoint,
    IndexRecord,
    QdrantIndex,
    validate_chunk_id,
    validate_evidence_ids,
)
from .scope import ScopeKey, validate_principal_id

_EVENT_ID_ADAPTER = TypeAdapter(EventId)
_COPY_PAGE_SIZE = 256


def _utcnow() -> datetime:
    """Return the current UTC time for audit events."""
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class CopyResult:
    """Summary of one audited copy-on-disclosure operation."""

    case_id: str
    source_scope: str
    target_scope: str
    evidence_ids: tuple[str, ...]
    copied_points: int


class ScopeManager:
    """Own the audited lifecycle of scoped collections."""

    def __init__(
        self,
        index: QdrantIndex,
        audit: IndexAuditSink,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not isinstance(index, QdrantIndex):
            raise TypeError("index must be a QdrantIndex")
        if not isinstance(audit, IndexAuditSink):
            raise TypeError("audit must implement IndexAuditSink.record")
        self._index = index
        self._audit = audit
        self._clock = clock or _utcnow

    def copy_on_disclosure(
        self,
        *,
        source: ScopeKey,
        target: ScopeKey,
        evidence_ids: Iterable[str],
        trigger_event_id: str,
        actor_principal_id: str,
    ) -> CopyResult:
        """Copy authorized evidence points into a more visible scope, audibly.

        The source is never modified, the target is created on demand, and the
        deterministic point ids make repeated disclosure events idempotent.
        """
        _require_scope(source, "source")
        _require_scope(target, "target")
        if source.case_id != target.case_id:
            raise ScopeError("copy-on-disclosure cannot cross cases")
        if source == target:
            raise ScopeError("copy-on-disclosure source and target must differ")

        evidence = tuple(sorted(validate_evidence_ids(evidence_ids)))
        trigger = _validate_event_id(trigger_event_id)
        actor = validate_principal_id(actor_principal_id)
        common = {
            "case_id": source.case_id,
            "actor_principal_id": actor,
            "source_scope": source.scope_key,
            "target_scope": target.scope_key,
            "trigger_event_id": trigger,
            "evidence_ids": evidence,
        }
        self._record(
            IndexOperation.COPY_ON_DISCLOSURE,
            AuditPhase.STARTED,
            **common,
        )

        copied = 0
        try:
            records = self._scroll_all(source, evidence)
            points = [
                IndexPoint(
                    chunk_id=record.chunk_id,
                    evidence_id=record.evidence_id,
                    text=record.text,
                    vector=record.vector,
                    metadata={
                        key: value
                        for key, value in record.payload.items()
                        if key not in RESERVED_PAYLOAD_KEYS
                    },
                )
                for record in records
            ]
            copied = self._index.upsert(target, points)
        except Exception as exc:
            _add_copy_failure_note(exc)
            try:
                self._record(
                    IndexOperation.COPY_ON_DISCLOSURE,
                    AuditPhase.FAILED,
                    point_count=None,
                    error_type=type(exc).__name__,
                    **common,
                )
            except IndexAuditError as audit_exc:
                exc.add_note(f"Index audit sink also failed: {audit_exc}")
            raise

        self._record(
            IndexOperation.COPY_ON_DISCLOSURE,
            AuditPhase.COMPLETED,
            point_count=copied,
            **common,
        )
        return CopyResult(
            case_id=source.case_id,
            source_scope=source.scope_key,
            target_scope=target.scope_key,
            evidence_ids=evidence,
            copied_points=copied,
        )

    def delete_scope(
        self,
        *,
        scope: ScopeKey,
        actor_principal_id: str,
        reason_code: str,
    ) -> bool:
        """Delete one scope collection and record the outcome."""
        _require_scope(scope, "scope")
        actor = validate_principal_id(actor_principal_id)
        reason = validate_reason_code(reason_code)
        common = {
            "case_id": scope.case_id,
            "actor_principal_id": actor,
            "source_scope": scope.scope_key,
            "reason_code": reason,
        }
        self._record(IndexOperation.DELETE_SCOPE, AuditPhase.STARTED, **common)
        try:
            deleted = self._index.delete_collection(scope)
        except Exception as exc:
            try:
                self._record(
                    IndexOperation.DELETE_SCOPE,
                    AuditPhase.FAILED,
                    deleted=None,
                    error_type=type(exc).__name__,
                    **common,
                )
            except IndexAuditError as audit_exc:
                exc.add_note(f"Index audit sink also failed: {audit_exc}")
            raise
        self._record(
            IndexOperation.DELETE_SCOPE,
            AuditPhase.COMPLETED,
            deleted=deleted,
            **common,
        )
        return deleted

    def remove_points(
        self,
        *,
        scope: ScopeKey,
        chunk_ids: Iterable[str],
        actor_principal_id: str,
        reason_code: str,
    ) -> int:
        """Delete specific chunks from one scope and record the operation."""
        _require_scope(scope, "scope")
        if isinstance(chunk_ids, (str, bytes)):
            raise ScopeError("chunk_ids must be a collection, not a string")
        validated_chunks = tuple(dict.fromkeys(validate_chunk_id(value) for value in chunk_ids))
        actor = validate_principal_id(actor_principal_id)
        reason = validate_reason_code(reason_code)
        common = {
            "case_id": scope.case_id,
            "actor_principal_id": actor,
            "source_scope": scope.scope_key,
            "reason_code": reason,
        }
        self._record(IndexOperation.DELETE_POINTS, AuditPhase.STARTED, **common)
        try:
            removed = self._index.delete_points(scope, validated_chunks)
        except Exception as exc:
            try:
                self._record(
                    IndexOperation.DELETE_POINTS,
                    AuditPhase.FAILED,
                    point_count=None,
                    error_type=type(exc).__name__,
                    **common,
                )
            except IndexAuditError as audit_exc:
                exc.add_note(f"Index audit sink also failed: {audit_exc}")
            raise
        self._record(
            IndexOperation.DELETE_POINTS,
            AuditPhase.COMPLETED,
            point_count=removed,
            **common,
        )
        return removed

    # ------------------------------------------------------------------ internals

    def _scroll_all(
        self, scope: ScopeKey, evidence_ids: tuple[str, ...]
    ) -> list[IndexRecord]:
        records = []
        offset = None
        while True:
            page, offset = self._index.scroll(
                scope,
                evidence_ids,
                limit=_COPY_PAGE_SIZE,
                offset=offset,
            )
            records.extend(page)
            if offset is None:
                return records

    def _record(self, operation: IndexOperation, phase: AuditPhase, **kwargs) -> None:
        event = IndexAuditEvent(
            operation=operation,
            phase=phase,
            occurred_at=self._clock(),
            **kwargs,
        )
        try:
            self._audit.record(event)
        except Exception as exc:
            raise IndexAuditError(
                f"index audit sink rejected {operation.value}.{phase.value}"
            ) from exc


def _require_scope(value: ScopeKey, label: str) -> None:
    if not isinstance(value, ScopeKey):
        raise ScopeError(f"{label} must be a ScopeKey")


def _validate_event_id(value: str) -> str:
    try:
        return _EVENT_ID_ADAPTER.validate_python(value)
    except ValidationError as exc:
        raise ScopeError("trigger_event_id must be a valid EventId") from exc


def _add_copy_failure_note(exc: Exception) -> None:
    exc.add_note("copy-on-disclosure failed; source scope was not modified")


__all__ = ["CopyResult", "ScopeManager"]
