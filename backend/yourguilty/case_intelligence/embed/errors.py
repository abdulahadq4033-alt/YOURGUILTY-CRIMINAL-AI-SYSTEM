"""Typed failures raised by the embedding service (RAG-002).

Keeping the failure modes explicit lets retrieval and indexing code distinguish
bad configuration (a startup error), bad input (a caller error), an incompatible
index (a re-index signal), and a missing optional backend (an install problem)
without parsing message text.
"""

from __future__ import annotations


class EmbeddingError(Exception):
    """Base class for every embedding-service failure."""


class EmbeddingConfigurationError(EmbeddingError, ValueError):
    """The service was constructed with an invalid device, dtype or length."""


class EmbeddingInputError(EmbeddingError, ValueError):
    """The caller supplied blank text, a non-string item or an invalid batch size."""


class EmbeddingBackendError(EmbeddingError, RuntimeError):
    """The model backend returned malformed output (wrong count, non-finite, zero norm)."""


class EmbeddingDimensionMismatchError(EmbeddingError, ValueError):
    """A vector or index has a different dimension than the service contract."""

    def __init__(self, expected: int, actual: int) -> None:
        self.expected = expected
        self.actual = actual
        super().__init__(
            f"embedding dimension mismatch: expected {expected}, got {actual}"
        )


class EmbeddingMetadataMismatchError(EmbeddingError, ValueError):
    """An index was built with a different model, version, normalization or schema."""


class EmbeddingBackendUnavailableError(EmbeddingError, RuntimeError):
    """The optional model backend is not installed or cannot be imported."""


__all__ = [
    "EmbeddingBackendError",
    "EmbeddingBackendUnavailableError",
    "EmbeddingConfigurationError",
    "EmbeddingDimensionMismatchError",
    "EmbeddingError",
    "EmbeddingInputError",
    "EmbeddingMetadataMismatchError",
]
