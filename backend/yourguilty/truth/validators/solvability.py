"""Deterministic solvability checker: reject trivial or unsolvable cases (TRU-015).

Models each evidence item's entailment over culprit-identifying event/fact IDs:
- ``unsolvable``: even ALL authentic evidence combined cannot cover the required facts.
- ``trivial``: a single evidence item alone covers ALL required facts.
- ``solvable-nontrivial``: minimum covering set size is ``>= min_evidence_count`` (default 2).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import combinations
from typing import Literal

from pydantic import BaseModel, ConfigDict

from yourguilty.truth.schemas import TruthPackage

SolvabilityStatus = Literal["solvable-nontrivial", "trivial", "unsolvable"]


class SolvabilityReport(BaseModel):
    """Result of minimal-evidence-set solvability analysis."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    status: SolvabilityStatus
    required_event_ids: tuple[str, ...]
    min_evidence_set: tuple[str, ...] = ()
    detail: str


def check_solvability(
    package: TruthPackage,
    *,
    required_event_ids: Sequence[str] | None = None,
    evidence_entailments: Mapping[str, Sequence[str]] | None = None,
    min_evidence_count: int = 2,
    max_search_size: int = 6,
) -> SolvabilityReport:
    """Classify *package* as ``solvable-nontrivial``, ``trivial``, or ``unsolvable``."""
    if min_evidence_count < 2:
        raise ValueError("min_evidence_count must be >= 2")

    if required_event_ids is None:
        # Default required proof: distinct events in which the culprit directly acted.
        req = {
            ev.event_id
            for ev in package.true_events
            if package.culprit_character_id in ev.actors
        }
    else:
        req = set(required_event_ids)

    if not req:
        return SolvabilityReport(
            case_id=package.case_id,
            status="unsolvable",
            required_event_ids=(),
            detail="No culprit-identifying required events defined.",
        )

    if evidence_entailments is not None:
        ev_map = {k: set(v) & req for k, v in evidence_entailments.items() if set(v) & req}
    else:
        ev_map = {
            origin.evidence_id: set(origin.origin_event_ids) & req
            for origin in package.evidence_origins
            if origin.authenticity == "authentic" and (set(origin.origin_event_ids) & req)
        }

    covered_all: set[str] = set()
    for facts in ev_map.values():
        covered_all.update(facts)

    missing = sorted(req - covered_all)
    if missing:
        return SolvabilityReport(
            case_id=package.case_id,
            status="unsolvable",
            required_event_ids=tuple(sorted(req)),
            detail=f"Missing authentic evidence coverage for event(s): {', '.join(missing)}",
        )

    ev_ids = sorted(ev_map.keys())
    limit = min(len(ev_ids), max_search_size)
    for size in range(1, limit + 1):
        for subset in combinations(ev_ids, size):
            union: set[str] = set()
            for eid in subset:
                union.update(ev_map[eid])
            if req <= union:
                if size < min_evidence_count:
                    return SolvabilityReport(
                        case_id=package.case_id,
                        status="trivial",
                        required_event_ids=tuple(sorted(req)),
                        min_evidence_set=subset,
                        detail=(
                            f"Single/small evidence set {subset} solves the case "
                            f"(size {size} < min_evidence_count {min_evidence_count})."
                        ),
                    )
                return SolvabilityReport(
                    case_id=package.case_id,
                    status="solvable-nontrivial",
                    required_event_ids=tuple(sorted(req)),
                    min_evidence_set=subset,
                    detail=(
                        f"Minimum authentic evidence set has size {size}: {', '.join(subset)}."
                    ),
                )

    return SolvabilityReport(
        case_id=package.case_id,
        status="solvable-nontrivial",
        required_event_ids=tuple(sorted(req)),
        detail=f"No subset up to size {limit} covers all facts; full set covers all.",
    )


__all__ = ["SolvabilityReport", "SolvabilityStatus", "check_solvability"]
