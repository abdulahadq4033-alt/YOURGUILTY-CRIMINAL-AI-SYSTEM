"""Case Bundle and Hidden Truth Package schemas (TRU-001).

Strict structural separation (INV-03):
- ``TruthPackage`` and its child models hold hidden-only ground truth fields
  (``culprit_character_id``, ``verdict_truth``, ``relation_to_truth``,
  ``motive``, ``authenticity``, ``reliability``, ``what_it_truly_shows``,
  ``planted_contradictions``, ``true_events``, ``belief_records``,
  ``evidence_origins``, ``presence``, ``lie_targets``, ``sealed_at``).
- ``CaseBundle`` and its child models use ``extra="forbid"`` and cannot accept,
  store, or serialize any hidden-only field.

This module lives exclusively inside the protected ``yourguilty.truth`` package
(enforced by ``import-linter`` and Semgrep).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from yourguilty.domain.enums import MediaType, Vote
from yourguilty.domain.ids import CaseId, CharacterId, EvidenceId, PrincipalId

TRUTH_SCHEMA_VERSION = "1.0"
BUNDLE_SCHEMA_VERSION = "1.0"
JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"

HIDDEN_ONLY_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "about_event_ids",
        "authenticity",
        "belief_records",
        "culprit_character_id",
        "distortion_note",
        "evidence_origins",
        "involvement_level",
        "lie_targets",
        "motive",
        "origin_event_ids",
        "planted_contradictions",
        "presence",
        "relation_to_truth",
        "reliability",
        "sealed_at",
        "true_events",
        "truth_package_id",
        "verdict_truth",
        "what_it_truly_shows",
    }
)


class _StrictModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


def _require_aware(dt: datetime, label: str) -> None:
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware")


# --------------------------------------------------------------- shared types


class TruthRef(_StrictModel):
    """Typed reference used inside planted contradictions and resolutions."""

    kind: Literal["belief", "evidence", "event", "claim"]
    ref_id: str = Field(min_length=1, max_length=128)
    detail: str | None = Field(default=None, max_length=500)


class Place(_StrictModel):
    """Named location in the fictional case world graph."""

    place_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    connected_to: tuple[str, ...] = ()


class TravelEdge(_StrictModel):
    """Minimum travel duration between two places."""

    from_place_id: str = Field(min_length=1, max_length=64)
    to_place_id: str = Field(min_length=1, max_length=64)
    min_travel_seconds: int = Field(ge=0)


# ------------------------------------------------------ hidden truth models


class PresenceInterval(_StrictModel):
    """Hidden-truth record of where a character actually was during a time span."""

    character_id: CharacterId
    place_id: str = Field(min_length=1, max_length=64)
    t_start: datetime
    t_end: datetime

    @model_validator(mode="after")
    def _validate_interval(self) -> PresenceInterval:
        _require_aware(self.t_start, "t_start")
        _require_aware(self.t_end, "t_end")
        if self.t_start > self.t_end:
            raise ValueError("t_start must not be after t_end")
        return self


class TruthCharacterProfile(_StrictModel):
    """Hidden-truth character specification including motives and presence."""

    character_id: CharacterId
    name: str = Field(min_length=1, max_length=120)
    role: Literal["witness", "suspect", "victim", "officer", "other"]
    background: str = Field(min_length=1, max_length=4000)
    motive: str | None = Field(default=None, max_length=2000)
    involvement_level: Literal["none", "bystander", "accomplice", "culprit", "victim"] = "none"
    presence: tuple[PresenceInterval, ...] = ()
    lie_targets: tuple[str, ...] = ()


class TrueEvent(_StrictModel):
    """Objective ground-truth timeline event (never shown to ordinary agents)."""

    event_id: str = Field(min_length=1, max_length=64)
    t_start: datetime
    t_end: datetime | None = None
    place_id: str = Field(min_length=1, max_length=64)
    actors: tuple[CharacterId, ...] = ()
    action: str = Field(min_length=1, max_length=2000)
    objects: tuple[str, ...] = ()
    visible_to_witnesses: tuple[CharacterId, ...] = ()

    @model_validator(mode="after")
    def _validate_times(self) -> TrueEvent:
        _require_aware(self.t_start, "t_start")
        if self.t_end is not None:
            _require_aware(self.t_end, "t_end")
            if self.t_start > self.t_end:
                raise ValueError("t_start must not be after t_end")
        return self


class BeliefRecord(_StrictModel):
    """Hidden model of what a character believes and how it relates to truth."""

    belief_id: str = Field(min_length=1, max_length=64)
    holder_character_id: CharacterId
    about_event_ids: tuple[str, ...] = ()
    content: str = Field(min_length=1, max_length=4000)
    source: Literal["saw", "heard", "inferred", "told_by"]
    confidence: Literal["certain", "fairly", "unsure"]
    relation_to_truth: Literal["accurate", "mistaken", "fabricated", "partial"]
    motive: str | None = Field(default=None, max_length=2000)
    distortion_note: str | None = Field(default=None, max_length=1000)


class EvidenceOrigin(_StrictModel):
    """Hidden authenticity and reliability metadata for one evidence item."""

    evidence_id: EvidenceId
    origin_event_ids: tuple[str, ...] = ()
    what_it_truly_shows: str = Field(min_length=1, max_length=4000)
    authenticity: Literal["authentic", "altered", "misattributed"]
    reliability: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    notes: str = Field(default="", max_length=4000)


class PlantedContradiction(_StrictModel):
    """Intended contradiction planted for solvability and evaluation."""

    pc_id: str = Field(min_length=1, max_length=64)
    a_ref: TruthRef
    b_ref: TruthRef
    explanation: str = Field(min_length=1, max_length=4000)
    resolvable_by: tuple[TruthRef, ...] = ()


class TruthPackage(_StrictModel):
    """Complete isolated Hidden Truth package stored in Postgres schema ``truth``."""

    schema_version: str = Field(default=TRUTH_SCHEMA_VERSION, min_length=1)
    truth_package_id: str = Field(min_length=1, max_length=64)
    case_id: CaseId
    seed: int
    generator_version: str = Field(min_length=1, max_length=64)
    culprit_character_id: CharacterId
    verdict_truth: Vote
    summary: str = Field(min_length=1, max_length=8000)
    places: tuple[Place, ...] = ()
    travel_matrix: tuple[TravelEdge, ...] = ()
    characters: tuple[TruthCharacterProfile, ...] = ()
    true_events: tuple[TrueEvent, ...] = ()
    belief_records: tuple[BeliefRecord, ...] = ()
    evidence_origins: tuple[EvidenceOrigin, ...] = ()
    planted_contradictions: tuple[PlantedContradiction, ...] = ()
    sealed_at: datetime | None = None

    @model_validator(mode="after")
    def _validate_sealed_at(self) -> TruthPackage:
        if self.sealed_at is not None:
            _require_aware(self.sealed_at, "sealed_at")
        return self


class PublicationLogEntry(_StrictModel):
    """Audit entry recorded in ``truth.publication_log`` on bundle publication."""

    publication_id: str = Field(min_length=1, max_length=64)
    truth_package_id: str = Field(min_length=1, max_length=64)
    bundle_sha256: str = Field(min_length=64, max_length=64)
    published_items: dict[str, Any] = Field(default_factory=dict)
    published_at: datetime

    @model_validator(mode="after")
    def _validate_published_at(self) -> PublicationLogEntry:
        _require_aware(self.published_at, "published_at")
        return self


# --------------------------------------------------- publishable bundle models


class BundlePublicCharacter(_StrictModel):
    """Public character profile safe for agents and spectator UI."""

    character_id: CharacterId
    name: str = Field(min_length=1, max_length=120)
    role: Literal["witness", "suspect", "victim", "officer", "other"]
    appearance: str = Field(default="", max_length=1000)
    public_summary: str = Field(default="", max_length=2000)
    traits: tuple[str, ...] = ()


class BundleEvidenceItem(_StrictModel):
    """Publishable evidence artifact metadata (zero hidden authenticity/reliability)."""

    evidence_id: EvidenceId
    kind: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    media_type: MediaType
    file_path: str = Field(min_length=1, max_length=1024)
    sha256: str = Field(min_length=64, max_length=64)
    owner_principal_id: PrincipalId
    summary: str = Field(default="", max_length=2000)


class KnowledgeSheetItem(_StrictModel):
    """Single belief statement published to a witness/suspect without truth relation."""

    item_id: str = Field(min_length=1, max_length=64)
    content: str = Field(min_length=1, max_length=4000)
    source: Literal["saw", "heard", "inferred", "told_by"]
    confidence: Literal["certain", "fairly", "unsure"]


class PublishedKnowledgeSheet(_StrictModel):
    """Published witness/suspect Knowledge Sheet (truth relation & motives stripped)."""

    sheet_id: str = Field(min_length=1, max_length=64)
    character_id: CharacterId
    principal_id: PrincipalId
    background: str = Field(default="", max_length=4000)
    items: tuple[KnowledgeSheetItem, ...] = ()
    allowed_entity_ids: tuple[str, ...] = ()


class InitialDistribution(_StrictModel):
    """Initial authorized distribution mapping principals to published items."""

    grants_by_principal: dict[PrincipalId, tuple[EvidenceId, ...]] = Field(default_factory=dict)
    knowledge_sheets_by_principal: dict[PrincipalId, str] = Field(default_factory=dict)
    workspace_seeds_by_principal: dict[PrincipalId, tuple[str, ...]] = Field(default_factory=dict)


class BundleManifest(_StrictModel):
    """Integrity manifest identifying a publishable Case Bundle snapshot."""

    schema_version: str = Field(default=BUNDLE_SCHEMA_VERSION, min_length=1)
    case_id: CaseId
    bundle_version: str = Field(min_length=1, max_length=64)
    generator_version: str = Field(min_length=1, max_length=64)
    seed: int
    file_hashes: dict[str, str] = Field(default_factory=dict)
    bundle_sha256: str = Field(min_length=64, max_length=64)
    created_at: datetime

    @model_validator(mode="after")
    def _validate_created_at(self) -> BundleManifest:
        _require_aware(self.created_at, "created_at")
        return self


class CaseBundle(_StrictModel):
    """Publishable Case Bundle guaranteed free of Hidden Truth fields."""

    schema_version: str = Field(default=BUNDLE_SCHEMA_VERSION, min_length=1)
    case_id: CaseId
    title: str = Field(min_length=1, max_length=255)
    jurisdiction_profile: str = Field(min_length=1, max_length=64)
    public_brief: str = Field(min_length=1, max_length=8000)
    manifest: BundleManifest
    characters: tuple[BundlePublicCharacter, ...] = ()
    evidence: tuple[BundleEvidenceItem, ...] = ()
    knowledge_sheets: tuple[PublishedKnowledgeSheet, ...] = ()
    initial_distribution: InitialDistribution = Field(default_factory=InitialDistribution)


# ----------------------------------------------------------- schema exports


_BUNDLE_SCHEMA_MODELS: tuple[tuple[str, type[BaseModel]], ...] = (
    ("BundlePublicCharacter", BundlePublicCharacter),
    ("BundleEvidenceItem", BundleEvidenceItem),
    ("KnowledgeSheetItem", KnowledgeSheetItem),
    ("PublishedKnowledgeSheet", PublishedKnowledgeSheet),
    ("InitialDistribution", InitialDistribution),
    ("BundleManifest", BundleManifest),
    ("CaseBundle", CaseBundle),
)

_TRUTH_SCHEMA_MODELS: tuple[tuple[str, type[BaseModel]], ...] = (
    ("TruthRef", TruthRef),
    ("Place", Place),
    ("TravelEdge", TravelEdge),
    ("PresenceInterval", PresenceInterval),
    ("TruthCharacterProfile", TruthCharacterProfile),
    ("TrueEvent", TrueEvent),
    ("BeliefRecord", BeliefRecord),
    ("EvidenceOrigin", EvidenceOrigin),
    ("PlantedContradiction", PlantedContradiction),
    ("TruthPackage", TruthPackage),
    ("PublicationLogEntry", PublicationLogEntry),
)


def export_bundle_json_schemas(version: str = BUNDLE_SCHEMA_VERSION) -> dict[str, Any]:
    """Export JSON Schemas for the publishable Case Bundle family only."""
    return {
        "schema_version": version,
        "$schema": JSON_SCHEMA_DIALECT,
        "schemas": {
            name: model.model_json_schema(mode="serialization")
            for name, model in _BUNDLE_SCHEMA_MODELS
        },
    }


def export_truth_json_schemas(version: str = TRUTH_SCHEMA_VERSION) -> dict[str, Any]:
    """Export JSON Schemas for the isolated Hidden Truth Package family."""
    return {
        "schema_version": version,
        "$schema": JSON_SCHEMA_DIALECT,
        "schemas": {
            name: model.model_json_schema(mode="serialization")
            for name, model in _TRUTH_SCHEMA_MODELS
        },
    }


__all__ = [
    "BUNDLE_SCHEMA_VERSION",
    "HIDDEN_ONLY_FIELD_NAMES",
    "JSON_SCHEMA_DIALECT",
    "TRUTH_SCHEMA_VERSION",
    "BeliefRecord",
    "BundleEvidenceItem",
    "BundleManifest",
    "BundlePublicCharacter",
    "CaseBundle",
    "EvidenceOrigin",
    "InitialDistribution",
    "KnowledgeSheetItem",
    "Place",
    "PlantedContradiction",
    "PresenceInterval",
    "PublicationLogEntry",
    "PublishedKnowledgeSheet",
    "TravelEdge",
    "TrueEvent",
    "TruthCharacterProfile",
    "TruthPackage",
    "TruthRef",
    "export_bundle_json_schemas",
    "export_truth_json_schemas",
]
