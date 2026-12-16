"""Embedding service contract with batching, validation and normalization (RAG-002).

The base class owns the rules every backend must share: blank-text rejection,
ordered output, exact dimensionality, finite values, unit normalization and
metadata compatibility. A backend only implements ``_encode``; this keeps the
BGE-M3 adapter small and makes mock backends behave like the real one in tests.

The service never logs, caches or persists input text. Callers must authorize
evidence through ``PermissionService`` before embedding it; producing a vector
is not an access-control decision (INV-01, INV-02).
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Sequence

from .errors import (
    EmbeddingBackendError,
    EmbeddingConfigurationError,
    EmbeddingDimensionMismatchError,
    EmbeddingInputError,
)
from .metadata import EmbeddingIndexMetadata


class EmbeddingService(ABC):
    """Backend-agnostic text embedder with strict, deterministic output rules."""

    def __init__(self, *, batch_size: int = 8, normalize: bool = True) -> None:
        if not isinstance(batch_size, int) or isinstance(batch_size, bool) or batch_size < 1:
            raise EmbeddingConfigurationError("batch_size must be a positive integer")
        self._batch_size = batch_size
        self._normalize = normalize

    @property
    @abstractmethod
    def metadata(self) -> EmbeddingIndexMetadata:
        """Describe the model, version, dimension and normalization of this service."""

    @property
    def batch_size(self) -> int:
        """Default number of texts sent to the backend per encode call."""
        return self._batch_size

    @property
    def dimension(self) -> int:
        """Vector width promised by :attr:`metadata`."""
        return self.metadata.dimension

    @property
    def normalize(self) -> bool:
        """Whether output vectors are normalized to unit L2 length."""
        return self._normalize

    def embed(
        self,
        texts: Sequence[str],
        *,
        batch_size: int | None = None,
    ) -> list[list[float]]:
        """Embed ``texts`` in input order, returning one vector per text.

        An empty sequence returns an empty list without touching the backend.
        ``batch_size`` overrides the service default for this call only.
        """
        cleaned = self._validate_texts(texts)
        if not cleaned:
            return []
        resolved_batch_size = self._resolve_batch_size(batch_size)
        raw_vectors = self._encode(cleaned, resolved_batch_size)
        return self._finalize(raw_vectors, expected_count=len(cleaned))

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string using the same contract as documents."""
        return self.embed([text])[0]

    @abstractmethod
    def _encode(self, texts: list[str], batch_size: int) -> Sequence[Sequence[float]]:
        """Return raw vectors for ``texts``; validation happens in :meth:`embed`."""

    def _resolve_batch_size(self, batch_size: int | None) -> int:
        """Validate a per-call batch override or fall back to the default."""
        if batch_size is None:
            return self._batch_size
        if not isinstance(batch_size, int) or isinstance(batch_size, bool) or batch_size < 1:
            raise EmbeddingInputError("batch_size must be a positive integer")
        return batch_size

    def _validate_texts(self, texts: Sequence[str]) -> list[str]:
        """Reject a bare string, non-string items and whitespace-only text."""
        if isinstance(texts, (str, bytes)):
            raise EmbeddingInputError("texts must be a sequence of strings, not a single string")
        cleaned: list[str] = []
        for index, text in enumerate(texts):
            if not isinstance(text, str):
                raise EmbeddingInputError(f"text at index {index} must be a string")
            if not text.strip():
                raise EmbeddingInputError(f"text at index {index} must not be blank")
            cleaned.append(text)
        return cleaned

    def _finalize(
        self,
        raw_vectors: Sequence[Sequence[float]],
        *,
        expected_count: int,
    ) -> list[list[float]]:
        """Convert, dimension-check, finiteness-check and normalize backend output."""
        if len(raw_vectors) != expected_count:
            raise EmbeddingBackendError(
                f"embedding backend returned {len(raw_vectors)} vectors for "
                f"{expected_count} texts"
            )

        dimension = self.dimension
        result: list[list[float]] = []
        for index, vector in enumerate(raw_vectors):
            try:
                values = [float(component) for component in vector]
            except (TypeError, ValueError) as exc:
                raise EmbeddingBackendError(
                    f"embedding vector at index {index} is not numeric"
                ) from exc
            if len(values) != dimension:
                raise EmbeddingDimensionMismatchError(dimension, len(values))
            if not all(math.isfinite(value) for value in values):
                raise EmbeddingBackendError(
                    f"embedding vector at index {index} contains a non-finite value"
                )
            if self._normalize:
                values = self._normalize_vector(values, index=index)
            result.append(values)
        return result

    @staticmethod
    def _normalize_vector(values: list[float], *, index: int) -> list[float]:
        """Return the unit-L2 form of ``values`` or reject a zero vector."""
        norm = math.sqrt(math.fsum(value * value for value in values))
        if norm == 0.0:
            raise EmbeddingBackendError(
                f"embedding vector at index {index} has zero norm and cannot be normalized"
            )
        return [value / norm for value in values]


__all__ = ["EmbeddingService"]
