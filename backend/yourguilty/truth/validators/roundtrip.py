"""Round-trip claim extraction consistency check for rendered evidence (TRU-013)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from yourguilty.harness.structured import StructuredOutputEngine
from yourguilty.providers.interface import Message
from yourguilty.truth.schemas import TrueEvent
from yourguilty.truth.validators.timeline import ValidationIssue, ValidationReport

if TYPE_CHECKING:
    from yourguilty.truth.generate.render import RenderedArtifact


class ExtractedFactClaim(BaseModel):
    """Single factual sentence extracted back from rendered evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sentence: str = Field(min_length=1)
    matched_fact_id: str | None = None
    is_flavor: bool = False


class _ExtractionBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claims: list[ExtractedFactClaim] = Field(default_factory=list)


def check_roundtrip_consistency(
    artifact: RenderedArtifact,
    events: Sequence[TrueEvent],
    *,
    case_id: str,
    engine: StructuredOutputEngine | None = None,
) -> ValidationReport:
    """Flag any rendered factual sentence that cannot be matched to a known ``TrueEvent``.

    When *engine* is provided, extracts factual claims via ``StructuredOutputEngine``
    (advisory extraction matched strictly against known event IDs). Without *engine*,
    validates ``artifact.sentences`` directly.
    """
    valid_ids = {ev.event_id for ev in events}
    issues: list[ValidationIssue] = []

    if engine is not None:
        fact_list = "\n".join(
            f"- {ev.event_id}: {ev.t_start.isoformat()} {ev.place_id} {ev.action}"
            for ev in events
        )
        outcome = engine.generate(
            response_model=_ExtractionBatch,
            messages=(
                Message(
                    role="system",
                    content=(
                        "Extract every factual sentence from the document and match each to "
                        "exactly one fact ID below, or set matched_fact_id=null if unmatched. "
                        "Mark headers/formatting as is_flavor=true."
                    ),
                ),
                Message(
                    role="user",
                    content=f"Known facts:\n{fact_list}\n\nDocument:\n{artifact.rendered_text}",
                ),
            ),
            principal_id="system_truth_engine",
            call_tag=f"roundtrip:{artifact.evidence_id}",
        )
        extracted: Sequence[ExtractedFactClaim] = outcome.value.claims
    else:
        extracted = tuple(
            ExtractedFactClaim(
                sentence=s.text,
                matched_fact_id=s.fact_id,
                is_flavor=(s.kind == "flavor"),
            )
            for s in artifact.sentences
        )

    for claim in extracted:
        if claim.is_flavor:
            continue
        if claim.matched_fact_id is None or claim.matched_fact_id not in valid_ids:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="roundtrip_unmatched_claim",
                    validator="roundtrip",
                    message=(
                        f"Unmatched factual sentence in '{artifact.evidence_id}': "
                        f"{claim.sentence[:160]}"
                    ),
                    ref_ids=(artifact.evidence_id,),
                )
            )
    return ValidationReport(case_id=case_id, issues=tuple(issues))


__all__ = ["ExtractedFactClaim", "check_roundtrip_consistency"]
