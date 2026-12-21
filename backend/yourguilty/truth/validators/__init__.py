"""Deterministic Hidden Truth validators (TRU-004, TRU-005)."""

from .integrity import (
    TruthValidationError,
    assert_truth_package_valid,
    validate_reference_integrity_and_perception,
    validate_truth_package,
)
from .roundtrip import ExtractedFactClaim, check_roundtrip_consistency
from .solvability import SolvabilityReport, SolvabilityStatus, check_solvability
from .timeline import (
    ValidationIssue,
    ValidationReport,
    ValidationSeverity,
    compute_shortest_travel_seconds,
    validate_timeline_and_world,
)

__all__ = [
    "ExtractedFactClaim",
    "SolvabilityReport",
    "SolvabilityStatus",
    "TruthValidationError",
    "ValidationIssue",
    "ValidationReport",
    "ValidationSeverity",
    "assert_truth_package_valid",
    "check_roundtrip_consistency",
    "check_solvability",
    "compute_shortest_travel_seconds",
    "validate_reference_integrity_and_perception",
    "validate_timeline_and_world",
    "validate_truth_package",
]
