"""Hybrid dense + sparse lexical retrieval with Reciprocal Rank Fusion (RAG-006).

Both retrieval legs execute exclusively through :class:`QdrantIndex` using the
same typed :class:`ScopeKey`, server-built filter, and row-level post-checks.
Results are fused deterministically by chunk ID using:

    score(c) = sum_i weight_i / (k + rank_i(c))

where ``rank_i`` is 1-based and duplicate ``chunk_id`` entries within a single
ranked list are ignored so a list cannot self-boost. Tie-breaking is strictly
deterministic by ``(-score, chunk_id)``. No exclusion counts or reasons are ever
returned (INV-01, INV-02, INV-08).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from yourguilty.case_intelligence.embed import EmbeddingService
from yourguilty.case_intelligence.index import (
    IndexHit,
    IndexQueryError,
    QdrantIndex,
    ScopeKey,
    validate_evidence_ids,
    validate_lexical_query,
)

DEFAULT_RRF_K = 60
DEFAULT_TOP_K = 8
DEFAULT_CANDIDATE_LIMIT = 50
_MAX_LIMIT = 1_000


@dataclass(frozen=True, slots=True)
class FusedHit:
    """One deduplicated hybrid search result carrying its RRF score and ranks."""

    point_id: str
    chunk_id: str
    evidence_id: str
    text: str
    score: float
    dense_rank: int | None
    lexical_rank: int | None
    dense_score: float | None
    lexical_score: float | None
    payload: Mapping[str, Any]


def _validate_positive_int(value: int, name: str, *, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise IndexQueryError(f"{name} must be a positive integer")
    if maximum is not None and value > maximum:
        raise IndexQueryError(f"{name} must be between 1 and {maximum}")
    return value


def _validate_weight(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise IndexQueryError(f"{name} must be a finite non-negative number")
    number = float(value)
    if not math.isfinite(number) or number < 0.0:
        raise IndexQueryError(f"{name} must be a finite non-negative number")
    return number


def reciprocal_rank_fusion(
    dense_hits: Sequence[IndexHit],
    lexical_hits: Sequence[IndexHit],
    *,
    k: int = DEFAULT_RRF_K,
    dense_weight: float = 1.0,
    lexical_weight: float = 1.0,
) -> list[FusedHit]:
    """Fuse ranked dense and lexical hits deterministically using RRF.

    Duplicate ``chunk_id`` entries within the same input list are ignored after
    their first occurrence. Final ordering is ``(-score, chunk_id)``.
    """
    rrf_k = _validate_positive_int(k, "k")
    d_weight = _validate_weight(dense_weight, "dense_weight")
    l_weight = _validate_weight(lexical_weight, "lexical_weight")
    if d_weight == 0.0 and l_weight == 0.0:
        raise IndexQueryError("at least one of dense_weight or lexical_weight must be positive")

    entries: dict[str, dict[str, Any]] = {}

    if d_weight > 0.0:
        seen_dense: set[str] = set()
        rank = 0
        for hit in dense_hits:
            if hit.chunk_id in seen_dense:
                continue
            seen_dense.add(hit.chunk_id)
            rank += 1
            entry = entries.setdefault(
                hit.chunk_id,
                {
                    "hit": hit,
                    "score": 0.0,
                    "dense_rank": None,
                    "lexical_rank": None,
                    "dense_score": None,
                    "lexical_score": None,
                },
            )
            entry["score"] += d_weight / (rrf_k + rank)
            entry["dense_rank"] = rank
            entry["dense_score"] = hit.score

    if l_weight > 0.0:
        seen_lexical: set[str] = set()
        rank = 0
        for hit in lexical_hits:
            if hit.chunk_id in seen_lexical:
                continue
            seen_lexical.add(hit.chunk_id)
            rank += 1
            entry = entries.setdefault(
                hit.chunk_id,
                {
                    "hit": hit,
                    "score": 0.0,
                    "dense_rank": None,
                    "lexical_rank": None,
                    "dense_score": None,
                    "lexical_score": None,
                },
            )
            entry["score"] += l_weight / (rrf_k + rank)
            entry["lexical_rank"] = rank
            entry["lexical_score"] = hit.score

    fused = [
        FusedHit(
            point_id=item["hit"].point_id,
            chunk_id=item["hit"].chunk_id,
            evidence_id=item["hit"].evidence_id,
            text=item["hit"].text,
            score=float(item["score"]),
            dense_rank=item["dense_rank"],
            lexical_rank=item["lexical_rank"],
            dense_score=item["dense_score"],
            lexical_score=item["lexical_score"],
            payload=MappingProxyType(dict(item["hit"].payload)),
        )
        for item in entries.values()
    ]
    fused.sort(key=lambda h: (-h.score, h.chunk_id))
    return fused


def _filter_authorized(
    hits: Sequence[IndexHit],
    scope: ScopeKey,
    allowed: frozenset[str],
) -> list[IndexHit]:
    """Belt-and-suspenders authorization check prior to fusion."""
    return [
        hit
        for hit in hits
        if hit.evidence_id in allowed
        and hit.payload.get("case_id") == scope.case_id
        and hit.payload.get("scope_key") == scope.scope_key
    ]


class HybridRetriever:
    """Run scoped dense and sparse lexical searches and fuse them with RRF."""

    def __init__(
        self,
        index: QdrantIndex,
        embedder: EmbeddingService | None = None,
    ) -> None:
        if not isinstance(index, QdrantIndex):
            raise TypeError("index must be a QdrantIndex")
        if embedder is not None:
            if not isinstance(embedder, EmbeddingService):
                raise TypeError("embedder must be an EmbeddingService")
            index.embedding.require_compatible(embedder.metadata)
        self._index = index
        self._embedder = embedder

    def search(
        self,
        scope: ScopeKey,
        query_text: str,
        allowed_evidence_ids: Iterable[str],
        *,
        query_vector: Sequence[float] | None = None,
        top_k: int = DEFAULT_TOP_K,
        candidate_limit: int = DEFAULT_CANDIDATE_LIMIT,
        rrf_k: int = DEFAULT_RRF_K,
        dense_weight: float = 1.0,
        lexical_weight: float = 1.0,
    ) -> list[FusedHit]:
        """Search one authorized scope using both dense and sparse lexical vectors."""
        validated_query = validate_lexical_query(query_text)
        allowed = validate_evidence_ids(allowed_evidence_ids)
        limit_top = _validate_positive_int(top_k, "top_k", maximum=_MAX_LIMIT)
        limit_candidates = _validate_positive_int(
            candidate_limit,
            "candidate_limit",
            maximum=_MAX_LIMIT,
        )
        rrf_k_valid = _validate_positive_int(rrf_k, "rrf_k")
        d_weight = _validate_weight(dense_weight, "dense_weight")
        l_weight = _validate_weight(lexical_weight, "lexical_weight")
        if d_weight == 0.0 and l_weight == 0.0:
            raise IndexQueryError("at least one of dense_weight or lexical_weight must be positive")

        if not allowed:
            return []

        effective_limit = max(limit_top, limit_candidates)
        allowed_set = frozenset(allowed)

        dense_hits: list[IndexHit] = []
        if d_weight > 0.0:
            if query_vector is not None:
                vec = query_vector
            elif self._embedder is not None:
                vec = self._embedder.embed_query(validated_query)
            else:
                raise IndexQueryError("query_vector or an embedder is required for dense search")
            dense_hits = _filter_authorized(
                self._index.search(scope, vec, allowed, limit=effective_limit),
                scope,
                allowed_set,
            )

        lexical_hits: list[IndexHit] = []
        if l_weight > 0.0:
            lexical_hits = _filter_authorized(
                self._index.search_lexical(scope, validated_query, allowed, limit=effective_limit),
                scope,
                allowed_set,
            )

        fused = reciprocal_rank_fusion(
            dense_hits,
            lexical_hits,
            k=rrf_k_valid,
            dense_weight=d_weight,
            lexical_weight=l_weight,
        )
        return fused[:limit_top]


__all__ = [
    "DEFAULT_CANDIDATE_LIMIT",
    "DEFAULT_RRF_K",
    "DEFAULT_TOP_K",
    "FusedHit",
    "HybridRetriever",
    "reciprocal_rank_fusion",
]
