"""Truth Engine generation modules (TRU-008 through TRU-012)."""

from .characters import derive_beliefs_with_mistakes, event_perceivable_by
from .contradictions import (
    ContradictionPlanError,
    plan_contradictions,
    verify_contradiction_resolutions,
)
from .knowledge import (
    HonestyProfile,
    PriorStatement,
    build_honesty_profiles,
    check_statement_consistency,
    generate_knowledge_and_statements,
)
from .render import (
    FLAVOR_WHITELIST,
    RenderedArtifact,
    RenderedSentence,
    render_evidence_from_facts,
)
from .skeleton import (
    SkeletonGenerationError,
    SkeletonGenerationResult,
    SkeletonParams,
    TruthSkeleton,
    generate_truth_skeleton,
)

__all__ = [
    "ContradictionPlanError",
    "FLAVOR_WHITELIST",
    "HonestyProfile",
    "PriorStatement",
    "RenderedArtifact",
    "RenderedSentence",
    "SkeletonGenerationError",
    "SkeletonGenerationResult",
    "SkeletonParams",
    "TruthSkeleton",
    "build_honesty_profiles",
    "check_statement_consistency",
    "derive_beliefs_with_mistakes",
    "event_perceivable_by",
    "generate_knowledge_and_statements",
    "generate_truth_skeleton",
    "plan_contradictions",
    "render_evidence_from_facts",
    "verify_contradiction_resolutions",
]
