"""Tests for contradiction planning, round-trip check, consistency gate & solvability."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from yourguilty.harness import StructuredOutputEngine
from yourguilty.providers import GenerationRequest, GenerationResult
from yourguilty.truth.generate import (
    ContradictionPlanError,
    plan_contradictions,
    render_evidence_from_facts,
    verify_contradiction_resolutions,
)
from yourguilty.truth.schemas import (
    BeliefRecord,
    EvidenceOrigin,
    PlantedContradiction,
    TrueEvent,
    TruthPackage,
    TruthRef,
)
from yourguilty.truth.validate import validate_case_consistency
from yourguilty.truth.validators import check_roundtrip_consistency, check_solvability

GOLDEN_TRUTH = (
    Path(__file__).resolve().parents[2]
    / "cases"
    / "golden_001"
    / "truth"
    / "truth_package.json"
)


class _StubEngineGen:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def generate(self, req: GenerationRequest) -> GenerationResult:
        return GenerationResult(
            parsed=self._payload,
            text=None,
            latency_ms=5,
            provider="stub",
            model="stub-reviewer",
            structured_mode="native_schema",
        )


def test_golden_case_is_solvable_nontrivial() -> None:
    pkg = TruthPackage.model_validate_json(GOLDEN_TRUTH.read_text(encoding="utf-8"))
    solv = check_solvability(pkg, min_evidence_count=2)
    assert solv.status == "solvable-nontrivial"
    assert len(solv.min_evidence_set) >= 2

    # Toy trivial case: single evidence item covers every required culprit event.
    trivial = check_solvability(
        pkg,
        required_event_ids=("te_04",),
        evidence_entailments={"ev_03_keycard_log": ("te_04",)},
    )
    assert trivial.status == "trivial"

    # Toy unsolvable case: required event has zero authentic evidence coverage.
    unsolvable = check_solvability(
        pkg,
        required_event_ids=("te_04", "te_99"),
        evidence_entailments={"ev_03_keycard_log": ("te_04",)},
    )
    assert unsolvable.status == "unsolvable"


def test_contradiction_planner_and_resolution_check() -> None:
    beliefs = (
        BeliefRecord(
            belief_id="bel_1",
            holder_character_id="char_s1",
            about_event_ids=("te_1",),
            content="Denied being there.",
            source="saw",
            confidence="certain",
            relation_to_truth="fabricated",
            motive="Alibi",
        ),
    )
    origins = (
        EvidenceOrigin(
            evidence_id="ev_1",
            origin_event_ids=("te_1",),
            what_it_truly_shows="Badge entry.",
            authenticity="authentic",
            reliability=0.95,
        ),
    )
    planned = plan_contradictions(beliefs=beliefs, evidence_origins=origins)
    assert len(planned) == 1
    verify_contradiction_resolutions(planned, origins)

    bad_pc = (
        PlantedContradiction(
            pc_id="pc_bad",
            a_ref=TruthRef(kind="belief", ref_id="bel_1"),
            b_ref=TruthRef(kind="evidence", ref_id="ev_1"),
            explanation="No valid resolution.",
            resolvable_by=(TruthRef(kind="evidence", ref_id="ev_missing"),),
        ),
    )
    with pytest.raises(ContradictionPlanError):
        verify_contradiction_resolutions(bad_pc, origins)


def test_roundtrip_flags_injected_fabricated_sentence() -> None:
    ev = TrueEvent(
        event_id="te_1",
        t_start=datetime(2025, 11, 14, 21, 0, tzinfo=UTC),
        place_id="pl_lobby",
        actors=("char_w1",),
        action="Hung key K-14.",
    )
    artifact = render_evidence_from_facts(
        evidence_id="ev_1",
        source_type="log",
        title="Lobby Log",
        events=(ev,),
    )
    assert check_roundtrip_consistency(artifact, (ev,), case_id="case_rt").is_valid

    # Inject a fabricated sentence via stub LLM extraction with matched_fact_id=None.
    stub = StructuredOutputEngine(
        _StubEngineGen(
            {
                "claims": [
                    {
                        "sentence": "A helicopter landed on the roof at midnight.",
                        "matched_fact_id": None,
                        "is_flavor": False,
                    }
                ]
            }
        )
    )
    report = check_roundtrip_consistency(artifact, (ev,), case_id="case_rt", engine=stub)
    assert not report.is_valid
    assert any(i.code == "roundtrip_unmatched_claim" for i in report.errors)


def test_llm_advisory_approval_cannot_override_failing_deterministic_gate() -> None:
    pkg = TruthPackage.model_validate_json(GOLDEN_TRUTH.read_text(encoding="utf-8"))
    failing_pkg = pkg.model_copy(update={"culprit_character_id": "char_nonexistent"})

    approving_llm = StructuredOutputEngine(
        _StubEngineGen({"approved": True, "notes": ["Looks great to me!"]})
    )
    signed = validate_case_consistency(failing_pkg, advisory_engine=approving_llm)
    assert signed.advisory_review is not None and signed.advisory_review.approved is True
    assert not signed.deterministic_report.is_valid
    assert signed.publishable is False
    assert len(signed.report_sha256) == 64

    # Passing golden case is publishable and signed.
    ok_signed = validate_case_consistency(pkg, advisory_engine=approving_llm)
    assert ok_signed.publishable is True
