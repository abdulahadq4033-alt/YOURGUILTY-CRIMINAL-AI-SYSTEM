"""Deterministic contradiction detection and advisory LLM candidate tests (RAG-016)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from yourguilty.case_intelligence.claims import (
    ContradictionFinding,
    StructuredClaim,
    compare_contradictions,
    detect_rule_contradictions,
    propose_llm_contradictions,
)
from yourguilty.domain.enums import AccessScopeKind, ClaimAssessment
from yourguilty.domain.models import AccessLabel
from yourguilty.harness import StructuredOutputEngine
from yourguilty.providers import GenerationRequest, GenerationResult


def _dt(hour: int, minute: int) -> datetime:
    return datetime(2025, 11, 14, hour, minute, tzinfo=UTC)


class _StubLLM:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def generate(self, req: GenerationRequest) -> GenerationResult:
        return GenerationResult(
            parsed=self._payload,
            text=None,
            latency_ms=5,
            provider="stub",
            model="stub-1",
            structured_mode="native_schema",
        )


def test_detects_golden_case_planted_contradictions_and_clock_offset() -> None:
    # pc_01: Rohan claims continuous presence at South Gate vs badge G-07 in Vault at 21:27.
    c_alibi = StructuredClaim(
        claim_id="clm_rohan_alibi",
        subject="char_s1",
        predicate="located_at",
        obj="pl_gate",
        time_start=_dt(21, 15),
        time_end=_dt(21, 45),
        place="pl_gate",
        source_evidence_ids=("ev_08_stmt_rohan",),
        label=AccessLabel(
            scope_kind=AccessScopeKind.PRINCIPALS,
            principals=frozenset({"prin_def", "prin_pros"}),
            derived_from=("ev_08_stmt_rohan",),
        ),
    )
    c_keycard = StructuredClaim(
        claim_id="clm_keycard_2127",
        subject="char_s1",
        predicate="located_at",
        obj="pl_vault",
        time_start=_dt(21, 27),
        time_end=_dt(21, 32),
        place="pl_vault",
        source_evidence_ids=("ev_03_keycard_log",),
        label=AccessLabel(
            scope_kind=AccessScopeKind.PRINCIPALS,
            principals=frozenset({"prin_pros"}),
            derived_from=("ev_03_keycard_log",),
        ),
    )
    # pc_02: CAM-02 shows 21:35 (+300s fast) vs Priya hearing latch at 21:30.
    c_cctv_raw = StructuredClaim(
        claim_id="clm_cctv_raw",
        subject="locker_L4",
        predicate="latch_closed",
        obj="true",
        time_start=_dt(21, 35),
        place="pl_vault",
        clock_offset_seconds=0,
        source_evidence_ids=("ev_09_gate_cctv",),
    )
    c_priya = StructuredClaim(
        claim_id="clm_priya_latch",
        subject="locker_L4",
        predicate="latch_closed",
        obj="true",
        time_start=_dt(21, 30),
        place="pl_vault",
        clock_offset_seconds=0,
        source_evidence_ids=("ev_07_stmt_priya",),
    )
    # pc_03: Arjun claims hook 14 status "empty" vs Priya "occupied" (object conflict).
    c_arjun = StructuredClaim(
        claim_id="clm_arjun_hook",
        subject="hook_14",
        predicate="key_status",
        obj="empty",
        source_evidence_ids=("ev_06_stmt_arjun",),
    )
    c_priya_hook = StructuredClaim(
        claim_id="clm_priya_hook",
        subject="hook_14",
        predicate="key_status",
        obj="occupied",
        source_evidence_ids=("ev_07_stmt_priya",),
    )

    findings = detect_rule_contradictions(
        [c_alibi, c_keycard, c_cctv_raw, c_priya, c_arjun, c_priya_hook],
        time_tolerance_seconds=60,
    )
    kinds = {f.kind for f in findings}
    assert {"place_conflict", "time_conflict", "object_conflict"} == kinds

    # INV-05 label intersection on pc_01 restricts to prin_pros only.
    pc1 = next(f for f in findings if f.kind == "place_conflict")
    assert pc1.inherited_label is not None
    assert pc1.inherited_label.principals == frozenset({"prin_pros"})
    assert pc1.assessed_by is ClaimAssessment.RULE
    assert pc1.is_final is True

    # Applying the verified +300s clock offset resolves pc_02 cleanly!
    c_cctv_adjusted = c_cctv_raw.model_copy(update={"clock_offset_seconds": 300})
    assert detect_rule_contradictions([c_cctv_adjusted, c_priya], time_tolerance_seconds=60) == ()


def test_llm_candidates_never_final_and_disagreements_reported() -> None:
    with pytest.raises(ValidationError, match="is_final=True"):
        ContradictionFinding(
            finding_id="ctr_bad",
            claim_a_id="c1",
            claim_b_id="c2",
            kind="semantic_candidate",
            assessed_by=ClaimAssessment.LLM,
            is_final=True,
            confidence=0.9,
            explanation="Must be rejected.",
        )

    c1 = StructuredClaim(
        claim_id="c1",
        subject="hook_14",
        predicate="key_status",
        obj="empty",
        source_evidence_ids=("ev_06",),
    )
    c2 = StructuredClaim(
        claim_id="c2",
        subject="hook_14",
        predicate="key_status",
        obj="occupied",
        source_evidence_ids=("ev_07",),
    )
    c3 = StructuredClaim(
        claim_id="c3",
        subject="guard_coat",
        predicate="color",
        obj="navy",
        source_evidence_ids=("ev_08",),
    )

    stub = _StubLLM(
        {
            "candidates": [
                {
                    "claim_a_id": "c1",
                    "claim_b_id": "c3",
                    "explanation": "LLM thinks coat color conflicts with hook.",
                    "cited_evidence_ids": ["ev_06", "ev_unauthorized"],
                    "confidence": 0.4,
                },
                {
                    "claim_a_id": "c1",
                    "claim_b_id": "c_nonexistent",
                    "explanation": "Should be dropped.",
                    "cited_evidence_ids": [],
                    "confidence": 0.9,
                },
            ]
        }
    )
    engine = StructuredOutputEngine(stub)
    rules = detect_rule_contradictions([c1, c2, c3])
    llm = propose_llm_contradictions(
        [c1, c2, c3],
        engine,
        principal_id="prin_pros",
        authorized_evidence_ids={"ev_06", "ev_07"},
    )
    assert len(llm) == 1
    assert llm[0].assessed_by is ClaimAssessment.LLM
    assert llm[0].is_final is False
    assert llm[0].cited_evidence_ids == ("ev_06",)  # Unauthorized citation stripped.

    report = compare_contradictions(rules, llm)
    assert len(report.disagreements) == 2
    assert any(d.rule_detected and not d.llm_detected for d in report.disagreements)
    assert any(d.llm_detected and not d.rule_detected for d in report.disagreements)
