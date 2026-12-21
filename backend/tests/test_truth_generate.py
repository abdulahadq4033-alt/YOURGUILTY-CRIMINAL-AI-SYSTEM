"""Truth generation tests: skeleton, perception/mistakes, knowledge, render (TRU-008..011)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from yourguilty.domain.enums import Vote
from yourguilty.harness import StructuredOutputEngine
from yourguilty.providers import GenerationRequest, GenerationResult
from yourguilty.truth.generate import (
    PriorStatement,
    SkeletonGenerationError,
    SkeletonParams,
    check_statement_consistency,
    derive_beliefs_with_mistakes,
    generate_knowledge_and_statements,
    generate_truth_skeleton,
    render_evidence_from_facts,
)
from yourguilty.truth.schemas import (
    Place,
    PresenceInterval,
    TravelEdge,
    TrueEvent,
    TruthCharacterProfile,
    TruthPackage,
)
from yourguilty.truth.validators import validate_reference_integrity_and_perception

BASE = datetime(2026, 12, 21, 20, 0, tzinfo=UTC)


def _ts(minutes: int) -> datetime:
    return BASE + timedelta(minutes=minutes)


class _ScriptedSkeletonGen:
    def __init__(self, payloads: list[dict]) -> None:
        self._payloads = list(payloads)

    def generate(self, req: GenerationRequest) -> GenerationResult:
        return GenerationResult(
            parsed=self._payloads.pop(0),
            text=None,
            latency_ms=5,
            provider="fake",
            model="fake-skel-1",
            structured_mode="native_schema",
        )


def _valid_skeleton_dict() -> dict:
    return {
        "summary": "Valid generated case.",
        "places": [
            {"place_id": "pl_a", "name": "Room A", "connected_to": ["pl_b"]},
            {"place_id": "pl_b", "name": "Room B", "connected_to": ["pl_a"]},
        ],
        "travel_matrix": [
            {"from_place_id": "pl_a", "to_place_id": "pl_b", "min_travel_seconds": 60}
        ],
        "true_events": [
            {
                "event_id": "te_1",
                "t_start": _ts(0).isoformat(),
                "place_id": "pl_a",
                "actors": ["char_s1"],
                "action": "Entered Room A.",
            }
        ],
    }


def _bad_skeleton_dict() -> dict:
    bad = _valid_skeleton_dict()
    bad["places"] = [
        {"place_id": "pl_a", "name": "Room A", "connected_to": []},
        {"place_id": "pl_b", "name": "Room B", "connected_to": []},
    ]
    bad["travel_matrix"] = []  # Disconnected place graph fails TRU-004!
    return bad


def test_skeleton_generator_retries_and_validates() -> None:
    params = SkeletonParams(case_id="case_gen", seed=7, setting="Museum theft")
    engine = StructuredOutputEngine(
        _ScriptedSkeletonGen([_bad_skeleton_dict(), _valid_skeleton_dict()])
    )
    res = generate_truth_skeleton(params, engine, max_attempts=2)
    assert res.attempts == 2
    assert res.report.is_valid
    assert res.model_used == "fake-skel-1"

    fail_engine = StructuredOutputEngine(_ScriptedSkeletonGen([_bad_skeleton_dict()]))
    with pytest.raises(SkeletonGenerationError) as exc_info:
        generate_truth_skeleton(params, fail_engine, max_attempts=1)
    assert not exc_info.value.last_report.is_valid


def test_perception_mistakes_knowledge_sheets_and_render() -> None:
    chars = (
        TruthCharacterProfile(
            character_id="char_s1",
            name="Rohan",
            role="suspect",
            background="Guard",
            motive="Hide debt",
            involvement_level="culprit",
            lie_targets=("key_location",),
            presence=(
                PresenceInterval(
                    character_id="char_s1", place_id="pl_a", t_start=_ts(0), t_end=_ts(10)
                ),
            ),
        ),
        TruthCharacterProfile(
            character_id="char_w1",
            name="Meera",
            role="witness",
            background="Clerk",
            presence=(
                PresenceInterval(
                    character_id="char_w1", place_id="pl_a", t_start=_ts(0), t_end=_ts(10)
                ),
            ),
        ),
    )
    events = (
        TrueEvent(
            event_id="te_01",
            t_start=_ts(2),
            place_id="pl_a",
            actors=("char_s1",),
            action="Unlocked door",
            visible_to_witnesses=("char_w1",),
        ),
    )
    beliefs = derive_beliefs_with_mistakes(chars, events, seed=3, mistake_rate=1.0)
    pkg = TruthPackage(
        truth_package_id="tpkg_g",
        case_id="case_g",
        seed=3,
        generator_version="test-1.0",
        culprit_character_id="char_s1",
        verdict_truth=Vote.GUILTY,
        summary="Generated.",
        places=(
            Place(place_id="pl_a", name="A", connected_to=("pl_b",)),
            Place(place_id="pl_b", name="B", connected_to=("pl_a",)),
        ),
        travel_matrix=(
            TravelEdge(from_place_id="pl_a", to_place_id="pl_b", min_travel_seconds=60),
        ),
        characters=chars,
        true_events=events,
        belief_records=beliefs,
    )
    assert validate_reference_integrity_and_perception(pkg).is_valid
    w_belief = next(b for b in beliefs if b.holder_character_id == "char_w1")
    assert w_belief.relation_to_truth == "mistaken"
    assert w_belief.distortion_note and "Time shifted" in w_belief.distortion_note

    sheets, statements = generate_knowledge_and_statements(
        pkg, {"char_s1": "prin_s1", "char_w1": "prin_w1"}
    )
    assert len(sheets) == 2 and len(statements) == 2
    bad_stmt = PriorStatement(
        character_id="char_w1",
        statement_text="Lie",
        belief_ids=(),
        lies_used=("forbidden_target",),
    )
    assert check_statement_consistency(
        bad_stmt, allowed_belief_ids=set(), allowed_lie_targets=set()
    )

    artifact = render_evidence_from_facts(
        evidence_id="ev_01_log",
        source_type="log",
        title="Door Log",
        events=events,
    )
    assert artifact.origin_event_ids == ("te_01",)
    assert "te_01" not in artifact.rendered_text
    assert all(s.kind == "flavor" or s.fact_id == "te_01" for s in artifact.sentences)
