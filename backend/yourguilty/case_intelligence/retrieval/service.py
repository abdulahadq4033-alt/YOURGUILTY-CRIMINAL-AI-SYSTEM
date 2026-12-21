"""Permission-aware retrieval service — the sole retrieval entry point (RAG-008).

Pipeline order:
    1. Validate query and resolve principal context + authorized scopes via
       :class:`PermissionService`. Unauthorized, cross-case, spectator, or
       empty-scope callers short-circuit immediately to an identical empty
       :class:`RetrievalResponse` (no existence hints, INV-11).
    2. Resolve ``allowed_evidence_ids`` server-side; empty returns empty without
       calling the embedder or vector index.
    3. Execute hybrid dense + sparse lexical retrieval strictly over authorized
       ``ScopeKey`` collections and deduplicate deterministically.
    4. Re-authorize every candidate via ``PermissionService.can_read_chunk``
       **before** reranking so unauthorized text never enters the reranker.
    5. Optionally rerank surviving candidates.
    6. Re-authorize every returned hit **after** reranking (handles mid-flight
       revocation). Drops happen silently with zero exclusion counts or reasons
       (INV-01, INV-02, INV-11).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from yourguilty.case_intelligence.index import IndexQueryError, ScopeKey
from yourguilty.domain.enums import PrincipalKind, Role
from yourguilty.permissions.service import PermissionService, PrincipalContext

from .hybrid import DEFAULT_CANDIDATE_LIMIT, DEFAULT_RRF_K, DEFAULT_TOP_K, FusedHit, HybridRetriever
from .rerank import Reranker

_MAX_LIMIT = 1_000


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    """Authorized retrieval request scoped to one principal, trial, and case."""

    principal_id: str
    trial_id: str
    case_id: str
    query: str
    purpose: str = "general"
    top_k: int = DEFAULT_TOP_K
    candidate_limit: int = DEFAULT_CANDIDATE_LIMIT
    rrf_k: int = DEFAULT_RRF_K
    dense_weight: float = 1.0
    lexical_weight: float = 1.0
    use_reranker: bool = True


@dataclass(frozen=True, slots=True)
class RetrievalHit:
    """One authorized retrieval result (never carries exclusion metadata)."""

    chunk_id: str
    evidence_id: str
    text: str
    score: float
    fused_score: float
    rerank_score: float | None
    reranked: bool
    dense_rank: int | None
    lexical_rank: int | None
    locator: dict[str, Any] | None
    source_kind: str | None
    extractor: str | None
    extractor_confidence: float | None
    payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class RetrievalResponse:
    """Uniform retrieval response with no exclusion counts or denial reasons."""

    hits: tuple[RetrievalHit, ...]
    rerank_applied: bool = False
    rerank_latency_ms: float | None = None


_EMPTY_RESPONSE = RetrievalResponse(hits=(), rerank_applied=False, rerank_latency_ms=None)


def resolve_scopes_for_principal(
    context: PrincipalContext,
    case_id: str,
) -> tuple[ScopeKey, ...]:
    """Return the Qdrant scopes a resolved principal may query in *case_id*."""
    if context.case_id != case_id:
        return ()
    if context.kind is PrincipalKind.SPECTATOR:
        return ()
    if context.kind is PrincipalKind.SYSTEM:
        return (
            ScopeKey.for_record(case_id),
            ScopeKey.for_judge_review(case_id),
        )
    if context.role is Role.JUDGE:
        return (
            ScopeKey.for_record(case_id),
            ScopeKey.for_judge_review(case_id),
            ScopeKey.for_private(case_id, context.principal_id),
        )
    if context.role in (Role.PROSECUTOR, Role.DEFENSE):
        return (
            ScopeKey.for_record(case_id),
            ScopeKey.for_private(case_id, context.principal_id),
        )
    if context.role is Role.JUROR:
        return (ScopeKey.for_record(case_id),)
    if context.role in (Role.DETECTIVE, Role.WITNESS, Role.SUSPECT):
        return (ScopeKey.for_private(case_id, context.principal_id),)
    return ()


def _to_retrieval_hit(
    *,
    chunk_id: str,
    evidence_id: str,
    text: str,
    score: float,
    fused_score: float,
    rerank_score: float | None,
    reranked: bool,
    dense_rank: int | None,
    lexical_rank: int | None,
    payload: Any,
) -> RetrievalHit:
    data = dict(payload) if payload is not None else {}
    raw_locator = data.get("locator")
    raw_source_kind = data.get("source_kind")
    raw_extractor = data.get("extractor")
    raw_confidence = data.get("extractor_confidence")
    return RetrievalHit(
        chunk_id=chunk_id,
        evidence_id=evidence_id,
        text=text,
        score=score,
        fused_score=fused_score,
        rerank_score=rerank_score,
        reranked=reranked,
        dense_rank=dense_rank,
        lexical_rank=lexical_rank,
        locator=dict(raw_locator) if isinstance(raw_locator, dict) else None,
        source_kind=raw_source_kind if isinstance(raw_source_kind, str) else None,
        extractor=raw_extractor if isinstance(raw_extractor, str) else None,
        extractor_confidence=(
            float(raw_confidence)
            if isinstance(raw_confidence, (int, float)) and not isinstance(raw_confidence, bool)
            else None
        ),
        payload=data,
    )


def _validate_request(request: RetrievalRequest) -> None:
    if not isinstance(request.query, str) or not request.query.strip():
        raise IndexQueryError("query must be a non-blank string")
    if (
        isinstance(request.top_k, bool)
        or not isinstance(request.top_k, int)
        or not 1 <= request.top_k <= _MAX_LIMIT
    ):
        raise IndexQueryError(f"top_k must be an integer between 1 and {_MAX_LIMIT}")
    if (
        isinstance(request.candidate_limit, bool)
        or not isinstance(request.candidate_limit, int)
        or not 1 <= request.candidate_limit <= _MAX_LIMIT
    ):
        raise IndexQueryError(f"candidate_limit must be an integer between 1 and {_MAX_LIMIT}")


class PermissionAwareRetrievalService:
    """Authoritative retrieval facade enforcing scope, hybrid search, and post-checks."""

    def __init__(
        self,
        permissions: PermissionService,
        hybrid: HybridRetriever,
        *,
        reranker: Reranker | None = None,
    ) -> None:
        if not isinstance(permissions, PermissionService):
            raise TypeError("permissions must be a PermissionService")
        if not isinstance(hybrid, HybridRetriever):
            raise TypeError("hybrid must be a HybridRetriever")
        if reranker is not None and not isinstance(reranker, Reranker):
            raise TypeError("reranker must be a Reranker")
        self._permissions = permissions
        self._hybrid = hybrid
        self._reranker = reranker

    def retrieve(
        self,
        request: RetrievalRequest,
        *,
        query_vector: Sequence[float] | None = None,
    ) -> RetrievalResponse:
        """Execute ``scope -> hybrid search -> post-check -> rerank -> post-check``."""
        _validate_request(request)

        context = self._permissions.resolve_principal_context(
            request.principal_id,
            request.trial_id,
        )
        if context is None or context.case_id != request.case_id:
            return _EMPTY_RESPONSE

        scopes = resolve_scopes_for_principal(context, request.case_id)
        if not scopes:
            return _EMPTY_RESPONSE

        allowed = self._permissions.allowed_evidence_ids(
            request.principal_id,
            request.trial_id,
            request.purpose,
        )
        if not allowed:
            return _EMPTY_RESPONSE

        candidate_cap = max(request.top_k, request.candidate_limit)
        by_chunk: dict[str, FusedHit] = {}
        for scope in scopes:
            hits = self._hybrid.search(
                scope,
                request.query,
                allowed,
                query_vector=query_vector,
                top_k=candidate_cap,
                candidate_limit=candidate_cap,
                rrf_k=request.rrf_k,
                dense_weight=request.dense_weight,
                lexical_weight=request.lexical_weight,
            )
            for hit in hits:
                existing = by_chunk.get(hit.chunk_id)
                if existing is None or (hit.score, existing.chunk_id) > (
                    existing.score,
                    hit.chunk_id,
                ):
                    by_chunk[hit.chunk_id] = hit

        merged = sorted(by_chunk.values(), key=lambda h: (-h.score, h.chunk_id))[:candidate_cap]

        # Post-check #1: unauthorized chunks never reach the reranker.
        authorized_candidates = [
            hit
            for hit in merged
            if self._permissions.can_read_chunk(
                request.principal_id,
                hit.chunk_id,
                request.trial_id,
            )
        ]
        if not authorized_candidates:
            return _EMPTY_RESPONSE

        if request.use_reranker and self._reranker is not None:
            rerank_result = self._reranker.rerank(
                request.query,
                authorized_candidates,
                top_k=candidate_cap,
            )
            # Post-check #2: re-authorize after rerank (guards mid-flight revocation).
            final_hits = [
                _to_retrieval_hit(
                    chunk_id=hit.chunk_id,
                    evidence_id=hit.evidence_id,
                    text=hit.text,
                    score=hit.score,
                    fused_score=hit.fused_score,
                    rerank_score=hit.rerank_score,
                    reranked=hit.reranked,
                    dense_rank=hit.dense_rank,
                    lexical_rank=hit.lexical_rank,
                    payload=hit.payload,
                )
                for hit in rerank_result.hits
                if self._permissions.can_read_chunk(
                    request.principal_id,
                    hit.chunk_id,
                    request.trial_id,
                )
            ][: request.top_k]
            return RetrievalResponse(
                hits=tuple(final_hits),
                rerank_applied=rerank_result.applied,
                rerank_latency_ms=rerank_result.latency_ms,
            )

        final_hits = [
            _to_retrieval_hit(
                chunk_id=hit.chunk_id,
                evidence_id=hit.evidence_id,
                text=hit.text,
                score=hit.score,
                fused_score=hit.score,
                rerank_score=None,
                reranked=False,
                dense_rank=hit.dense_rank,
                lexical_rank=hit.lexical_rank,
                payload=hit.payload,
            )
            for hit in authorized_candidates[: request.top_k]
        ]
        return RetrievalResponse(hits=tuple(final_hits), rerank_applied=False)


__all__ = [
    "PermissionAwareRetrievalService",
    "RetrievalHit",
    "RetrievalRequest",
    "RetrievalResponse",
    "resolve_scopes_for_principal",
]
