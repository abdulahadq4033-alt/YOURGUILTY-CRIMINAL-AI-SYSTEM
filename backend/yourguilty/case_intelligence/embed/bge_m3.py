"""BGE-M3 dense embedding adapter with lazy loading and explicit unload (RAG-002).

BGE-M3 is a 1024-dimensional multilingual embedder with an 8192-token maximum
input. The optional ``FlagEmbedding`` backend is imported only when the first
embedding is requested, so importing this module and constructing the service
stay cheap; a missing dependency raises :class:`EmbeddingBackendUnavailableError`
with install instructions instead of an opaque ``ImportError``.

Only dense vectors are requested. Sparse lexical weights and ColBERT vectors are
available from the backend but are intentionally deferred until the lexical
index task needs them.

Memory note (AUD-002): on the 4 GiB development GPU the embedder and reranker
cannot co-reside. Use :meth:`unload` between stages; it drops the model and
clears the CUDA cache.

Version note: ``BGE_M3_AUDITED_REVISION`` is the Hugging Face snapshot audited on
2026-12-16. ``FlagEmbedding`` does not reliably forward a ``revision`` argument
to its loader, so weight pinning must be enforced at deployment by pre-fetching
that revision and passing the local snapshot path as ``model_id`` (with a
matching ``model_version``).
"""

from __future__ import annotations

import gc
import threading
from collections.abc import Callable, Sequence
from typing import Any

from .errors import (
    EmbeddingBackendError,
    EmbeddingBackendUnavailableError,
    EmbeddingConfigurationError,
)
from .metadata import EmbeddingIndexMetadata
from .service import EmbeddingService

BGE_M3_MODEL_ID = "BAAI/bge-m3"
BGE_M3_AUDITED_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
BGE_M3_DIMENSION = 1024
BGE_M3_MAX_LENGTH = 8192
BGE_M3_DEFAULT_MAX_LENGTH = 512
BGE_M3_DEFAULT_BATCH_SIZE = 8

ModelFactory = Callable[..., Any]


def _torch_cuda_state() -> bool | None:
    """Return CUDA availability, or ``None`` when PyTorch is not installed."""
    try:
        import torch
    except ImportError:
        return None
    return bool(torch.cuda.is_available())


def _resolve_device(device: str) -> str:
    """Resolve ``auto`` and reject an explicitly requested CUDA device that cannot work."""
    cleaned = device.strip()
    if not cleaned:
        raise EmbeddingConfigurationError("device must not be blank")
    if cleaned == "auto":
        return "cuda:0" if _torch_cuda_state() else "cpu"
    if cleaned.startswith("cuda"):
        state = _torch_cuda_state()
        if state is None:
            raise EmbeddingBackendUnavailableError(
                "CUDA device requested but PyTorch is not installed. Install the "
                "'embeddings' extra or select device='cpu'."
            )
        if not state:
            raise EmbeddingConfigurationError(
                "CUDA device requested but torch.cuda is not available"
            )
    return cleaned


def _resolve_fp16(use_fp16: bool | None, device: str) -> bool:
    """Default to fp16 on CUDA, never silently enable it on CPU."""
    if use_fp16 is None:
        return device.startswith("cuda")
    if use_fp16 and not device.startswith("cuda"):
        raise EmbeddingConfigurationError(
            "use_fp16=True requires a CUDA device; use use_fp16=False on CPU"
        )
    return use_fp16


def _default_model_factory(*, model_id: str, device: str, use_fp16: bool) -> Any:
    """Import FlagEmbedding lazily and construct the audited BGE-M3 embedder."""
    try:
        from FlagEmbedding import BGEM3FlagModel
    except ImportError as exc:
        raise EmbeddingBackendUnavailableError(
            "BGE-M3 requires the optional 'embeddings' dependencies. Install with "
            "`uv pip install -e '.[embeddings]'` or "
            "`pip install 'FlagEmbedding>=1.4.2'`."
        ) from exc
    return BGEM3FlagModel(
        model_id,
        use_fp16=use_fp16,
        devices=device,
        normalize_embeddings=True,
    )


class BGEM3EmbeddingService(EmbeddingService):
    """Dense BGE-M3 embedder implementing :class:`EmbeddingService`."""

    def __init__(
        self,
        *,
        model_id: str = BGE_M3_MODEL_ID,
        model_version: str = BGE_M3_AUDITED_REVISION,
        device: str = "auto",
        use_fp16: bool | None = None,
        batch_size: int = BGE_M3_DEFAULT_BATCH_SIZE,
        max_length: int = BGE_M3_DEFAULT_MAX_LENGTH,
        normalize: bool = True,
        model_factory: ModelFactory | None = None,
    ) -> None:
        super().__init__(batch_size=batch_size, normalize=normalize)
        if not isinstance(model_id, str) or not model_id.strip():
            raise EmbeddingConfigurationError("model_id must not be blank")
        if not isinstance(model_version, str) or not model_version.strip():
            raise EmbeddingConfigurationError("model_version must not be blank")
        if (
            not isinstance(max_length, int)
            or isinstance(max_length, bool)
            or not 1 <= max_length <= BGE_M3_MAX_LENGTH
        ):
            raise EmbeddingConfigurationError(
                f"max_length must be an integer between 1 and {BGE_M3_MAX_LENGTH}"
            )
        if not isinstance(normalize, bool):
            raise EmbeddingConfigurationError("normalize must be a boolean")
        if model_factory is not None and not callable(model_factory):
            raise EmbeddingConfigurationError("model_factory must be callable")

        self._model_id = model_id.strip()
        self._model_version = model_version.strip()
        self._device = _resolve_device(device)
        self._use_fp16 = _resolve_fp16(use_fp16, self._device)
        self._max_length = max_length
        self._model_factory = model_factory or _default_model_factory
        self._model: Any | None = None
        self._lock = threading.RLock()
        self._metadata = EmbeddingIndexMetadata(
            model_id=self._model_id,
            model_version=self._model_version,
            dimension=BGE_M3_DIMENSION,
            normalized=normalize,
            dtype="float16" if self._use_fp16 else "float32",
            max_length=self._max_length,
        )

    @property
    def metadata(self) -> EmbeddingIndexMetadata:
        """Index metadata for the BGE-M3 contract (available before loading)."""
        return self._metadata

    @property
    def model_id(self) -> str:
        """Model name or local snapshot path passed to the backend."""
        return self._model_id

    @property
    def model_version(self) -> str:
        """Audited revision or deployment snapshot identifier."""
        return self._model_version

    @property
    def device(self) -> str:
        """Resolved device string (``cpu`` or ``cuda...``)."""
        return self._device

    @property
    def use_fp16(self) -> bool:
        """Whether the backend loads half-precision weights."""
        return self._use_fp16

    @property
    def max_length(self) -> int:
        """Maximum token length passed to the tokenizer."""
        return self._max_length

    @property
    def is_loaded(self) -> bool:
        """Whether the backend model is currently resident in memory."""
        return self._model is not None

    def _ensure_model(self) -> Any:
        """Load the backend exactly once under a lock."""
        with self._lock:
            if self._model is None:
                model = self._model_factory(
                    model_id=self._model_id,
                    device=self._device,
                    use_fp16=self._use_fp16,
                )
                if model is None:
                    raise EmbeddingBackendError("BGE-M3 model factory returned None")
                self._model = model
            return self._model

    def _encode(self, texts: list[str], batch_size: int) -> Sequence[Sequence[float]]:
        """Request dense vectors only from FlagEmbedding."""
        model = self._ensure_model()
        encoded = model.encode(
            texts,
            batch_size=batch_size,
            max_length=self._max_length,
            return_dense=True,
            return_sparse=False,
            return_colbert_vecs=False,
        )
        vectors = encoded.get("dense_vecs") if isinstance(encoded, dict) else encoded
        if vectors is None:
            raise EmbeddingBackendError("BGE-M3 backend did not return dense_vecs")
        return vectors

    def unload(self) -> None:
        """Drop the model and release CUDA cache for the next sequential stage."""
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
            # A broken or uninitialised CUDA context must not mask the unload.
            return

    def __enter__(self) -> BGEM3EmbeddingService:
        """Allow deterministic cleanup through a ``with`` block."""
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Unload the model when leaving the context."""
        self.unload()


__all__ = [
    "BGE_M3_AUDITED_REVISION",
    "BGE_M3_DEFAULT_BATCH_SIZE",
    "BGE_M3_DEFAULT_MAX_LENGTH",
    "BGE_M3_DIMENSION",
    "BGE_M3_MAX_LENGTH",
    "BGE_M3_MODEL_ID",
    "BGEM3EmbeddingService",
    "ModelFactory",
]
