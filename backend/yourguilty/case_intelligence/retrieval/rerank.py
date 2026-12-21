"""Cross-encoder reranker interface and BGE Reranker v2-M3 adapter (RAG-007).

The optional ``FlagEmbedding`` backend is imported lazily on first rerank call
so importing this module and running unit tests require no PyTorch installation.
When disabled or when the candidate list is below ``min_candidates_to_rerank``
(small corpora), reranking is skipped cleanly and the fused order is preserved.

Memory note (AUD-002): on the 4 GiB development GPU the embedder and reranker
must not co-reside. Load sequentially and call :meth:`unload` (or use a
``with`` block) between stages.
"""

from __future__ import annotations

import gc
import math
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from .hybrid import FusedHit

BGE_RERANKER_MODEL_ID = "BAAI/bge-reranker-v2-m3"
BGE_RERANKER_DEFAULT_MAX_LENGTH = 512
BGE_RERANKER_DEFAULT_BATCH_SIZE = 16
BGE_RERANKER_MAX_LENGTH = 8192

RerankerFactory = Callable[..., Any]


class RerankError(Exception):
    """Base failure raised by reranker components."""


class RerankConfigurationError(RerankError, ValueError):
    """Invalid reranker configuration."""


class RerankBackendUnavailableError(RerankError, RuntimeError):
    """Optional reranker dependency or requested CUDA device is unavailable."""


class RerankBackendError(RerankError, RuntimeError):
    """Reranker backend returned malformed, missing, or non-finite scores."""


@dataclass(frozen=True, slots=True)
class RerankedHit:
    """One hit after optional cross-encoder reranking."""

    point_id: str
    chunk_id: str
    evidence_id: str
    text: str
    score: float
    fused_score: float
    rerank_score: float | None
    reranked: bool
    dense_rank: int | None
    lexical_rank: int | None
    dense_score: float | None
    lexical_score: float | None
    payload: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class RerankResult:
    """Ordered rerank output with measured wall-clock latency."""

    hits: tuple[RerankedHit, ...]
    latency_ms: float
    applied: bool


def _passthrough_hit(hit: FusedHit) -> RerankedHit:
    return RerankedHit(
        point_id=hit.point_id,
        chunk_id=hit.chunk_id,
        evidence_id=hit.evidence_id,
        text=hit.text,
        score=hit.score,
        fused_score=hit.score,
        rerank_score=None,
        reranked=False,
        dense_rank=hit.dense_rank,
        lexical_rank=hit.lexical_rank,
        dense_score=hit.dense_score,
        lexical_score=hit.lexical_score,
        payload=MappingProxyType(dict(hit.payload)),
    )


def _validate_top_k(top_k: int | None) -> int | None:
    if top_k is None:
        return None
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise RerankConfigurationError("top_k must be a positive integer when provided")
    return top_k


def _torch_cuda_state() -> bool | None:
    try:
        import torch
    except ImportError:
        return None
    return bool(torch.cuda.is_available())


def _resolve_device(device: str) -> str:
    cleaned = device.strip()
    if not cleaned:
        raise RerankConfigurationError("device must not be blank")
    if cleaned == "auto":
        return "cuda:0" if _torch_cuda_state() else "cpu"
    if cleaned.startswith("cuda"):
        state = _torch_cuda_state()
        if state is None:
            raise RerankBackendUnavailableError(
                "CUDA device requested but PyTorch is not installed. Install the "
                "'embeddings' extra or select device='cpu'."
            )
        if not state:
            raise RerankConfigurationError(
                "CUDA device requested but torch.cuda is not available"
            )
    return cleaned


def _resolve_fp16(use_fp16: bool | None, device: str) -> bool:
    if use_fp16 is None:
        return device.startswith("cuda")
    if use_fp16 and not device.startswith("cuda"):
        raise RerankConfigurationError(
            "use_fp16=True requires a CUDA device; use use_fp16=False on CPU"
        )
    return use_fp16


def _default_reranker_factory(*, model_id: str, device: str, use_fp16: bool) -> Any:
    try:
        from FlagEmbedding import FlagReranker
    except ImportError as exc:
        raise RerankBackendUnavailableError(
            "BGE Reranker v2-M3 requires the optional 'embeddings' dependencies. "
            "Install with `uv pip install -e '.[embeddings]'` or "
            "`pip install 'FlagEmbedding>=1.4.2'`."
        ) from exc
    return FlagReranker(model_id, use_fp16=use_fp16, devices=device)


class Reranker(ABC):
    """Abstract cross-encoder reranker over fused retrieval hits."""

    @abstractmethod
    def rerank(
        self,
        query: str,
        candidates: Sequence[FusedHit],
        *,
        top_k: int | None = None,
    ) -> RerankResult:
        """Score and reorder *candidates* for *query* and record latency."""

    def unload(self) -> None:  # noqa: B027
        """Release any resident model resources (no-op by default)."""


class NoOpReranker(Reranker):
    """Explicitly disabled reranker that preserves fused order."""

    def rerank(
        self,
        query: str,
        candidates: Sequence[FusedHit],
        *,
        top_k: int | None = None,
    ) -> RerankResult:
        if not isinstance(query, str) or not query.strip():
            raise RerankConfigurationError("query must be a non-blank string")
        limit = _validate_top_k(top_k)
        start = time.perf_counter()
        selected = list(candidates[:limit]) if limit is not None else list(candidates)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return RerankResult(
            hits=tuple(_passthrough_hit(hit) for hit in selected),
            latency_ms=elapsed_ms,
            applied=False,
        )


class BGEReranker(Reranker):
    """Lazy-loading BGE Reranker v2-M3 adapter with sequential-load cleanup."""

    def __init__(
        self,
        *,
        model_id: str = BGE_RERANKER_MODEL_ID,
        device: str = "auto",
        use_fp16: bool | None = None,
        batch_size: int = BGE_RERANKER_DEFAULT_BATCH_SIZE,
        max_length: int = BGE_RERANKER_DEFAULT_MAX_LENGTH,
        enabled: bool = True,
        min_candidates_to_rerank: int = 2,
        model_factory: RerankerFactory | None = None,
    ) -> None:
        if not isinstance(model_id, str) or not model_id.strip():
            raise RerankConfigurationError("model_id must not be blank")
        if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1:
            raise RerankConfigurationError("batch_size must be a positive integer")
        if (
            isinstance(max_length, bool)
            or not isinstance(max_length, int)
            or not 1 <= max_length <= BGE_RERANKER_MAX_LENGTH
        ):
            raise RerankConfigurationError(
                f"max_length must be an integer between 1 and {BGE_RERANKER_MAX_LENGTH}"
            )
        if not isinstance(enabled, bool):
            raise RerankConfigurationError("enabled must be a boolean")
        if (
            isinstance(min_candidates_to_rerank, bool)
            or not isinstance(min_candidates_to_rerank, int)
            or min_candidates_to_rerank < 1
        ):
            raise RerankConfigurationError("min_candidates_to_rerank must be a positive integer")
        if model_factory is not None and not callable(model_factory):
            raise RerankConfigurationError("model_factory must be callable")

        self._model_id = model_id.strip()
        self._device = _resolve_device(device)
        self._use_fp16 = _resolve_fp16(use_fp16, self._device)
        self._batch_size = batch_size
        self._max_length = max_length
        self._enabled = enabled
        self._min_candidates = min_candidates_to_rerank
        self._model_factory = model_factory or _default_reranker_factory
        self._model: Any | None = None
        self._lock = threading.RLock()

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def device(self) -> str:
        return self._device

    @property
    def use_fp16(self) -> bool:
        return self._use_fp16

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def _ensure_model(self) -> Any:
        with self._lock:
            if self._model is None:
                model = self._model_factory(
                    model_id=self._model_id,
                    device=self._device,
                    use_fp16=self._use_fp16,
                )
                if model is None:
                    raise RerankBackendError("BGE reranker model factory returned None")
                self._model = model
            return self._model

    def rerank(
        self,
        query: str,
        candidates: Sequence[FusedHit],
        *,
        top_k: int | None = None,
    ) -> RerankResult:
        if not isinstance(query, str) or not query.strip():
            raise RerankConfigurationError("query must be a non-blank string")
        limit = _validate_top_k(top_k)
        items = list(candidates)
        start = time.perf_counter()

        if not self._enabled or len(items) < self._min_candidates:
            selected = items[:limit] if limit is not None else items
            return RerankResult(
                hits=tuple(_passthrough_hit(hit) for hit in selected),
                latency_ms=(time.perf_counter() - start) * 1000.0,
                applied=False,
            )

        model = self._ensure_model()
        pairs = [[query, hit.text] for hit in items]
        scores = self._compute_scores(model, pairs)
        if len(scores) != len(items):
            raise RerankBackendError(
                f"reranker returned {len(scores)} scores for {len(items)} candidates"
            )

        reranked: list[RerankedHit] = []
        for hit, raw_score in zip(items, scores, strict=True):
            if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
                raise RerankBackendError("reranker returned a non-numeric score")
            score_val = float(raw_score)
            if not math.isfinite(score_val):
                raise RerankBackendError("reranker returned a non-finite score")
            reranked.append(
                RerankedHit(
                    point_id=hit.point_id,
                    chunk_id=hit.chunk_id,
                    evidence_id=hit.evidence_id,
                    text=hit.text,
                    score=score_val,
                    fused_score=hit.score,
                    rerank_score=score_val,
                    reranked=True,
                    dense_rank=hit.dense_rank,
                    lexical_rank=hit.lexical_rank,
                    dense_score=hit.dense_score,
                    lexical_score=hit.lexical_score,
                    payload=MappingProxyType(dict(hit.payload)),
                )
            )
        reranked.sort(key=lambda h: (-h.score, h.chunk_id))
        if limit is not None:
            reranked = reranked[:limit]
        return RerankResult(
            hits=tuple(reranked),
            latency_ms=(time.perf_counter() - start) * 1000.0,
            applied=True,
        )

    def _compute_scores(self, model: Any, pairs: list[list[str]]) -> list[Any]:
        all_scores: list[Any] = []
        for offset in range(0, len(pairs), self._batch_size):
            batch = pairs[offset : offset + self._batch_size]
            raw = model.compute_score(batch, max_length=self._max_length)
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                all_scores.append(raw)
            else:
                all_scores.extend(list(raw))
        return all_scores

    def unload(self) -> None:
        with self._lock:
            model = self._model
            self._model = None
        if model is None:
            return
        del model
        gc.collect()
        try:
            import torch
        except ImportError:
            return
        try:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except RuntimeError:
            return

    def __enter__(self) -> BGEReranker:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.unload()


__all__ = [
    "BGE_RERANKER_DEFAULT_BATCH_SIZE",
    "BGE_RERANKER_DEFAULT_MAX_LENGTH",
    "BGE_RERANKER_MAX_LENGTH",
    "BGE_RERANKER_MODEL_ID",
    "BGEReranker",
    "NoOpReranker",
    "RerankBackendError",
    "RerankBackendUnavailableError",
    "RerankConfigurationError",
    "RerankError",
    "RerankResult",
    "RerankedHit",
    "Reranker",
    "RerankerFactory",
]
