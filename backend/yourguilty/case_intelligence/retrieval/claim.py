"""Permission-aware claim-oriented retrieval (RAG-012).

Supports ``support``, ``contradict``, and ``contextualize`` intents relative to
a structured :class:`ClaimQuery`. All candidate retrieval delegates exclusively
to :class:`PermissionAwareRetrievalService` (and optionally
:class:`TemporalRetriever` for ``time_ref`` windows), so every returned passage
inherits full scope enforcement, pre/post-rerank ``can_read_chunk`` checks, and
silent-drop guarantees (INV-01, INV-02, INV-11).

Returned ``relation_hint`` values are **advisory retrieval hints**, never final
rulings or verdicts (CLAIM_LEDGER.md, RETRIEVAL_PIPELINE.md).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from yourguilty.case_intelligence.claims import ClaimLedgerService
from yourguilty.case_intelligence.index import IndexQueryError

from .service import (
    PermissionAwareRetrievalService,
    RetrievalHit,
    RetrievalRequest,
)
from .temporal import TemporalRetriever, TimeWindow

ClaimIntent = Literal["support", "contradict", "contextualize"]
RelationHint = Literal["supports_hint", "contradicts_hint", "context_hint"]

MAX_EXPANDED_QUERIES = 4

_NEGATION_RE = re.compile(
    r"\b(not|never|no|none|denied|denies|impossible|absent|nowhere|"
    r"contradicts?|contrary|instead|closed|locked|empty)\b",
    re.IGNORECASE,
)
_TIME_TOKEN_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")


@dataclass(frozen=True, slots=True)
class ClaimQuery:
    """Structured claim used to drive bounded query expansion and scoring."""

    text: str
    claim_id: str | None = None
    claim_type: str = "other"
    entities: tuple[str, ...] = ()
    time_ref: datetime | None = None
    time_tolerance_seconds: int = 900
    location: str | None = None
    predicate: str | None = None
    expected_value: str | None = None
    intent: ClaimIntent = "support"

    def __post_init__(self) -> None:
        if not isinstance(self.text, str) or not self.text.strip():
            raise IndexQueryError("ClaimQuery text must be non-blank")
        if self.intent not in ("support", "contradict", "contextualize"):
            raise IndexQueryError(f"Unsupported ClaimQuery intent: {self.intent!r}")
        if (
            isinstance(self.time_tolerance_seconds, bool)
            or not isinstance(self.time_tolerance_seconds, int)
            or self.time_tolerance_seconds < 0
        ):
            raise IndexQueryError("time_tolerance_seconds must be a non-negative integer")


@dataclass(frozen=True, slots=True)
class ClaimPassage:
    """One authorized passage annotated with an advisory retrieval relation hint."""

    hit: RetrievalHit
    score: float
    base_score: float
    intent: ClaimIntent
    relation_hint: RelationHint
    matched_entities: tuple[str, ...]
    hint_signals: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ClaimRetrievalResponse:
    """Uniform claim-oriented retrieval output without exclusion metadata."""

    hits: tuple[ClaimPassage, ...]
    intent: ClaimIntent
    rerank_applied: bool = False
    rerank_latency_ms: float | None = None


def expand_claim_queries(claim: ClaimQuery) -> tuple[str, ...]:
    """Deterministically expand *claim* into at most four bounded search queries."""
    queries: list[str] = [claim.text.strip()]
    entity_text = " ".join(e.strip() for e in claim.entities if e.strip())
    anchor_parts = [p for p in (entity_text, claim.location or "", claim.predicate or "") if p]

    if claim.intent == "support":
        support_parts = list(anchor_parts)
        if claim.expected_value:
            support_parts.append(claim.expected_value)
        if support_parts:
            queries.append(" ".join(support_parts))
    elif claim.intent == "contradict":
        if anchor_parts:
            queries.append(" ".join(anchor_parts))
            queries.append(f"{' '.join(anchor_parts)} not never absent denied contrary")
        else:
            queries.append(f"{claim.text.strip()} not never absent denied contrary")
        if claim.time_ref is not None:
            hhmm = claim.time_ref.strftime("%H:%M")
            time_parts = [p for p in (entity_text, hhmm, claim.location or "") if p]
            queries.append(" ".join(time_parts))
    else:  # contextualize
        if anchor_parts:
            queries.append(" ".join(anchor_parts))
        if claim.location and entity_text:
            queries.append(f"{entity_text} {claim.location}")

    # Deduplicate preserving order, capped to MAX_EXPANDED_QUERIES.
    deduped: list[str] = []
    seen: set[str] = set()
    for q in queries:
        norm = " ".join(q.split())
        if norm and norm.casefold() not in seen:
            seen.add(norm.casefold())
            deduped.append(norm)
        if len(deduped) >= MAX_EXPANDED_QUERIES:
            break
    return tuple(deduped)


def _assess_signals(
    claim: ClaimQuery,
    hit: RetrievalHit,
    *,
    temporal_matched: bool,
) -> tuple[tuple[str, ...], tuple[str, ...], RelationHint, float]:
    """Compute advisory signals, relation hint, and deterministic score bonus."""
    text_cf = hit.text.casefold()
    matched_entities = tuple(
        entity for entity in claim.entities if entity.strip() and entity.casefold() in text_cf
    )
    signals: list[str] = []
    if matched_entities:
        signals.append("entity_overlap")

    location_hit = bool(claim.location and claim.location.casefold() in text_cf)
    if location_hit:
        signals.append("location_match")

    if temporal_matched:
        signals.append("time_window_match")

    has_negation = bool(_NEGATION_RE.search(hit.text))
    if has_negation:
        signals.append("negation_marker")

    expected_hit = bool(claim.expected_value and claim.expected_value.casefold() in text_cf)
    if expected_hit:
        signals.append("expected_value_match")

    # Detect explicit value/time mismatch when anchor context matches.
    conflicting_value = False
    if claim.expected_value and not expected_hit and (matched_entities or location_hit):
        claim_times = set(_TIME_TOKEN_RE.findall(claim.expected_value))
        hit_times = set(_TIME_TOKEN_RE.findall(hit.text))
        if claim_times and hit_times and not (claim_times & hit_times):
            conflicting_value = True
            signals.append("conflicting_time_value")
        elif claim.expected_value.casefold() not in text_cf and has_negation:
            conflicting_value = True
            signals.append("negated_expected_value")

    if (
        conflicting_value
        or (has_negation and (matched_entities or location_hit or temporal_matched))
    ):
        hint: RelationHint = "contradicts_hint"
    elif expected_hit and (matched_entities or location_hit or temporal_matched):
        hint = "supports_hint"
    elif not has_negation and matched_entities and (location_hit or temporal_matched):
        hint = "supports_hint"
    else:
        hint = "context_hint"

    bonus = 0.0
    if claim.intent == "support":
        if hint == "supports_hint":
            bonus += 0.30
        if expected_hit:
            bonus += 0.20
        bonus += 0.10 * len(matched_entities)
        if location_hit:
            bonus += 0.10
        if temporal_matched:
            bonus += 0.10
    elif claim.intent == "contradict":
        if hint == "contradicts_hint":
            bonus += 0.45
        if conflicting_value:
            bonus += 0.25
        if has_negation:
            bonus += 0.15
        bonus += 0.10 * len(matched_entities)
        if location_hit:
            bonus += 0.10
        if temporal_matched:
            bonus += 0.10
    else:  # contextualize
        if hint == "context_hint":
            bonus += 0.15
        bonus += 0.10 * len(matched_entities)
        if location_hit:
            bonus += 0.15
        if temporal_matched:
            bonus += 0.15

    return matched_entities, tuple(signals), hint, bonus


class ClaimRetriever:
    """Retrieve authorized passages oriented around a structured claim."""

    def __init__(
        self,
        retrieval_service: PermissionAwareRetrievalService,
        *,
        temporal_retriever: TemporalRetriever | None = None,
        claim_ledger: ClaimLedgerService | None = None,
    ) -> None:
        if not isinstance(retrieval_service, PermissionAwareRetrievalService):
            raise TypeError("retrieval_service must be a PermissionAwareRetrievalService")
        if temporal_retriever is not None and not isinstance(temporal_retriever, TemporalRetriever):
            raise TypeError("temporal_retriever must be a TemporalRetriever")
        if claim_ledger is not None and not isinstance(claim_ledger, ClaimLedgerService):
            raise TypeError("claim_ledger must be a ClaimLedgerService")
        self._service = retrieval_service
        self._temporal = temporal_retriever
        self._ledger = claim_ledger

    def retrieve(
        self,
        *,
        principal_id: str,
        trial_id: str,
        case_id: str,
        claim: ClaimQuery,
        purpose: str = "claim_retrieval",
        top_k: int = 8,
        candidate_limit: int = 50,
        query_vector: Sequence[float] | None = None,
        use_reranker: bool = True,
    ) -> ClaimRetrievalResponse:
        """Execute bounded claim-oriented retrieval strictly inside authorized scopes."""
        if not isinstance(claim, ClaimQuery):
            raise TypeError("claim must be a ClaimQuery")

        # If referencing a stored claim and ledger is wired, enforce claim visibility first.
        if claim.claim_id is not None and self._ledger is not None:
            if self._ledger.get_claim_view(principal_id, claim.claim_id, trial_id) is None:
                return ClaimRetrievalResponse(hits=(), intent=claim.intent)

        queries = expand_claim_queries(claim)
        best_by_chunk: dict[str, RetrievalHit] = {}
        rerank_applied = False
        rerank_latency_ms: float | None = None

        for query_text in queries:
            resp = self._service.retrieve(
                RetrievalRequest(
                    principal_id=principal_id,
                    trial_id=trial_id,
                    case_id=case_id,
                    query=query_text,
                    purpose=purpose,
                    top_k=max(top_k, candidate_limit),
                    candidate_limit=max(top_k, candidate_limit),
                    use_reranker=use_reranker,
                ),
                query_vector=query_vector,
            )
            if resp.rerank_applied:
                rerank_applied = True
                rerank_latency_ms = resp.rerank_latency_ms
            for hit in resp.hits:
                existing = best_by_chunk.get(hit.chunk_id)
                if existing is None or (hit.score, existing.chunk_id) > (
                    existing.score,
                    hit.chunk_id,
                ):
                    best_by_chunk[hit.chunk_id] = hit

        temporal_chunk_ids: set[str] = set()
        if claim.time_ref is not None and self._temporal is not None:
            t_resp = self._temporal.retrieve(
                RetrievalRequest(
                    principal_id=principal_id,
                    trial_id=trial_id,
                    case_id=case_id,
                    query=claim.text,
                    purpose=purpose,
                    top_k=max(top_k, candidate_limit),
                    candidate_limit=max(top_k, candidate_limit),
                    use_reranker=False,
                ),
                window=TimeWindow(
                    target=claim.time_ref,
                    tolerance_seconds=claim.time_tolerance_seconds,
                ),
                reference_date=claim.time_ref.date(),
                query_vector=query_vector,
            )
            for item in t_resp.hits:
                temporal_chunk_ids.add(item.hit.chunk_id)
                if item.hit.chunk_id not in best_by_chunk:
                    best_by_chunk[item.hit.chunk_id] = item.hit

        passages: list[ClaimPassage] = []
        for hit in best_by_chunk.values():
            matched_entities, signals, hint, bonus = _assess_signals(
                claim,
                hit,
                temporal_matched=hit.chunk_id in temporal_chunk_ids,
            )
            passages.append(
                ClaimPassage(
                    hit=hit,
                    score=hit.score + bonus,
                    base_score=hit.score,
                    intent=claim.intent,
                    relation_hint=hint,
                    matched_entities=matched_entities,
                    hint_signals=signals,
                )
            )

        passages.sort(key=lambda p: (-p.score, p.hit.chunk_id))
        return ClaimRetrievalResponse(
            hits=tuple(passages[:top_k]),
            intent=claim.intent,
            rerank_applied=rerank_applied,
            rerank_latency_ms=rerank_latency_ms,
        )


__all__ = [
    "MAX_EXPANDED_QUERIES",
    "ClaimIntent",
    "ClaimPassage",
    "ClaimQuery",
    "ClaimRetrievalResponse",
    "ClaimRetriever",
    "RelationHint",
    "expand_claim_queries",
]
