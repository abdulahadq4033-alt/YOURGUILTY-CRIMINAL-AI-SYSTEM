"""Versioned chunk, citation and retrieval schemas (RAG-001).

These models are the stable boundary between evidence ingestion, retrieval and
agent context assembly. They deliberately reuse the shared domain :class:`Locator`
so page, time-range and frame positions have one validation rule everywhere.

Labels are hints for propagation and observability only. Authoritative access is
always resolved by ``PermissionService`` from evidence grants and admission state.
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from yourguilty.domain.enums import ExtractionStatus, MediaType, SourceKind
from yourguilty.domain.ids import CaseId, ChunkId, DocumentId, EvidenceId, EvidenceVersionId
from yourguilty.domain.models import AccessLabel, DomainModel, Locator, TimeSet

SCHEMA_VERSION = "1.0"
JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"


class ChunkMeta(DomainModel):
    """Metadata required to retrieve, cite and authorize one indexed chunk.

    The chunk text itself is not embedded here; it travels with the retrieval
    result so metadata-only query paths never become a content leak.
    """

    case_id: CaseId
    document_id: DocumentId
    evidence_id: EvidenceId
    evidence_version_id: EvidenceVersionId
    chunk_id: ChunkId
    chunk_index: int = Field(ge=0)
    media_type: MediaType
    source_type: str = Field(min_length=1)
    locator: Locator
    source_kind: SourceKind
    extractor: str = Field(min_length=1)
    extractor_version: str = Field(min_length=1)
    extractor_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    timestamps: TimeSet
    label: AccessLabel
    extraction_status: ExtractionStatus
    lang: str | None = None
    annotations: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _validate_annotations(self) -> ChunkMeta:
        """Keep advisory annotations non-empty, unique and deterministic."""
        if any(not annotation.strip() for annotation in self.annotations):
            raise ValueError("annotations must contain non-empty strings")
        if len(set(self.annotations)) != len(self.annotations):
            raise ValueError("annotations must not contain duplicates")
        if self.lang is not None and not self.lang.strip():
            raise ValueError("lang must be a non-empty string when provided")
        return self


class Citation(DomainModel):
    """A verified reference to an exact evidence location and quoted span."""

    evidence_id: EvidenceId
    locator: Locator
    quote: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _validate_quote(self) -> Citation:
        """Reject whitespace-only quotes before a citation reaches a prompt."""
        if not self.quote.strip():
            raise ValueError("citation quote must not be whitespace-only")
        return self


class RetrievedPassage(DomainModel):
    """One authorized passage returned by retrieval with its verified citation."""

    chunk_id: ChunkId
    evidence_id: EvidenceId
    text: str = Field(min_length=1)
    score: float = Field(allow_inf_nan=False)
    locator: Locator
    source_kind: SourceKind
    extractor: str | None = None
    extractor_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    citation: Citation

    @model_validator(mode="after")
    def _validate_passage(self) -> RetrievedPassage:
        """Prevent a passage from citing a different evidence item."""
        if self.citation.evidence_id != self.evidence_id:
            raise ValueError("citation evidence_id must match the passage evidence_id")
        if not self.text.strip():
            raise ValueError("retrieved passage text must not be whitespace-only")
        if self.extractor is not None and not self.extractor.strip():
            raise ValueError("extractor must be non-empty when provided")
        return self


_SCHEMA_MODELS: tuple[tuple[str, type[DomainModel]], ...] = (
    ("ChunkMeta", ChunkMeta),
    ("Locator", Locator),
    ("Citation", Citation),
    ("RetrievedPassage", RetrievedPassage),
)


def export_json_schemas(version: str = SCHEMA_VERSION) -> dict[str, Any]:
    """Return a JSON-serializable, versioned bundle of the RAG schema contracts."""
    if not version.strip():
        raise ValueError("schema version must not be empty")
    return {
        "schema_version": version,
        "$schema": JSON_SCHEMA_DIALECT,
        "schemas": {
            name: model.model_json_schema(mode="serialization")
            for name, model in _SCHEMA_MODELS
        },
    }


__all__ = [
    "JSON_SCHEMA_DIALECT",
    "SCHEMA_VERSION",
    "ChunkMeta",
    "Citation",
    "Locator",
    "RetrievedPassage",
    "export_json_schemas",
]
