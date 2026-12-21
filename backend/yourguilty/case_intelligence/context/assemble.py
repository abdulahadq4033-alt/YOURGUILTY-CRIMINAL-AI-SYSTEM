"""Prompt-ready context assembly with neighbor expansion and citations (RAG-013).

Enforces three invariants before any retrieved evidence reaches an LLM prompt:
- **Re-authorization:** when ``permissions`` is supplied, both primary hits and
  expanded neighbor chunks are authorized via ``PermissionService.can_read_chunk``
  (unauthorized neighbors are silently dropped, INV-01/02/11).
- **Verified provenance:** every passage carries a verified <=200-char
  :class:`Citation`, and derived passages are explicitly flagged with extractor
  confidence.
- **Untrusted-content framing:** passage bodies are wrapped in explicit
  ``<evidence_passage>`` delimiters and carry recomputed heuristic
  ``injection_suspect`` annotations (INV-10, ING-015).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from yourguilty.case_intelligence.ingest.chunk import (
    detect_injection_annotations,
    load_chunk_neighbors,
)
from yourguilty.case_intelligence.retrieval import RetrievalHit
from yourguilty.case_intelligence.schemas import Citation
from yourguilty.domain.enums import SourceKind
from yourguilty.domain.models import Locator
from yourguilty.permissions.service import PermissionService

from .citations import (
    DEFAULT_OCR_SIMILARITY_THRESHOLD,
    MAX_QUOTE_CHARS,
    build_citation,
)

DEFAULT_TOKEN_BUDGET = 2_000


@dataclass(frozen=True, slots=True)
class ContextPassage:
    """One verified, header-prefixed passage ready for prompt assembly."""

    chunk_id: str
    evidence_id: str
    locator: Locator
    source_kind: SourceKind
    extractor: str | None
    extractor_confidence: float | None
    is_derived: bool
    citation: Citation
    quote_verified: bool
    header: str
    text: str
    annotations: tuple[str, ...]
    estimated_tokens: int
    neighbor_chunk_ids: tuple[str, ...]
    score: float


@dataclass(frozen=True, slots=True)
class AssembledContext:
    """Bounded prompt-ready context bundle without exclusion metadata."""

    passages: tuple[ContextPassage, ...]
    formatted_text: str
    estimated_tokens: int
    token_budget: int
    truncated: bool


def estimate_tokens(text: str) -> int:
    """Deterministic ~4-chars-per-token estimator (avoids external tokenizer deps)."""
    if not text:
        return 0
    return math.ceil(len(text) / 4)


def _format_locator(locator: Locator) -> str:
    if locator.page is not None:
        return f"p.{locator.page}"
    if locator.t_start_ms is not None:
        if locator.t_end_ms is not None:
            return f"t={locator.t_start_ms}-{locator.t_end_ms}ms"
        return f"t={locator.t_start_ms}ms"
    if locator.frame is not None:
        return f"frame={locator.frame}"
    return "loc=unspecified"


def _resolve_locator(raw: Mapping[str, object] | None) -> Locator:
    if isinstance(raw, Mapping) and raw:
        try:
            return Locator.model_validate(dict(raw))
        except Exception:
            pass
    return Locator(page=1)


def _resolve_source_kind(value: str | None) -> SourceKind:
    if value == SourceKind.DERIVED.value:
        return SourceKind.DERIVED
    return SourceKind.ORIGINAL


def build_passage_header(
    *,
    title: str,
    source_kind: SourceKind,
    locator: Locator,
    extractor: str | None = None,
    extractor_confidence: float | None = None,
    label_safe_scope: str | None = None,
) -> str:
    """Build a label-safe contextual header flagging derived passages with confidence."""
    if source_kind is SourceKind.DERIVED:
        conf_label = (
            f"conf={extractor_confidence:.2f}"
            if extractor_confidence is not None
            else "conf=unknown"
        )
        src_part = (
            f"derived/{extractor} ({conf_label})"
            if extractor
            else f"derived ({conf_label})"
        )
    else:
        src_part = "original"

    parts = [title.strip() or "evidence", src_part, _format_locator(locator)]
    if label_safe_scope:
        parts.append(label_safe_scope)
    return "[" + " | ".join(parts) + "]"


def _format_passage_block(passage: ContextPassage) -> str:
    ann = f" annotations={','.join(passage.annotations)}" if passage.annotations else ""
    derived_attr = "true" if passage.is_derived else "false"
    return (
        f'<evidence_passage id="{passage.chunk_id}" evidence_id="{passage.evidence_id}" '
        f'derived="{derived_attr}"{ann}>\n'
        f"{passage.header}\n"
        f"{passage.text}\n"
        f"</evidence_passage>"
    )


def assemble_context(
    hits: Sequence[RetrievalHit],
    *,
    token_budget: int = DEFAULT_TOKEN_BUDGET,
    session: Session | None = None,
    permissions: PermissionService | None = None,
    principal_id: str | None = None,
    trial_id: str | None = None,
    expand_neighbors: bool = True,
    titles_by_evidence: Mapping[str, str] | None = None,
    quote_overrides: Mapping[str, str] | None = None,
    max_quote_chars: int = MAX_QUOTE_CHARS,
    allow_ocr_tolerance: bool = False,
    ocr_similarity_threshold: float = DEFAULT_OCR_SIMILARITY_THRESHOLD,
) -> AssembledContext:
    """Assemble deduplicated, authorized, citation-verified passages within *token_budget*."""
    if isinstance(token_budget, bool) or not isinstance(token_budget, int) or token_budget < 1:
        raise ValueError("token_budget must be a positive integer")

    # Deduplicate by chunk_id keeping highest score, deterministic tie-break.
    best_by_chunk: dict[str, RetrievalHit] = {}
    for hit in hits:
        existing = best_by_chunk.get(hit.chunk_id)
        if existing is None or (hit.score, existing.chunk_id) > (existing.score, hit.chunk_id):
            best_by_chunk[hit.chunk_id] = hit

    ordered = sorted(best_by_chunk.values(), key=lambda h: (-h.score, h.chunk_id))
    can_check = permissions is not None and principal_id is not None and trial_id is not None

    assembled: list[ContextPassage] = []
    used_tokens = 0
    truncated = False

    for hit in ordered:
        if can_check and not permissions.can_read_chunk(principal_id, hit.chunk_id, trial_id):
            continue

        locator = _resolve_locator(hit.locator)
        source_kind = _resolve_source_kind(hit.source_kind)
        is_derived = source_kind is SourceKind.DERIVED
        title = (
            titles_by_evidence.get(hit.evidence_id, hit.evidence_id)
            if titles_by_evidence
            else hit.evidence_id
        )

        # Citation MUST verify against the primary chunk's own text (not neighbor text).
        override_quote = quote_overrides.get(hit.chunk_id) if quote_overrides else None
        built = build_citation(
            evidence_id=hit.evidence_id,
            locator=locator,
            source_text=hit.text,
            quote=override_quote,
            max_chars=max_quote_chars,
            allow_ocr_tolerance=allow_ocr_tolerance,
            ocr_similarity_threshold=ocr_similarity_threshold,
            require_verified=True,
        )

        expanded_parts: list[str] = []
        neighbor_ids: list[str] = []
        if expand_neighbors and session is not None:
            neighbors = load_chunk_neighbors(session, hit.chunk_id)
            if neighbors is not None:
                if neighbors.previous is not None and (
                    not can_check
                    or permissions.can_read_chunk(principal_id, neighbors.previous.id, trial_id)
                ):
                    expanded_parts.append(neighbors.previous.text)
                    neighbor_ids.append(neighbors.previous.id)
                expanded_parts.append(hit.text)
                if neighbors.next is not None and (
                    not can_check
                    or permissions.can_read_chunk(principal_id, neighbors.next.id, trial_id)
                ):
                    expanded_parts.append(neighbors.next.text)
                    neighbor_ids.append(neighbors.next.id)
            else:
                expanded_parts.append(hit.text)
        else:
            expanded_parts.append(hit.text)

        merged_text = "\n\n".join(part.strip() for part in expanded_parts if part.strip())
        annotations = detect_injection_annotations(merged_text)
        header = build_passage_header(
            title=title,
            source_kind=source_kind,
            locator=locator,
            extractor=hit.extractor,
            extractor_confidence=hit.extractor_confidence,
        )
        candidate = ContextPassage(
            chunk_id=hit.chunk_id,
            evidence_id=hit.evidence_id,
            locator=locator,
            source_kind=source_kind,
            extractor=hit.extractor,
            extractor_confidence=hit.extractor_confidence,
            is_derived=is_derived,
            citation=built.citation,
            quote_verified=built.verification.verified,
            header=header,
            text=merged_text,
            annotations=annotations,
            estimated_tokens=0,
            neighbor_chunk_ids=tuple(neighbor_ids),
            score=hit.score,
        )
        block = _format_passage_block(candidate)
        block_tokens = estimate_tokens(block)
        if used_tokens + block_tokens > token_budget:
            truncated = True
            continue

        assembled.append(
            ContextPassage(
                chunk_id=candidate.chunk_id,
                evidence_id=candidate.evidence_id,
                locator=candidate.locator,
                source_kind=candidate.source_kind,
                extractor=candidate.extractor,
                extractor_confidence=candidate.extractor_confidence,
                is_derived=candidate.is_derived,
                citation=candidate.citation,
                quote_verified=candidate.quote_verified,
                header=candidate.header,
                text=candidate.text,
                annotations=candidate.annotations,
                estimated_tokens=block_tokens,
                neighbor_chunk_ids=candidate.neighbor_chunk_ids,
                score=candidate.score,
            )
        )
        used_tokens += block_tokens

    formatted_text = "\n\n".join(_format_passage_block(p) for p in assembled)
    return AssembledContext(
        passages=tuple(assembled),
        formatted_text=formatted_text,
        estimated_tokens=used_tokens,
        token_budget=token_budget,
        truncated=truncated,
    )


__all__ = [
    "DEFAULT_TOKEN_BUDGET",
    "AssembledContext",
    "ContextPassage",
    "assemble_context",
    "build_passage_header",
    "estimate_tokens",
]
