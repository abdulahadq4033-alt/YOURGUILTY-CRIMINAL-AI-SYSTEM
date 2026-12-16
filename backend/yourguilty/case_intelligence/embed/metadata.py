"""Versioned embedding metadata stored with every vector index (RAG-002).

A Qdrant collection is only meaningful together with the exact embedder that
produced its vectors. This module records the model family, the audited weight
revision, the vector dimension, normalization, precision and maximum input
length so a later index write can refuse an incompatible embedder instead of
silently mixing vector spaces.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from yourguilty.domain.models import DomainModel

from .errors import EmbeddingDimensionMismatchError, EmbeddingMetadataMismatchError

EMBEDDING_SCHEMA_VERSION = "1.0"

EmbeddingDType = Literal["float32", "float16"]


class EmbeddingIndexMetadata(DomainModel):
    """Immutable description of the embedder that owns an index.

    ``model_version`` is the audited model revision or a deployment-defined
    snapshot identifier. It is recorded, not guessed: callers that pin a local
    snapshot should pass that snapshot's identifier.
    """

    model_id: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    dimension: int = Field(gt=0, le=65_536)
    normalized: bool
    dtype: EmbeddingDType
    max_length: int = Field(ge=1, le=32_768)
    schema_version: str = Field(default=EMBEDDING_SCHEMA_VERSION, min_length=1)

    @field_validator("model_id", "model_version", "schema_version")
    @classmethod
    def _validate_identifiers(cls, value: str) -> str:
        """Reject blank identifiers before they reach index metadata."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("embedding metadata identifiers must not be blank")
        return cleaned

    def require_compatible(self, other: EmbeddingIndexMetadata) -> None:
        """Raise if ``other`` cannot share an index with this metadata.

        Dimension is checked first because a mismatch is the most common
        re-index signal; model, version, normalization and schema must also
        match so vectors from different spaces are never mixed.
        """
        if self.dimension != other.dimension:
            raise EmbeddingDimensionMismatchError(self.dimension, other.dimension)
        if self.model_id != other.model_id:
            raise EmbeddingMetadataMismatchError(
                f"embedding model mismatch: index uses {self.model_id!r}, "
                f"service uses {other.model_id!r}"
            )
        if self.model_version != other.model_version:
            raise EmbeddingMetadataMismatchError(
                f"embedding model version mismatch: index uses {self.model_version!r}, "
                f"service uses {other.model_version!r}"
            )
        if self.normalized != other.normalized:
            raise EmbeddingMetadataMismatchError(
                "embedding normalization mismatch: index and service must agree"
            )
        if self.schema_version != other.schema_version:
            raise EmbeddingMetadataMismatchError(
                f"embedding metadata schema mismatch: index uses {self.schema_version!r}, "
                f"service uses {other.schema_version!r}"
            )


__all__ = ["EMBEDDING_SCHEMA_VERSION", "EmbeddingDType", "EmbeddingIndexMetadata"]
