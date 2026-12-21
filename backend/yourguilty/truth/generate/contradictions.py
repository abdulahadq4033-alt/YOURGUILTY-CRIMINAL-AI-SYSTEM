"""Contradiction planner and resolution-path validator (TRU-012)."""

from __future__ import annotations

from collections.abc import Sequence

from yourguilty.truth.schemas import (
    BeliefRecord,
    EvidenceOrigin,
    PlantedContradiction,
    TruthRef,
)


class ContradictionPlanError(ValueError):
    """Raised when a planned contradiction lacks resolvable backing evidence."""


def plan_contradictions(
    *,
    beliefs: Sequence[BeliefRecord],
    evidence_origins: Sequence[EvidenceOrigin],
    max_count: int = 3,
) -> tuple[PlantedContradiction, ...]:
    """Select fabricated/mistaken belief vs linked evidence pairs with resolution paths."""
    if max_count < 0:
        raise ValueError("max_count must be >= 0")
    origins_by_event: dict[str, list[EvidenceOrigin]] = {}
    for origin in evidence_origins:
        for ev_id in origin.origin_event_ids:
            origins_by_event.setdefault(ev_id, []).append(origin)

    planned: list[PlantedContradiction] = []
    idx = 0
    for belief in beliefs:
        if len(planned) >= max_count:
            break
        if belief.relation_to_truth not in {"fabricated", "mistaken"}:
            continue
        matching: list[EvidenceOrigin] = []
        for ev_id in belief.about_event_ids:
            for origin in origins_by_event.get(ev_id, ()):
                if origin.authenticity == "authentic" and origin not in matching:
                    matching.append(origin)
        if not matching:
            continue
        idx += 1
        primary = matching[0]
        resolvable = tuple(
            TruthRef(kind="evidence", ref_id=orig.evidence_id) for orig in matching
        )
        planned.append(
            PlantedContradiction(
                pc_id=f"pc_{idx:02d}",
                a_ref=TruthRef(kind="belief", ref_id=belief.belief_id),
                b_ref=TruthRef(kind="evidence", ref_id=primary.evidence_id),
                explanation=(
                    f"{belief.relation_to_truth.capitalize()} belief '{belief.belief_id}' "
                    f"conflicts with authentic evidence '{primary.evidence_id}'."
                ),
                resolvable_by=resolvable,
            )
        )
    return tuple(planned)


def verify_contradiction_resolutions(
    contradictions: Sequence[PlantedContradiction],
    evidence_origins: Sequence[EvidenceOrigin],
) -> None:
    """Raise ``ContradictionPlanError`` if any contradiction lacks valid resolution evidence."""
    valid_ev = {origin.evidence_id for origin in evidence_origins}
    for pc in contradictions:
        ev_refs = [r.ref_id for r in pc.resolvable_by if r.kind == "evidence"]
        if not ev_refs:
            raise ContradictionPlanError(
                f"Planted contradiction '{pc.pc_id}' has no evidence resolution path"
            )
        for ref_id in ev_refs:
            if ref_id not in valid_ev:
                raise ContradictionPlanError(
                    f"Planted contradiction '{pc.pc_id}' resolves via missing evidence '{ref_id}'"
                )


__all__ = [
    "ContradictionPlanError",
    "plan_contradictions",
    "verify_contradiction_resolutions",
]
