"""Deterministic-first case consistency orchestration with signed report (TRU-014).

Authoritative rule:
- Deterministic validators (TRU-004, TRU-005, optional TRU-013 round-trip) run first
  and **block** publication on any error.
- Advisory LLM semantic review runs separately and **cannot override** a failing
  deterministic gate.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field

from yourguilty.harness.structured import StructuredOutputEngine
from yourguilty.providers.interface import Message
from yourguilty.truth.schemas import TruthPackage
from yourguilty.truth.validators import ValidationReport, validate_truth_package


class AdvisorySemanticReview(BaseModel):
    """Non-binding LLM semantic review attached to a signed validation report."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    approved: bool = True
    notes: tuple[str, ...] = ()
    model_used: str = "none"


class SignedValidationReport(BaseModel):
    """Archived, SHA-256 signed validation report for a generated or authored case."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    deterministic_report: ValidationReport
    advisory_review: AdvisorySemanticReview | None = None
    publishable: bool
    report_sha256: str = Field(min_length=64, max_length=64)
    validated_at: datetime


class _LLMReviewPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    notes: list[str] = Field(default_factory=list)


def _sign_report(
    *,
    case_id: str,
    det_report: ValidationReport,
    advisory: AdvisorySemanticReview | None,
    publishable: bool,
    validated_at: datetime,
) -> str:
    payload = {
        "case_id": case_id,
        "deterministic_report": det_report.model_dump(mode="json"),
        "advisory_review": advisory.model_dump(mode="json") if advisory else None,
        "publishable": publishable,
        "validated_at": validated_at.isoformat(),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate_case_consistency(
    package: TruthPackage,
    *,
    extra_reports: Sequence[ValidationReport] = (),
    advisory_engine: StructuredOutputEngine | None = None,
    validated_at: datetime | None = None,
) -> SignedValidationReport:
    """Run deterministic gate first, attach optional advisory LLM review, sign report."""
    ts = validated_at or datetime.now(UTC)
    det_report = validate_truth_package(package)
    for extra in extra_reports:
        det_report = det_report.merge(extra)

    advisory: AdvisorySemanticReview | None = None
    if advisory_engine is not None:
        outcome = advisory_engine.generate(
            response_model=_LLMReviewPayload,
            messages=(
                Message(
                    role="system",
                    content=(
                        "Review the fictional case summary for semantic coherence. "
                        "Your review is advisory only and cannot override deterministic checks."
                    ),
                ),
                Message(role="user", content=package.summary),
            ),
            principal_id="system_truth_engine",
            call_tag=f"advisory_review:{package.case_id}",
        )
        advisory = AdvisorySemanticReview(
            approved=outcome.value.approved,
            notes=tuple(outcome.value.notes),
            model_used=outcome.result.model,
        )

    # Hard gate: LLM approval NEVER overrides a failing deterministic report.
    publishable = det_report.is_valid
    digest = _sign_report(
        case_id=package.case_id,
        det_report=det_report,
        advisory=advisory,
        publishable=publishable,
        validated_at=ts,
    )
    return SignedValidationReport(
        case_id=package.case_id,
        deterministic_report=det_report,
        advisory_review=advisory,
        publishable=publishable,
        report_sha256=digest,
        validated_at=ts,
    )


__all__ = [
    "AdvisorySemanticReview",
    "SignedValidationReport",
    "validate_case_consistency",
]
