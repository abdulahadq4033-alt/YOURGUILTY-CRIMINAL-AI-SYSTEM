"""Deterministic timeline, world, travel, and alibi validator tests (TRU-004)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from yourguilty.domain.enums import Vote
from yourguilty.truth.schemas import (
    Place,
    PresenceInterval,
    TravelEdge,
    TrueEvent,
    TruthCharacterProfile,
    TruthPackage,
)
from yourguilty.truth.validators.timeline import (
    compute_shortest_travel_seconds,
    validate_timeline_and_world,
)

BASE = datetime(2026, 12, 21, 20, 0, tzinfo=UTC)


def _ts(minutes: int) -> datetime:
    return BASE + timedelta(minutes=minutes)


def _valid_package() -> TruthPackage:
    return TruthPackage(
        truth_package_id="tpkg_valid",
        case_id="case_valid",
        seed=1,
        generator_version="test-1.0",
        culprit_character_id="char_s",
        verdict_truth=Vote.GUILTY,
        summary="Valid test world.",
        places=(
            Place(place_id="pl_gate", name="Gate", connected_to=("pl_hall",)),
            Place(place_id="pl_hall", name="Hall", connected_to=("pl_gate", "pl_office")),
            Place(place_id="pl_office", name="Office", connected_to=("pl_hall",)),
        ),
        travel_matrix=(
            TravelEdge(from_place_id="pl_gate", to_place_id="pl_hall", min_travel_seconds=120),
            TravelEdge(from_place_id="pl_hall", to_place_id="pl_office", min_travel_seconds=180),
        ),
        characters=(
            TruthCharacterProfile(
                character_id="char_s",
                name="Rohan",
                role="suspect",
                background="Guard",
                involvement_level="culprit",
                presence=(
                    PresenceInterval(
                        character_id="char_s",
                        place_id="pl_gate",
                        t_start=_ts(0),
                        t_end=_ts(10),
                    ),
                    PresenceInterval(
                        character_id="char_s",
                        place_id="pl_office",
                        t_start=_ts(16),
                        t_end=_ts(25),
                    ),
                ),
            ),
        ),
        true_events=(
            TrueEvent(
                event_id="ev_1",
                t_start=_ts(2),
                t_end=_ts(5),
                place_id="pl_gate",
                actors=("char_s",),
                action="Checked gate lock.",
            ),
            TrueEvent(
                event_id="ev_2",
                t_start=_ts(18),
                place_id="pl_office",
                actors=("char_s",),
                action="Opened cabinet.",
            ),
        ),
    )


def test_valid_world_passes_with_zero_issues() -> None:
    report = validate_timeline_and_world(_valid_package())
    assert report.is_valid
    assert report.issues == ()


def test_floyd_warshall_computes_indirect_and_symmetric_travel_times() -> None:
    pkg = _valid_package()
    shortest = compute_shortest_travel_seconds(pkg.places, pkg.travel_matrix)
    assert shortest[("pl_gate", "pl_office")] == 300
    assert shortest[("pl_office", "pl_gate")] == 300
    assert shortest[("pl_gate", "pl_gate")] == 0


def test_detects_impossible_travel_time() -> None:
    pkg = _valid_package().model_copy(
        update={
            "true_events": (
                TrueEvent(
                    event_id="ev_1",
                    t_start=_ts(0),
                    place_id="pl_gate",
                    actors=("char_s",),
                    action="At gate.",
                ),
                TrueEvent(
                    event_id="ev_2",
                    t_start=_ts(3),  # Needs 300s (5m) via hall; only 180s elapsed.
                    place_id="pl_office",
                    actors=("char_s",),
                    action="In office.",
                ),
            ),
            "characters": (),
        }
    )
    report = validate_timeline_and_world(pkg)
    assert not report.is_valid
    assert any(issue.code == "travel_impossible" for issue in report.errors)


def test_detects_simultaneous_alibi_overlap_and_same_instant_points() -> None:
    base = _valid_package()
    overlap_pkg = base.model_copy(
        update={
            "true_events": (
                TrueEvent(
                    event_id="ev_alibi_conflict",
                    t_start=_ts(5),
                    t_end=_ts(6),
                    place_id="pl_office",  # char_s presence says pl_gate [0, 10]
                    actors=("char_s",),
                    action="Opened safe.",
                ),
            )
        }
    )
    report = validate_timeline_and_world(overlap_pkg)
    assert not report.is_valid
    assert any(issue.code == "character_location_overlap" for issue in report.errors)

    same_point_pkg = base.model_copy(
        update={
            "characters": (),
            "true_events": (
                TrueEvent(
                    event_id="ev_a",
                    t_start=_ts(10),
                    place_id="pl_gate",
                    actors=("char_s",),
                    action="Saw shadow.",
                ),
                TrueEvent(
                    event_id="ev_b",
                    t_start=_ts(10),
                    place_id="pl_office",
                    actors=("char_s",),
                    action="Signed log.",
                ),
            ),
        }
    )
    report2 = validate_timeline_and_world(same_point_pkg)
    assert not report2.is_valid
    assert any(issue.code == "character_location_overlap" for issue in report2.errors)


def test_detects_disconnected_place_graph_and_unknown_places() -> None:
    pkg = _valid_package().model_copy(
        update={
            "places": (
                Place(place_id="pl_gate", name="Gate", connected_to=("pl_missing",)),
                Place(place_id="pl_island", name="Island"),
            ),
            "travel_matrix": (),
            "characters": (),
            "true_events": (
                TrueEvent(
                    event_id="ev_bad",
                    t_start=_ts(0),
                    place_id="pl_unknown",
                    actors=("char_s",),
                    action="Action.",
                ),
            ),
        }
    )
    report = validate_timeline_and_world(pkg)
    codes = {issue.code for issue in report.errors}
    assert {"place_unknown_connection", "place_disconnected", "event_unknown_place"} <= codes


def test_detects_reversed_interval_via_model_construct() -> None:
    bad_event = TrueEvent.model_construct(
        event_id="ev_rev",
        t_start=_ts(20),
        t_end=_ts(10),
        place_id="pl_gate",
        actors=("char_s",),
        action="Time travel.",
        objects=(),
        visible_to_witnesses=(),
    )
    pkg = _valid_package().model_copy(update={"true_events": (bad_event,), "characters": ()})
    report = validate_timeline_and_world(pkg)
    assert not report.is_valid
    assert any(issue.code == "event_time_order" for issue in report.errors)


def test_property_generated_valid_and_mutated_worlds() -> None:
    """Seeded property test: feasible walks always pass; shrunk gaps fail."""
    rng = random.Random(20261221)
    for seed in range(25):
        n_places = rng.randint(2, 5)
        place_ids = [f"p{i}" for i in range(n_places)]
        places = tuple(
            Place(
                place_id=pid,
                name=f"Place {i}",
                connected_to=((place_ids[i - 1],) if i > 0 else ())
                + ((place_ids[i + 1],) if i + 1 < n_places else ()),
            )
            for i, pid in enumerate(place_ids)
        )
        edges = tuple(
            TravelEdge(
                from_place_id=place_ids[i],
                to_place_id=place_ids[i + 1],
                min_travel_seconds=rng.randint(60, 300),
            )
            for i in range(n_places - 1)
        )
        shortest = compute_shortest_travel_seconds(places, edges)

        cursor = BASE
        events: list[TrueEvent] = []
        prev_place = place_ids[0]
        for step in range(4):
            nxt_place = rng.choice(place_ids)
            if step > 0:
                gap = shortest[(prev_place, nxt_place)] + rng.randint(0, 120)
                cursor = cursor + timedelta(seconds=gap)
            duration = rng.randint(0, 120)
            events.append(
                TrueEvent(
                    event_id=f"s{seed}_e{step}",
                    t_start=cursor,
                    t_end=cursor + timedelta(seconds=duration) if duration > 0 else None,
                    place_id=nxt_place,
                    actors=("char_a",),
                    action="Moved.",
                )
            )
            cursor = cursor + timedelta(seconds=duration)
            prev_place = nxt_place

        valid_pkg = TruthPackage(
            truth_package_id=f"tp_{seed}",
            case_id=f"case_{seed}",
            seed=seed,
            generator_version="prop-1.0",
            culprit_character_id="char_a",
            verdict_truth=Vote.GUILTY,
            summary="Property world.",
            places=places,
            travel_matrix=edges,
            true_events=tuple(events),
        )
        assert validate_timeline_and_world(valid_pkg).is_valid, f"False positive on seed {seed}"

        # Inject a guaranteed impossible jump between p0 and p{n-1}.
        min_cost = shortest[(place_ids[0], place_ids[-1])]
        bad_pkg = valid_pkg.model_copy(
            update={
                "true_events": (
                    TrueEvent(
                        event_id=f"s{seed}_x1",
                        t_start=BASE,
                        place_id=place_ids[0],
                        actors=("char_a",),
                        action="Start.",
                    ),
                    TrueEvent(
                        event_id=f"s{seed}_x2",
                        t_start=BASE + timedelta(seconds=min_cost - 1),
                        place_id=place_ids[-1],
                        actors=("char_a",),
                        action="Teleported.",
                    ),
                )
            }
        )
        bad_report = validate_timeline_and_world(bad_pkg)
        assert not bad_report.is_valid
        assert any(i.code == "travel_impossible" for i in bad_report.errors)
