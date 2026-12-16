"""Embedding services and versioned index metadata (RAG-002).

Public surface:

- :class:`EmbeddingService` -- backend-agnostic contract with batching,
  validation and unit normalization.
- :class:`BGEM3EmbeddingService` -- lazy BGE-M3 dense adapter with ``unload()``.
- :class:`EmbeddingIndexMetadata` -- model/version/dimension record stored with
  every index.
"""

from __future__ import annotations

from .bge_m3 import (
    BGE_M3_AUDITED_REVISION,
    BGE_M3_DIMENSION,
    BGE_M3_MAX_LENGTH,
    BGE_M3_MODEL_ID,
    BGEM3EmbeddingService,
)
from .errors import (
    EmbeddingBackendError,
    EmbeddingBackendUnavailableError,
    EmbeddingConfigurationError,
    EmbeddingDimensionMismatchError,
    EmbeddingError,
    EmbeddingInputError,
    EmbeddingMetadataMismatchError,
)
from .metadata import EMBEDDING_SCHEMA_VERSION, EmbeddingIndexMetadata
from .service import EmbeddingService

__all__ = [
    "BGE_M3_AUDITED_REVISION",
    "BGE_M3_DIMENSION",
    "BGE_M3_MAX_LENGTH",
    "BGE_M3_MODEL_ID",
    "BGEM3EmbeddingService",
    "EMBEDDING_SCHEMA_VERSION",
    "EmbeddingBackendError",
    "EmbeddingBackendUnavailableError",
    "EmbeddingConfigurationError",
    "EmbeddingDimensionMismatchError",
    "EmbeddingError",
    "EmbeddingIndexMetadata",
    "EmbeddingInputError",
    "EmbeddingMetadataMismatchError",
    "EmbeddingService",
]
