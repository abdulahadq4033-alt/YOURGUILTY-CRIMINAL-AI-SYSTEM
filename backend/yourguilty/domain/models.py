"""Shared pure domain value objects and base models (I/O-free)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from yourguilty.domain.enums import (
    AccessScopeKind,
    CameraHint,
    Emotion,
    Gesture,
    ProvenanceProducer,
    TimePrecision,
)
from yourguilty.domain.ids import ClaimId, EvidenceId, EvidenceVersionId, ObservationId, PrincipalId


class DomainModel(BaseModel):
    """Immutable strict Pydantic base class for pure domain models."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class BoundingBox(DomainModel):
    """Normalized or pixel bounding box inside an image or video frame."""

    x: float = Field(ge=0.0)
    y: float = Field(ge=0.0)
    width: float = Field(gt=0.0)
    height: float = Field(gt=0.0)


class Locator(DomainModel):
    """Fine-grained location inside an evidence artifact."""

    page: int | None = Field(default=None, ge=1)
    line: int | None = Field(default=None, ge=1)
    t_start: float | None = Field(default=None, ge=0.0)
    t_end: float | None = Field(default=None, ge=0.0)
    frame_ts: float | None = Field(default=None, ge=0.0)
    bbox: BoundingBox | None = None

    @model_validator(mode="after")
    def _validate_coordinates(self) -> Locator:
        has_coord = any(
            v is not None
            for v in (self.page, self.line, self.t_start, self.t_end, self.frame_ts, self.bbox)
        )
        if not has_coord:
            raise ValueError("Locator must specify at least one position field")
        if self.t_start is not None and self.t_end is not None and self.t_end < self.t_start:
            raise ValueError("Locator t_end must be >= t_start")
        return self


class EvidenceRef(DomainModel):
    """Citation reference pointing to an evidence item, optional locator, and quote."""

    evidence_id: EvidenceId
    locator: Locator | None = None
    quote: str | None = Field(default=None, max_length=200)


class ClaimRef(DomainModel):
    """Reference to a recorded claim in the Case Graph / Claim Ledger."""

    claim_id: ClaimId


class TimeValue(DomainModel):
    """Timestamp with explicit precision, confidence, and source (EVIDENCE_PROVENANCE.md)."""

    value: datetime
    tz: str | None = None
    precision: TimePrecision
    confidence: float = Field(ge=0.0, le=1.0)
    source: str = Field(min_length=1)


class ExtractedTime(DomainModel):
    """Timestamp extracted from artifact content alongside its locator."""

    time: TimeValue
    locator: Locator | None = None
    raw_text: str | None = None


class TimeSet(DomainModel):
    """Multi-timestamp evidence time model; original/displayed/uploaded stay separate."""

    event_time: TimeValue | None = None
    document_created_at: datetime | None = None
    uploaded_at: datetime
    recorded_at: datetime | None = None
    displayed_time: TimeValue | None = None
    extracted_time: tuple[ExtractedTime, ...] = ()


class ClockOffsetHypothesis(DomainModel):
    """Hypothesis explaining clock skew (e.g. CCTV clock ahead by 15 minutes)."""

    evidence_id: EvidenceId
    offset_seconds: int
    basis: str = Field(min_length=1)
    support_refs: tuple[EvidenceRef, ...] = ()
    confidence: float = Field(ge=0.0, le=1.0)
    asserted_by: PrincipalId | Literal["rule"]


class Provenance(DomainModel):
    """Origin chain for every ingested or derived artifact (EVIDENCE_PROVENANCE.md)."""

    source_evidence_version_id: EvidenceVersionId
    locator: Locator | None = None
    produced_by: ProvenanceProducer
    tool: str | None = None
    tool_version: str | None = None
    model: str | None = None
    inputs: tuple[str, ...] = ()
    created_at: datetime


class AccessLabel(DomainModel):
    """Visibility label supporting INV-05 least-permissive inheritance."""

    scope_kind: AccessScopeKind
    principals: frozenset[PrincipalId] = Field(default_factory=frozenset)
    derived_from: tuple[EvidenceId, ...] = ()

    @model_validator(mode="after")
    def _validate_scope_consistency(self) -> AccessLabel:
        if self.scope_kind is not AccessScopeKind.PRINCIPALS and self.principals:
            raise ValueError("Non-principal scope labels must not list specific principals")
        return self

    @classmethod
    def restrict(cls, labels: Sequence[AccessLabel]) -> AccessLabel:
        """Compute the most restrictive label across all source labels (INV-05)."""
        if not labels:
            raise ValueError("Cannot compute restrictive label from an empty sequence")

        derived_ids: list[EvidenceId] = []
        for label in labels:
            for ev_id in label.derived_from:
                if ev_id not in derived_ids:
                    derived_ids.append(ev_id)

        principal_sets = [
            label.principals
            for label in labels
            if label.scope_kind is AccessScopeKind.PRINCIPALS
        ]
        if principal_sets:
            intersected = frozenset.intersection(*principal_sets)
            return cls(
                scope_kind=AccessScopeKind.PRINCIPALS,
                principals=intersected,
                derived_from=tuple(derived_ids),
            )

        if any(label.scope_kind is AccessScopeKind.RECORD for label in labels):
            return cls(
                scope_kind=AccessScopeKind.RECORD,
                principals=frozenset(),
                derived_from=tuple(derived_ids),
            )

        return cls(
            scope_kind=AccessScopeKind.PUBLIC,
            principals=frozenset(),
            derived_from=tuple(derived_ids),
        )


class Observation(DomainModel):
    """Derived observation (OCR, caption, transcript, scene, entity) with provenance.

    Maps to the existing ``derived_observations`` row: ``text`` is stored in the
    ``content`` column, extractor identity lives in ``provenance.tool`` and
    ``provenance.tool_version``, and ``label`` is the inherited least-permissive
    source label (INV-05).
    """

    observation_id: ObservationId
    evidence_version_id: EvidenceVersionId
    kind: Literal["ocr", "caption", "transcript", "scene", "entity"]
    text: str = Field(min_length=1)
    locator: Locator
    provenance: Provenance
    label: AccessLabel
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    extracted_ts: datetime
    supersedes_id: ObservationId | None = None

    @property
    def content(self) -> str:
        """Return the observation text under the database column name."""
        return self.text

    @property
    def extractor(self) -> str | None:
        """Return the extractor tool name recorded in provenance."""
        return self.provenance.tool

    @property
    def extractor_version(self) -> str | None:
        """Return the extractor tool version recorded in provenance."""
        return self.provenance.tool_version


class PresentationHints(DomainModel):
    """Enum-validated courtroom presentation hints (EVENT_CONTRACTS.md)."""

    emotion: Emotion = Emotion.NEUTRAL
    gesture: Gesture = Gesture.NONE
    camera_hint: CameraHint = CameraHint.NONE
