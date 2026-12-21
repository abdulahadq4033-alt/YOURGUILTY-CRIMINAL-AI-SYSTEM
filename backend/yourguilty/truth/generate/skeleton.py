"""Structured truth skeleton generator with bounded regeneration (TRU-008)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from yourguilty.domain.enums import Vote
from yourguilty.harness.structured import StructuredOutputEngine
from yourguilty.providers.interface import Message
from yourguilty.truth.schemas import Place, TravelEdge, TrueEvent, TruthPackage
from yourguilty.truth.validators import ValidationReport, validate_timeline_and_world


class SkeletonParams(BaseModel):
    """Deterministic parameters controlling skeleton generation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str = Field(min_length=1, max_length=64)
    seed: int
    setting: str = Field(min_length=1, max_length=500)
    n_places: int = Field(default=4, ge=2, le=12)
    n_events: int = Field(default=6, ge=2, le=30)
    culprit_character_id: str = Field(default="char_s1", min_length=1, max_length=64)
    verdict_truth: Vote = Vote.GUILTY
    generator_version: str = "skeleton-1.0"


class TruthSkeleton(BaseModel):
    """Structured skeleton returned by the LLM before character/belief expansion."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    summary: str = Field(min_length=1, max_length=4000)
    places: tuple[Place, ...] = Field(min_length=2)
    travel_matrix: tuple[TravelEdge, ...] = ()
    true_events: tuple[TrueEvent, ...] = Field(min_length=1)


class SkeletonGenerationError(RuntimeError):
    """Raised when no generated skeleton passes deterministic TRU-004 checks."""

    def __init__(self, message: str, *, last_report: ValidationReport) -> None:
        super().__init__(message)
        self.last_report = last_report


class SkeletonGenerationResult(BaseModel):
    """Validated skeleton paired with provenance metadata."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    skeleton: TruthSkeleton
    params: SkeletonParams
    attempts: int
    model_used: str
    report: ValidationReport


def generate_truth_skeleton(
    params: SkeletonParams,
    engine: StructuredOutputEngine,
    *,
    principal_id: str = "system_truth_engine",
    max_attempts: int = 3,
) -> SkeletonGenerationResult:
    """Generate a timeline/world skeleton validated by TRU-004 with bounded retries."""
    if max_attempts < 1 or max_attempts > 10:
        raise ValueError("max_attempts must be between 1 and 10")

    messages: list[Message] = [
        Message(
            role="system",
            content=(
                "Generate a fictional criminal-case world skeleton matching the schema. "
                "Keep places connected, travel times non-negative, and event timestamps "
                "timezone-aware (UTC) and physically feasible."
            ),
        ),
        Message(
            role="user",
            content=(
                f"case_id={params.case_id} seed={params.seed} setting={params.setting} "
                f"places={params.n_places} events={params.n_events} "
                f"culprit={params.culprit_character_id}"
            ),
        ),
    ]
    last_report: ValidationReport | None = None

    for attempt in range(1, max_attempts + 1):
        outcome = engine.generate(
            response_model=TruthSkeleton,
            messages=tuple(messages),
            principal_id=principal_id,
            call_tag=f"truth_skeleton:{params.case_id}:attempt_{attempt}",
        )
        skeleton = outcome.value
        temp_pkg = TruthPackage(
            truth_package_id=f"tpkg_{params.case_id}",
            case_id=params.case_id,
            seed=params.seed,
            generator_version=params.generator_version,
            culprit_character_id=params.culprit_character_id,
            verdict_truth=params.verdict_truth,
            summary=skeleton.summary,
            places=skeleton.places,
            travel_matrix=skeleton.travel_matrix,
            true_events=skeleton.true_events,
        )
        report = validate_timeline_and_world(temp_pkg)
        if report.is_valid:
            return SkeletonGenerationResult(
                skeleton=skeleton,
                params=params,
                attempts=attempt,
                model_used=outcome.result.model,
                report=report,
            )

        last_report = report
        err_summary = "; ".join(f"{e.code}: {e.message}" for e in report.errors)
        messages.append(
            Message(
                role="user",
                content=(
                    f"Skeleton failed deterministic validation: {err_summary}. "
                    "Fix every error and return a valid skeleton."
                ),
            )
        )

    assert last_report is not None
    raise SkeletonGenerationError(
        f"Failed to generate valid skeleton for '{params.case_id}' after {max_attempts} attempt(s)",
        last_report=last_report,
    )


__all__ = [
    "SkeletonGenerationError",
    "SkeletonGenerationResult",
    "SkeletonParams",
    "TruthSkeleton",
    "generate_truth_skeleton",
]
