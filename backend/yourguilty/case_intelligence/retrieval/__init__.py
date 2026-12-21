"""Permission-aware retrieval modules."""

from .hybrid import (
    DEFAULT_CANDIDATE_LIMIT,
    DEFAULT_RRF_K,
    DEFAULT_TOP_K,
    FusedHit,
    HybridRetriever,
    reciprocal_rank_fusion,
)
from .rerank import (
    BGE_RERANKER_DEFAULT_BATCH_SIZE,
    BGE_RERANKER_DEFAULT_MAX_LENGTH,
    BGE_RERANKER_MAX_LENGTH,
    BGE_RERANKER_MODEL_ID,
    BGEReranker,
    NoOpReranker,
    RerankBackendError,
    RerankBackendUnavailableError,
    RerankConfigurationError,
    RerankedHit,
    Reranker,
    RerankerFactory,
    RerankError,
    RerankResult,
)

__all__ = [
    "BGE_RERANKER_DEFAULT_BATCH_SIZE",
    "BGE_RERANKER_DEFAULT_MAX_LENGTH",
    "BGE_RERANKER_MAX_LENGTH",
    "BGE_RERANKER_MODEL_ID",
    "DEFAULT_CANDIDATE_LIMIT",
    "DEFAULT_RRF_K",
    "DEFAULT_TOP_K",
    "BGEReranker",
    "FusedHit",
    "HybridRetriever",
    "NoOpReranker",
    "RerankBackendError",
    "RerankBackendUnavailableError",
    "RerankConfigurationError",
    "RerankError",
    "RerankResult",
    "RerankedHit",
    "Reranker",
    "RerankerFactory",
    "reciprocal_rank_fusion",
]
