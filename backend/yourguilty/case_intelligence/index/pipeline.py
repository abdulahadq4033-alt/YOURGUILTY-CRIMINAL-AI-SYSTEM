"""Label-driven chunk indexing and lifecycle event handling (RAG-005).

Chunks are **never** embedded or written to Qdrant before a valid
:class:`~yourguilty.domain.models.AccessLabel` exists on the row (fail-closed).
Active-generation queries skip superseded chunks (ING-006), advisory
``injection_suspect`` annotations are recomputed on indexing (ING-015), and
every visibility transition (grant, disclosure, submission, admission, grant
revocation) flows through :class:`ScopeManager` so it is audited and never
widens access silently.

Scope boundary: this pipeline indexes extracted chunks (``chk_*``) via
:class:`IndexingRepository`. Derived observations (``obs_*``) cross-modal
indexing is deferred to ``TASK-RAG-015``, and record-transcript points without
``evidence_id`` defer to ``ORC-002``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from yourguilty.case_intelligence.embed import EmbeddingService
from yourguilty.case_intelligence.ingest.chunk import detect_injection_annotations
from yourguilty.domain.enums import AccessScopeKind
from yourguilty.domain.models import AccessLabel
from yourguilty.permissions.labels import coerce_label
from yourguilty.store.repositories.indexing import IndexableChunk, IndexingRepository

from .audit import IndexAuditEvent, IndexAuditSink
from .errors import CaseIndexError, ScopeError
from .manager import CopyResult, ScopeManager
from .qdrant_index import IndexPoint, QdrantIndex, point_id_for_chunk
from .scope import ScopeKey

_AUDIT_LOGGER = logging.getLogger("yourguilty.index.audit")


class IndexingError(CaseIndexError):
    """Base failure raised by the label-driven indexing pipeline."""


class IndexingLabelError(IndexingError, ValueError):
    """Chunk has no valid access label; indexing is refused (fail-closed)."""


@dataclass(frozen=True, slots=True)
class IndexBatchResult:
    """Summary of indexing one evidence item's current chunks."""

    case_id: str
    evidence_id: str
    chunk_count: int
    scopes: tuple[str, ...]
    points_upserted: int


@dataclass(frozen=True, slots=True)
class ReindexResult:
    """Summary of re-indexing an evidence item and pruning superseded chunks."""

    case_id: str
    evidence_id: str
    indexed: IndexBatchResult
    superseded_removed: int
    extractor_versions: tuple[str, ...]


class LoggingIndexAuditSink:
    """Identifier-only structured-log sink implementing :class:`IndexAuditSink`.

    Emits identifiers, counts, reason codes, and error class names only -- never
    evidence text, queries, or locators (INV-07).
    """

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or _AUDIT_LOGGER

    def record(self, event: IndexAuditEvent) -> None:
        """Emit one identifier-only audit event as structured log extra data."""
        self._logger.info(
            "index_audit",
            extra={
                "operation": event.operation.value,
                "phase": event.phase.value,
                "case_id": event.case_id,
                "actor_principal_id": event.actor_principal_id,
                "source_scope": event.source_scope,
                "target_scope": event.target_scope,
                "trigger_event_id": event.trigger_event_id,
                "evidence_ids": list(event.evidence_ids),
                "point_count": event.point_count,
                "deleted": event.deleted,
                "reason_code": event.reason_code,
                "error_type": event.error_type,
                "occurred_at": event.occurred_at.isoformat(),
            },
        )


def _require_valid_label(chunk: IndexableChunk) -> AccessLabel:
    """Validate a chunk's label or raise :class:`IndexingLabelError`."""
    raw = chunk.label
    if raw is None:
        raise IndexingLabelError(f"chunk {chunk.chunk_id!r} has no access label")
    if isinstance(raw, Mapping) and not raw:
        raise IndexingLabelError(f"chunk {chunk.chunk_id!r} has an empty access label")
    try:
        label = coerce_label(raw)
    except (ValidationError, TypeError, ValueError) as exc:
        raise IndexingLabelError(f"chunk {chunk.chunk_id!r} has an invalid access label") from exc
    if label.scope_kind is AccessScopeKind.PRINCIPALS and not label.principals:
        raise IndexingLabelError(
            f"chunk {chunk.chunk_id!r} has principals scope with no principals"
        )
    return label


def resolve_scopes_for_label(case_id: str, label: AccessLabel) -> tuple[ScopeKey, ...]:
    """Map a validated :class:`AccessLabel` to its target Qdrant scopes."""
    if label.scope_kind is AccessScopeKind.PRINCIPALS:
        if not label.principals:
            raise IndexingLabelError("principals scope requires at least one principal")
        return tuple(
            ScopeKey.for_private(case_id, principal_id)
            for principal_id in sorted(label.principals)
        )
    # RECORD and PUBLIC map to the record scope; no separate public Qdrant scope exists.
    return (ScopeKey.for_record(case_id),)


def _build_metadata(
    chunk: IndexableChunk,
    embedder: EmbeddingService,
    annotations: tuple[str, ...],
) -> dict[str, Any]:
    """Build provenance-rich payload metadata without overriding reserved keys."""
    meta = embedder.metadata
    return {
        "document_id": chunk.document_id,
        "evidence_version_id": chunk.evidence_version_id,
        "chunk_index": chunk.chunk_index,
        "locator": chunk.locator,
        "source_kind": chunk.source_kind,
        "source_type": chunk.source_type,
        "extractor": chunk.extractor,
        "extractor_version": chunk.extractor_version,
        "extractor_confidence": chunk.confidence,
        "extracted_ts": chunk.extracted_ts.isoformat(),
        "annotations": list(annotations),
        "embedding_model_id": meta.model_id,
        "embedding_model_version": meta.model_version,
    }


class IndexingPipeline:
    """Orchestrates label-gated embedding, indexing, and lifecycle transitions."""

    def __init__(
        self,
        session: Session,
        index: QdrantIndex,
        scope_manager: ScopeManager,
        embedder: EmbeddingService,
        *,
        batch_size: int | None = None,
    ) -> None:
        if not isinstance(index, QdrantIndex):
            raise TypeError("index must be a QdrantIndex")
        if not isinstance(scope_manager, ScopeManager):
            raise TypeError("scope_manager must be a ScopeManager")
        if not isinstance(embedder, EmbeddingService):
            raise TypeError("embedder must be an EmbeddingService")
        index.embedding.require_compatible(embedder.metadata)
        self._repo = IndexingRepository(session)
        self._index = index
        self._scope_manager = scope_manager
        self._embedder = embedder
        self._batch_size = batch_size

    def index_evidence(
        self,
        evidence_id: str,
        *,
        allowed_scopes: Iterable[ScopeKey] | None = None,
    ) -> IndexBatchResult:
        """Embed and index active chunks for one evidence item after label validation.

        If *any* active chunk lacks a valid label, no chunks are embedded and
        no Qdrant writes occur.
        """
        case_id = self._repo.get_evidence_case_id(evidence_id)
        if case_id is None:
            raise IndexingError(f"evidence not found: {evidence_id!r}")

        chunks = self._repo.load_current_chunks_for_evidence(evidence_id)
        if not chunks:
            return IndexBatchResult(
                case_id=case_id,
                evidence_id=evidence_id,
                chunk_count=0,
                scopes=(),
                points_upserted=0,
            )

        # Validate every chunk label BEFORE embedding or writing anything.
        resolved_per_chunk: list[tuple[IndexableChunk, tuple[ScopeKey, ...]]] = []
        for chunk in chunks:
            label = _require_valid_label(chunk)
            target_scopes = resolve_scopes_for_label(chunk.case_id, label)
            if allowed_scopes is not None:
                permitted = frozenset(allowed_scopes)
                for scope in target_scopes:
                    if scope.case_id != case_id:
                        raise ScopeError("target scope does not match evidence case")
                    if scope not in permitted:
                        raise ScopeError(
                            f"chunk {chunk.chunk_id!r} label resolves to disallowed scope "
                            f"{scope.scope_key!r}"
                        )
            resolved_per_chunk.append((chunk, target_scopes))

        vectors = self._embedder.embed(
            [chunk.text for chunk, _ in resolved_per_chunk],
            batch_size=self._batch_size,
        )
        points_by_scope: dict[ScopeKey, list[IndexPoint]] = {}
        for (chunk, target_scopes), vector in zip(resolved_per_chunk, vectors, strict=True):
            annotations = detect_injection_annotations(chunk.text)
            point = IndexPoint(
                chunk_id=chunk.chunk_id,
                evidence_id=chunk.evidence_id,
                text=chunk.text,
                vector=tuple(vector),
                metadata=_build_metadata(chunk, self._embedder, annotations),
            )
            for scope in target_scopes:
                points_by_scope.setdefault(scope, []).append(point)

        total_upserted = 0
        ordered_scopes = sorted(points_by_scope, key=lambda s: s.scope_key)
        for scope in ordered_scopes:
            total_upserted += self._index.upsert(scope, points_by_scope[scope])

        for chunk, _ in resolved_per_chunk:
            self._repo.set_chunk_embedding_ref(chunk.chunk_id, point_id_for_chunk(chunk.chunk_id))

        return IndexBatchResult(
            case_id=case_id,
            evidence_id=evidence_id,
            chunk_count=len(resolved_per_chunk),
            scopes=tuple(scope.scope_key for scope in ordered_scopes),
            points_upserted=total_upserted,
        )

    def handle_grant(
        self,
        evidence_id: str,
        *,
        source_scope: ScopeKey,
        to_principal_id: str,
        trigger_event_id: str,
        actor_principal_id: str,
    ) -> CopyResult:
        """Copy indexed chunks into a newly granted principal's private scope."""
        case_id = self._require_evidence_case(evidence_id, source_scope)
        target = ScopeKey.for_private(case_id, to_principal_id)
        return self._scope_manager.copy_on_disclosure(
            source=source_scope,
            target=target,
            evidence_ids=[evidence_id],
            trigger_event_id=trigger_event_id,
            actor_principal_id=actor_principal_id,
        )

    def handle_disclosure(
        self,
        evidence_id: str,
        *,
        source_scope: ScopeKey,
        to_principal_id: str,
        trigger_event_id: str,
        actor_principal_id: str,
    ) -> CopyResult:
        """Copy indexed chunks into the opposing principal's private scope on disclosure."""
        case_id = self._require_evidence_case(evidence_id, source_scope)
        target = ScopeKey.for_private(case_id, to_principal_id)
        return self._scope_manager.copy_on_disclosure(
            source=source_scope,
            target=target,
            evidence_ids=[evidence_id],
            trigger_event_id=trigger_event_id,
            actor_principal_id=actor_principal_id,
        )

    def handle_submission(
        self,
        evidence_id: str,
        *,
        submitter_principal_id: str,
        trigger_event_id: str,
        actor_principal_id: str | None = None,
    ) -> CopyResult:
        """Copy indexed chunks from submitter's private scope into ``judge_review``."""
        case_id = self._repo.get_evidence_case_id(evidence_id)
        if case_id is None:
            raise IndexingError(f"evidence not found: {evidence_id!r}")
        source = ScopeKey.for_private(case_id, submitter_principal_id)
        target = ScopeKey.for_judge_review(case_id)
        return self._scope_manager.copy_on_disclosure(
            source=source,
            target=target,
            evidence_ids=[evidence_id],
            trigger_event_id=trigger_event_id,
            actor_principal_id=actor_principal_id or submitter_principal_id,
        )

    def handle_admission(
        self,
        evidence_id: str,
        *,
        trigger_event_id: str,
        actor_principal_id: str,
        source_scope: ScopeKey | None = None,
    ) -> CopyResult:
        """Copy indexed chunks into ``record`` scope after an admission ruling."""
        case_id = self._repo.get_evidence_case_id(evidence_id)
        if case_id is None:
            raise IndexingError(f"evidence not found: {evidence_id!r}")
        source = source_scope if source_scope is not None else ScopeKey.for_judge_review(case_id)
        if source.case_id != case_id:
            raise ScopeError("source_scope does not match evidence case")
        target = ScopeKey.for_record(case_id)
        return self._scope_manager.copy_on_disclosure(
            source=source,
            target=target,
            evidence_ids=[evidence_id],
            trigger_event_id=trigger_event_id,
            actor_principal_id=actor_principal_id,
        )

    def handle_grant_revoked(
        self,
        evidence_id: str,
        *,
        principal_id: str,
        actor_principal_id: str,
        reason_code: str = "grant_revoked",
    ) -> int:
        """Remove an evidence item's points from one private scope without touching record."""
        case_id = self._repo.get_evidence_case_id(evidence_id)
        if case_id is None:
            raise IndexingError(f"evidence not found: {evidence_id!r}")
        chunk_ids = self._repo.list_all_chunk_ids_for_evidence(evidence_id)
        if not chunk_ids:
            return 0
        private_scope = ScopeKey.for_private(case_id, principal_id)
        return self._scope_manager.remove_points(
            scope=private_scope,
            chunk_ids=chunk_ids,
            actor_principal_id=actor_principal_id,
            reason_code=reason_code,
        )

    def reindex_evidence(
        self,
        evidence_id: str,
        *,
        actor_principal_id: str,
        cleanup_scopes: Iterable[ScopeKey] = (),
        reason_code: str = "extractor_version_changed",
    ) -> ReindexResult:
        """Re-index current chunks and remove superseded chunk points from affected scopes."""
        indexed = self.index_evidence(evidence_id)
        superseded_ids = self._repo.list_superseded_chunk_ids_for_evidence(evidence_id)

        target_cleanup: set[ScopeKey] = set()
        for scope in cleanup_scopes:
            if scope.case_id != indexed.case_id:
                raise ScopeError("cleanup scope does not match evidence case")
            target_cleanup.add(scope)

        # Also clean superseded rows from every scope implied by current chunks.
        for chunk in self._repo.load_current_chunks_for_evidence(evidence_id):
            label = _require_valid_label(chunk)
            target_cleanup.update(resolve_scopes_for_label(chunk.case_id, label))

        removed = 0
        if superseded_ids:
            for scope in sorted(target_cleanup, key=lambda s: s.scope_key):
                removed += self._scope_manager.remove_points(
                    scope=scope,
                    chunk_ids=superseded_ids,
                    actor_principal_id=actor_principal_id,
                    reason_code=reason_code,
                )

        versions = tuple(
            sorted(
                {
                    f"{chunk.extractor}:{chunk.extractor_version}"
                    for chunk in self._repo.load_current_chunks_for_evidence(evidence_id)
                }
            )
        )
        return ReindexResult(
            case_id=indexed.case_id,
            evidence_id=evidence_id,
            indexed=indexed,
            superseded_removed=removed,
            extractor_versions=versions,
        )

    def _require_evidence_case(self, evidence_id: str, source_scope: ScopeKey) -> str:
        case_id = self._repo.get_evidence_case_id(evidence_id)
        if case_id is None:
            raise IndexingError(f"evidence not found: {evidence_id!r}")
        if source_scope.case_id != case_id:
            raise ScopeError("source_scope does not match evidence case")
        return case_id


__all__ = [
    "IndexAuditSink",
    "IndexBatchResult",
    "IndexingError",
    "IndexingLabelError",
    "IndexingPipeline",
    "LoggingIndexAuditSink",
    "ReindexResult",
    "resolve_scopes_for_label",
]
