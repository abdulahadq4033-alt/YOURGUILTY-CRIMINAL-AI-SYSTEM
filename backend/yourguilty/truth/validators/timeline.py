"""Deterministic timeline, spatial, travel, and alibi validators (TRU-004).

Authoritative checks for:
- Time ordering on ``TrueEvent`` and ``PresenceInterval`` spans.
- Place graph integrity and connectivity.
- Shortest-path travel feasibility across ``travel_matrix``.
- Simultaneous location / alibi overlaps per character.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from yourguilty.truth.schemas import Place, TravelEdge, TruthPackage

ValidationSeverity = Literal["error", "warning"]


class ValidationIssue(BaseModel):
    """Single machine-readable deterministic validation finding."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    severity: ValidationSeverity
    code: str
    message: str
    validator: str = "timeline"
    ref_ids: tuple[str, ...] = ()


class ValidationReport(BaseModel):
    """Aggregated machine-readable validation report."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    issues: tuple[ValidationIssue, ...] = ()

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        """Return only error-severity issues."""
        return tuple(issue for issue in self.issues if issue.severity == "error")

    @property
    def warnings(self) -> tuple[ValidationIssue, ...]:
        """Return only warning-severity issues."""
        return tuple(issue for issue in self.issues if issue.severity == "warning")

    @property
    def is_valid(self) -> bool:
        """Return ``True`` when zero error-severity issues were reported."""
        return not any(issue.severity == "error" for issue in self.issues)

    def merge(self, *others: ValidationReport) -> ValidationReport:
        """Combine multiple validation reports preserving issue order."""
        combined = list(self.issues)
        for other in others:
            combined.extend(other.issues)
        return ValidationReport(case_id=self.case_id, issues=tuple(combined))


@dataclass(frozen=True)
class _LocationSpan:
    character_id: str
    place_id: str
    t_start: datetime
    t_end: datetime
    is_point: bool
    source_kind: Literal["presence", "event"]
    ref_id: str


def _is_aware(dt: datetime) -> bool:
    return dt.tzinfo is not None and dt.utcoffset() is not None


def compute_shortest_travel_seconds(
    places: tuple[Place, ...],
    travel_matrix: tuple[TravelEdge, ...],
) -> dict[tuple[str, str], int]:
    """Compute all-pairs shortest travel times in seconds via Floyd–Warshall.

    Directed edges are respected when both ``(a, b)`` and ``(b, a)`` are declared;
    when only one direction is present, the reverse edge defaults to the same cost.
    """
    node_ids: set[str] = {p.place_id for p in places}
    explicit: set[tuple[str, str]] = set()
    dist: dict[tuple[str, str], int] = {}

    for edge in travel_matrix:
        if edge.min_travel_seconds < 0:
            continue
        node_ids.add(edge.from_place_id)
        node_ids.add(edge.to_place_id)
        key = (edge.from_place_id, edge.to_place_id)
        explicit.add(key)
        prev = dist.get(key)
        if prev is None or edge.min_travel_seconds < prev:
            dist[key] = edge.min_travel_seconds

    # Symmetrize unidirectional edges when the reverse cost is not explicitly given.
    for (src, dst), cost in list(dist.items()):
        rev = (dst, src)
        if rev not in explicit:
            prev = dist.get(rev)
            if prev is None or cost < prev:
                dist[rev] = cost

    for node in node_ids:
        dist[(node, node)] = 0

    ordered = sorted(node_ids)
    for mid in ordered:
        for src in ordered:
            sm = dist.get((src, mid))
            if sm is None:
                continue
            for dst in ordered:
                md = dist.get((mid, dst))
                if md is None:
                    continue
                candidate = sm + md
                cur = dist.get((src, dst))
                if cur is None or candidate < cur:
                    dist[(src, dst)] = candidate
    return dist


def _check_places_and_connectivity(
    package: TruthPackage,
    issues: list[ValidationIssue],
) -> set[str]:
    place_ids: set[str] = set()
    adjacency: dict[str, set[str]] = {}

    for place in package.places:
        if place.place_id in place_ids:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="place_duplicate",
                    message=f"Duplicate place_id '{place.place_id}'.",
                    ref_ids=(place.place_id,),
                )
            )
        place_ids.add(place.place_id)
        adjacency.setdefault(place.place_id, set())

    for place in package.places:
        for neighbor in place.connected_to:
            if neighbor not in place_ids:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="place_unknown_connection",
                        message=(
                            f"Place '{place.place_id}' connects to unknown place '{neighbor}'."
                        ),
                        ref_ids=(place.place_id, neighbor),
                    )
                )
            else:
                adjacency[place.place_id].add(neighbor)
                adjacency[neighbor].add(place.place_id)

    for edge in package.travel_matrix:
        if edge.min_travel_seconds < 0:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="travel_negative_duration",
                    message=(
                        f"Negative travel time ({edge.min_travel_seconds}s) from "
                        f"'{edge.from_place_id}' to '{edge.to_place_id}'."
                    ),
                    ref_ids=(edge.from_place_id, edge.to_place_id),
                )
            )
        if place_ids:
            for endpoint in (edge.from_place_id, edge.to_place_id):
                if endpoint not in place_ids:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="travel_unknown_place",
                            message=f"Travel edge references unknown place '{endpoint}'.",
                            ref_ids=(edge.from_place_id, edge.to_place_id),
                        )
                    )
        if edge.from_place_id in adjacency and edge.to_place_id in adjacency:
            adjacency[edge.from_place_id].add(edge.to_place_id)
            adjacency[edge.to_place_id].add(edge.from_place_id)

    if len(place_ids) > 1:
        start = sorted(place_ids)[0]
        visited = {start}
        queue: deque[str] = deque([start])
        while queue:
            current = queue.popleft()
            for nxt in adjacency.get(current, ()):
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)
        disconnected = sorted(place_ids - visited)
        if disconnected:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="place_disconnected",
                    message=f"Place graph is disconnected; unreachable: {', '.join(disconnected)}.",
                    ref_ids=tuple(disconnected),
                )
            )

    return place_ids


def _collect_spans(
    package: TruthPackage,
    place_ids: set[str],
    issues: list[ValidationIssue],
) -> dict[str, list[_LocationSpan]]:
    spans_by_char: dict[str, list[_LocationSpan]] = {}

    for ev in package.true_events:
        if place_ids and ev.place_id not in place_ids:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="event_unknown_place",
                    message=f"Event '{ev.event_id}' references unknown place '{ev.place_id}'.",
                    ref_ids=(ev.event_id, ev.place_id),
                )
            )
        if not _is_aware(ev.t_start) or (ev.t_end is not None and not _is_aware(ev.t_end)):
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="event_naive_timestamp",
                    message=f"Event '{ev.event_id}' contains a timezone-naive timestamp.",
                    ref_ids=(ev.event_id,),
                )
            )
            continue
        if ev.t_end is not None and ev.t_start > ev.t_end:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="event_time_order",
                    message=f"Event '{ev.event_id}' has t_start after t_end.",
                    ref_ids=(ev.event_id,),
                )
            )
            continue

        is_point = ev.t_end is None or ev.t_start == ev.t_end
        t_end = ev.t_start if ev.t_end is None else ev.t_end
        for actor_id in ev.actors:
            spans_by_char.setdefault(actor_id, []).append(
                _LocationSpan(
                    character_id=actor_id,
                    place_id=ev.place_id,
                    t_start=ev.t_start,
                    t_end=t_end,
                    is_point=is_point,
                    source_kind="event",
                    ref_id=ev.event_id,
                )
            )

    for char in package.characters:
        for idx, interval in enumerate(char.presence):
            ref = f"{char.character_id}:presence[{idx}]"
            if place_ids and interval.place_id not in place_ids:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="presence_unknown_place",
                        message=(
                            f"Presence interval for '{char.character_id}' references "
                            f"unknown place '{interval.place_id}'."
                        ),
                        ref_ids=(ref, interval.place_id),
                    )
                )
            if not _is_aware(interval.t_start) or not _is_aware(interval.t_end):
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="presence_naive_timestamp",
                        message=f"Presence interval '{ref}' contains a timezone-naive timestamp.",
                        ref_ids=(ref,),
                    )
                )
                continue
            if interval.t_start > interval.t_end:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="presence_time_order",
                        message=f"Presence interval '{ref}' has t_start after t_end.",
                        ref_ids=(ref,),
                    )
                )
                continue
            spans_by_char.setdefault(interval.character_id, []).append(
                _LocationSpan(
                    character_id=interval.character_id,
                    place_id=interval.place_id,
                    t_start=interval.t_start,
                    t_end=interval.t_end,
                    is_point=interval.t_start == interval.t_end,
                    source_kind="presence",
                    ref_id=ref,
                )
            )

    return spans_by_char


def _check_character_timelines(
    spans_by_char: dict[str, list[_LocationSpan]],
    shortest: dict[tuple[str, str], int],
    has_travel_matrix: bool,
    issues: list[ValidationIssue],
) -> None:
    for character_id in sorted(spans_by_char):
        spans = sorted(
            spans_by_char[character_id],
            key=lambda s: (s.t_start, s.t_end, s.ref_id),
        )
        for i in range(len(spans)):
            earlier = spans[i]
            for j in range(i + 1, len(spans)):
                later = spans[j]
                if earlier.place_id == later.place_id:
                    continue

                # Simultaneous occupancy of two distinct places (overlap or same-instant points).
                same_instant = (
                    earlier.is_point
                    and later.is_point
                    and earlier.t_start == later.t_start
                )
                strict_overlap = later.t_start < earlier.t_end
                if same_instant or strict_overlap:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="character_location_overlap",
                            message=(
                                f"Character '{character_id}' cannot be in '{earlier.place_id}' "
                                f"({earlier.ref_id}) and '{later.place_id}' ({later.ref_id}) "
                                f"at the same time."
                            ),
                            ref_ids=(character_id, earlier.ref_id, later.ref_id),
                        )
                    )
                    continue

                if not has_travel_matrix:
                    continue

                elapsed_seconds = (later.t_start - earlier.t_end).total_seconds()
                min_travel = shortest.get((earlier.place_id, later.place_id))
                if min_travel is None:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="travel_unreachable",
                            message=(
                                f"Character '{character_id}' moves from '{earlier.place_id}' "
                                f"to unreachable place '{later.place_id}'."
                            ),
                            ref_ids=(character_id, earlier.ref_id, later.ref_id),
                        )
                    )
                elif elapsed_seconds < min_travel:
                    issues.append(
                        ValidationIssue(
                            severity="error",
                            code="travel_impossible",
                            message=(
                                f"Character '{character_id}' needs {min_travel}s to travel from "
                                f"'{earlier.place_id}' to '{later.place_id}', but only "
                                f"{int(elapsed_seconds)}s elapsed."
                            ),
                            ref_ids=(character_id, earlier.ref_id, later.ref_id),
                        )
                    )


def validate_timeline_and_world(package: TruthPackage) -> ValidationReport:
    """Run all deterministic timeline, place-graph, travel, and alibi checks."""
    issues: list[ValidationIssue] = []
    place_ids = _check_places_and_connectivity(package, issues)
    shortest = compute_shortest_travel_seconds(package.places, package.travel_matrix)
    spans_by_char = _collect_spans(package, place_ids, issues)
    _check_character_timelines(
        spans_by_char,
        shortest,
        has_travel_matrix=bool(package.travel_matrix),
        issues=issues,
    )
    return ValidationReport(case_id=package.case_id, issues=tuple(issues))


__all__ = [
    "ValidationIssue",
    "ValidationReport",
    "ValidationSeverity",
    "compute_shortest_travel_seconds",
    "validate_timeline_and_world",
]
