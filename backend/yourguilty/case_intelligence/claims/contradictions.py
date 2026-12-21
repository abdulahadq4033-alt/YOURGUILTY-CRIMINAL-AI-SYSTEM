"""Deterministic contradiction detection and advisory LLM candidates (RAG-016).

Authoritative structural checks (``assessed_by=ClaimAssessment.RULE``):
- ``object_conflict``: same normalized ``(subject, predicate)`` with different ``obj``.
- ``place_conflict``: same ``subject`` at overlapping offset-adjusted times in different places.
- ``time_conflict``: same ``(subject, predicate, obj)`` whose offset-adjusted timestamps
  diverge beyond ``time_tolerance_seconds``.

Advisory semantic candidates (``assessed_by=ClaimAssessment.LLM``) are generated via
``StructuredOutputEngine`` and **never** auto-finalize (``is_final`` is forced ``False``).
Disagreements between rule checks and LLM candidates are surfaced explicitly.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from yourguilty.domain.enums import ClaimAssessment
from yourguilty.domain.models import AccessLabel
from yourguilty.harness.structured import StructuredOutputEngine
from yourguilty.providers.interface import Message

ContradictionKind = Literal[
    "object_conflict",
    "time_conflict",
    "place_conflict",
    "semantic_candidate",
]


def _norm(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _canonical_pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a <= b else (b, a)


def _finding_id(kind: str, a_id: str, b_id: str, assessed_by: ClaimAssessment) -> str:
    raw = f"{kind}:{a_id}:{b_id}:{assessed_by.value}"
    return f"ctr_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


def _adjusted_interval(claim: StructuredClaim) -> tuple[datetime, datetime] | None:
    if claim.time_start is None:
        return None
    offset = timedelta(seconds=claim.clock_offset_seconds)
    start = claim.time_start - offset
    end = (claim.time_end if claim.time_end is not None else claim.time_start) - offset
    return (start, end) if start <= end else (end, start)


def _restrict_labels(a: StructuredClaim, b: StructuredClaim) -> AccessLabel | None:
    labels = [lbl for lbl in (a.label, b.label) if lbl is not None]
    if not labels:
        return None
    return AccessLabel.restrict(labels)


class StructuredClaim(BaseModel):
    """Structured proposition eligible for deterministic contradiction checks."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str = Field(min_length=1, max_length=128)
    subject: str = Field(min_length=1, max_length=256)
    predicate: str = Field(min_length=1, max_length=256)
    obj: str = Field(min_length=1, max_length=512)
    time_start: datetime | None = None
    time_end: datetime | None = None
    place: str | None = None
    clock_offset_seconds: int = 0
    source_evidence_ids: tuple[str, ...] = ()
    label: AccessLabel | None = None


class ContradictionFinding(BaseModel):
    """Detected rule contradiction or advisory LLM candidate."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    finding_id: str
    claim_a_id: str
    claim_b_id: str
    kind: ContradictionKind
    assessed_by: ClaimAssessment
    is_final: bool = False
    confidence: float = Field(ge=0.0, le=1.0)
    explanation: str = Field(min_length=1, max_length=2000)
    cited_evidence_ids: tuple[str, ...] = ()
    inherited_label: AccessLabel | None = None

    @model_validator(mode="after")
    def _enforce_llm_never_final(self) -> ContradictionFinding:
        if self.assessed_by is ClaimAssessment.LLM and self.is_final:
            raise ValueError("LLM contradiction candidates must never be marked is_final=True")
        return self


class ContradictionDisagreement(BaseModel):
    """Records a claim pair where rule checks and LLM candidates disagreed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pair: tuple[str, str]
    rule_detected: bool
    llm_detected: bool
    detail: str


class ContradictionReport(BaseModel):
    """Combined deterministic findings, advisory LLM candidates, and disagreements."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_findings: tuple[ContradictionFinding, ...] = ()
    llm_candidates: tuple[ContradictionFinding, ...] = ()
    disagreements: tuple[ContradictionDisagreement, ...] = ()


class _LLMCandidateItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_a_id: str
    claim_b_id: str
    explanation: str
    cited_evidence_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class _LLMCandidateBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidates: list[_LLMCandidateItem] = Field(default_factory=list)


def detect_rule_contradictions(
    claims: Sequence[StructuredClaim],
    *,
    time_tolerance_seconds: int = 60,
) -> tuple[ContradictionFinding, ...]:
    """Run deterministic contradiction checks over structured claims."""
    if time_tolerance_seconds < 0:
        raise ValueError("time_tolerance_seconds must be >= 0")

    findings: list[ContradictionFinding] = []
    ordered = sorted(claims, key=lambda c: c.claim_id)

    for i in range(len(ordered)):
        a = ordered[i]
        a_subj, a_pred, a_obj = _norm(a.subject), _norm(a.predicate), _norm(a.obj)
        a_place = _norm(a.place) if a.place else None
        a_span = _adjusted_interval(a)

        for j in range(i + 1, len(ordered)):
            b = ordered[j]
            b_subj, b_pred, b_obj = _norm(b.subject), _norm(b.predicate), _norm(b.obj)
            if a_subj != b_subj:
                continue
            b_place = _norm(b.place) if b.place else None
            b_span = _adjusted_interval(b)
            pair_a, pair_b = _canonical_pair(a.claim_id, b.claim_id)
            cited = tuple(sorted(set(a.source_evidence_ids) | set(b.source_evidence_ids)))
            label = _restrict_labels(a, b)

            # 1. Place conflict: same subject in two distinct places during overlapping time.
            if (
                a_place is not None
                and b_place is not None
                and a_place != b_place
                and a_span is not None
                and b_span is not None
            ):
                overlap = a_span[0] <= b_span[1] and b_span[0] <= a_span[1]
                if overlap:
                    findings.append(
                        ContradictionFinding(
                            finding_id=_finding_id(
                                "place_conflict", pair_a, pair_b, ClaimAssessment.RULE
                            ),
                            claim_a_id=pair_a,
                            claim_b_id=pair_b,
                            kind="place_conflict",
                            assessed_by=ClaimAssessment.RULE,
                            is_final=True,
                            confidence=1.0,
                            explanation=(
                                f"'{a.subject}' placed at '{a.place}' and '{b.place}' "
                                "during overlapping adjusted time intervals."
                            ),
                            cited_evidence_ids=cited,
                            inherited_label=label,
                        )
                    )
                    continue

            # 2. Object conflict: same (subject, predicate), different object.
            if a_pred == b_pred and a_obj != b_obj:
                findings.append(
                    ContradictionFinding(
                        finding_id=_finding_id(
                            "object_conflict", pair_a, pair_b, ClaimAssessment.RULE
                        ),
                        claim_a_id=pair_a,
                        claim_b_id=pair_b,
                        kind="object_conflict",
                        assessed_by=ClaimAssessment.RULE,
                        is_final=True,
                        confidence=1.0,
                        explanation=(
                            f"For ({a.subject}, {a.predicate}), values conflict: "
                            f"'{a.obj}' vs '{b.obj}'."
                        ),
                        cited_evidence_ids=cited,
                        inherited_label=label,
                    )
                )
                continue

            # 3. Time conflict: same (subject, predicate, obj), adjusted times diverge.
            if (
                a_pred == b_pred
                and a_obj == b_obj
                and a_span is not None
                and b_span is not None
                and (a_place is None or b_place is None or a_place == b_place)
            ):
                gap = abs((a_span[0] - b_span[0]).total_seconds())
                if gap > time_tolerance_seconds:
                    findings.append(
                        ContradictionFinding(
                            finding_id=_finding_id(
                                "time_conflict", pair_a, pair_b, ClaimAssessment.RULE
                            ),
                            claim_a_id=pair_a,
                            claim_b_id=pair_b,
                            kind="time_conflict",
                            assessed_by=ClaimAssessment.RULE,
                            is_final=True,
                            confidence=1.0,
                            explanation=(
                                f"For ({a.subject}, {a.predicate}, {a.obj}), adjusted timestamps "
                                f"differ by {int(gap)}s (tolerance={time_tolerance_seconds}s)."
                            ),
                            cited_evidence_ids=cited,
                            inherited_label=label,
                        )
                    )

    return tuple(findings)


def propose_llm_contradictions(
    claims: Sequence[StructuredClaim],
    engine: StructuredOutputEngine,
    *,
    principal_id: str,
    authorized_evidence_ids: Iterable[str] | None = None,
) -> tuple[ContradictionFinding, ...]:
    """Generate advisory semantic contradiction candidates (always ``is_final=False``)."""
    if len(claims) < 2:
        return ()
    claims_by_id = {c.claim_id: c for c in claims}
    allowed_ev = set(authorized_evidence_ids) if authorized_evidence_ids is not None else None

    listing = "\n".join(
        f"- {c.claim_id}: subject={c.subject!r}, predicate={c.predicate!r}, obj={c.obj!r}, "
        f"place={c.place!r}, time={c.time_start!r}, evidence={list(c.source_evidence_ids)}"
        for c in claims
    )
    outcome = engine.generate(
        response_model=_LLMCandidateBatch,
        messages=(
            Message(
                role="system",
                content=(
                    "Propose potential contradictions strictly between the listed claim IDs. "
                    "Cite only evidence IDs present on those claims. Output is advisory only."
                ),
            ),
            Message(role="user", content=f"Claims:\n{listing}"),
        ),
        principal_id=principal_id,
        call_tag="contradiction_candidates",
    )

    candidates: list[ContradictionFinding] = []
    seen_pairs: set[tuple[str, str]] = set()
    for item in outcome.value.candidates:
        if item.claim_a_id == item.claim_b_id:
            continue
        if item.claim_a_id not in claims_by_id or item.claim_b_id not in claims_by_id:
            continue
        pair_a, pair_b = _canonical_pair(item.claim_a_id, item.claim_b_id)
        if (pair_a, pair_b) in seen_pairs:
            continue
        seen_pairs.add((pair_a, pair_b))

        cited = tuple(
            sorted(
                ev_id
                for ev_id in set(item.cited_evidence_ids)
                if allowed_ev is None or ev_id in allowed_ev
            )
        )
        label = _restrict_labels(claims_by_id[pair_a], claims_by_id[pair_b])
        candidates.append(
            ContradictionFinding(
                finding_id=_finding_id(
                    "semantic_candidate", pair_a, pair_b, ClaimAssessment.LLM
                ),
                claim_a_id=pair_a,
                claim_b_id=pair_b,
                kind="semantic_candidate",
                assessed_by=ClaimAssessment.LLM,
                is_final=False,  # Hard invariant: LLM output never auto-finalizes.
                confidence=item.confidence,
                explanation=item.explanation,
                cited_evidence_ids=cited,
                inherited_label=label,
            )
        )
    return tuple(candidates)


def compare_contradictions(
    rule_findings: Sequence[ContradictionFinding],
    llm_candidates: Sequence[ContradictionFinding],
) -> ContradictionReport:
    """Combine rule findings and LLM candidates, reporting every pair disagreement."""
    rule_pairs = {_canonical_pair(f.claim_a_id, f.claim_b_id) for f in rule_findings}
    llm_pairs = {_canonical_pair(f.claim_a_id, f.claim_b_id) for f in llm_candidates}
    all_pairs = sorted(rule_pairs | llm_pairs)

    disagreements: list[ContradictionDisagreement] = []
    for pair in all_pairs:
        in_rule = pair in rule_pairs
        in_llm = pair in llm_pairs
        if in_rule != in_llm:
            detail = (
                "Detected by deterministic rule only; LLM did not propose it."
                if in_rule
                else "Proposed by advisory LLM only; deterministic rules did not confirm it."
            )
            disagreements.append(
                ContradictionDisagreement(
                    pair=pair,
                    rule_detected=in_rule,
                    llm_detected=in_llm,
                    detail=detail,
                )
            )

    return ContradictionReport(
        rule_findings=tuple(rule_findings),
        llm_candidates=tuple(llm_candidates),
        disagreements=tuple(disagreements),
    )


__all__ = [
    "ContradictionDisagreement",
    "ContradictionFinding",
    "ContradictionKind",
    "ContradictionReport",
    "StructuredClaim",
    "compare_contradictions",
    "detect_rule_contradictions",
    "propose_llm_contradictions",
]
