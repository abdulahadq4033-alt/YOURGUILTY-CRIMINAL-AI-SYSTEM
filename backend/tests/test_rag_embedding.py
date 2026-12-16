"""Contract tests for the RAG-002 embedding service and index metadata."""

from __future__ import annotations

import hashlib
import math
import sys
from collections.abc import Sequence
from typing import Any

import pytest
from pydantic import ValidationError

from yourguilty.case_intelligence.embed import (
    BGE_M3_AUDITED_REVISION,
    BGE_M3_DIMENSION,
    BGEM3EmbeddingService,
    EmbeddingBackendError,
    EmbeddingBackendUnavailableError,
    EmbeddingConfigurationError,
    EmbeddingDimensionMismatchError,
    EmbeddingIndexMetadata,
    EmbeddingInputError,
    EmbeddingMetadataMismatchError,
)
from yourguilty.case_intelligence.embed import bge_m3 as bge_module


class _FakeBGEM3Model:
    """Deterministic stand-in for ``BGEM3FlagModel`` with a recorded call log."""

    def __init__(self, *, dimension: int = BGE_M3_DIMENSION) -> None:
        self.dimension = dimension
        self.calls: list[dict[str, Any]] = []
        self.vectors: list[list[float]] | None = None

    def encode(
        self,
        texts: Sequence[str],
        *,
        batch_size: int,
        max_length: int,
        return_dense: bool = True,
        return_sparse: bool = False,
        return_colbert_vecs: bool = False,
    ) -> dict[str, Any]:
        """Record the request and return deterministic 1024-d dense vectors."""
        self.calls.append(
            {
                "texts": list(texts),
                "batch_size": batch_size,
                "max_length": max_length,
                "return_dense": return_dense,
                "return_sparse": return_sparse,
                "return_colbert_vecs": return_colbert_vecs,
            }
        )
        if self.vectors is not None:
            return {"dense_vecs": self.vectors}
        return {"dense_vecs": [self._vector(text) for text in texts]}

    def _vector(self, text: str) -> list[float]:
        """Derive a stable non-constant vector from the text digest."""
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vector = [1.0] * self.dimension
        vector[0] = float(digest[0] + 1)
        vector[1] = float(digest[1] + 1)
        return vector


class _FakeFactory:
    """Callable model factory that records constructor arguments."""

    def __init__(self, model: _FakeBGEM3Model) -> None:
        self.model = model
        self.calls: list[dict[str, Any]] = []

    def __call__(self, *, model_id: str, device: str, use_fp16: bool) -> _FakeBGEM3Model:
        self.calls.append({"model_id": model_id, "device": device, "use_fp16": use_fp16})
        return self.model


def _service(
    **overrides: Any,
) -> tuple[BGEM3EmbeddingService, _FakeBGEM3Model, _FakeFactory]:
    """Build a CPU service with an injected fake backend."""
    model = _FakeBGEM3Model()
    factory = _FakeFactory(model)
    service = BGEM3EmbeddingService(
        device="cpu",
        use_fp16=False,
        model_factory=factory,
        **overrides,
    )
    return service, model, factory


def _norm(vector: Sequence[float]) -> float:
    """Compute the L2 norm of a vector."""
    return math.sqrt(math.fsum(component * component for component in vector))


def test_embed_is_deterministic_ordered_and_unit_normalized() -> None:
    """The same texts produce identical, ordered, unit-length vectors."""
    service, model, _ = _service()
    first = service.embed(["alpha", "beta", "gamma"])
    second = service.embed(["alpha", "beta", "gamma"])

    assert first == second
    assert len(first) == 3
    assert all(len(vector) == BGE_M3_DIMENSION for vector in first)
    assert first[0] != first[1]
    assert all(math.isclose(_norm(vector), 1.0, rel_tol=1e-12) for vector in first)
    assert model.calls[0]["texts"] == ["alpha", "beta", "gamma"]
    assert model.calls[0]["max_length"] == 512
    assert model.calls[0]["return_dense"] is True
    assert model.calls[0]["return_sparse"] is False
    assert model.calls[0]["return_colbert_vecs"] is False


def test_embed_query_matches_single_document_embedding() -> None:
    """A query and a one-item document batch use the same path."""
    service, _, _ = _service()
    assert service.embed_query("alpha") == service.embed(["alpha"])[0]


def test_batch_size_override_is_forwarded_and_validated() -> None:
    """A per-call batch size reaches the backend and zero is rejected."""
    service, model, _ = _service(batch_size=8)
    service.embed(["a", "b"], batch_size=2)
    assert model.calls[-1]["batch_size"] == 2

    with pytest.raises(EmbeddingInputError, match="positive integer"):
        service.embed(["a"], batch_size=0)


def test_dimension_mismatch_reports_expected_and_actual() -> None:
    """A backend with a different width cannot pass silently."""
    service, model, _ = _service()
    model.vectors = [[0.1, 0.2]]

    with pytest.raises(EmbeddingDimensionMismatchError) as excinfo:
        service.embed(["alpha"])

    assert excinfo.value.expected == BGE_M3_DIMENSION
    assert excinfo.value.actual == 2


def test_backend_count_values_and_non_numeric_output_are_validated() -> None:
    """Malformed backend output fails loudly instead of entering an index."""
    service, model, _ = _service()

    model.vectors = [[1.0] * BGE_M3_DIMENSION]
    with pytest.raises(EmbeddingBackendError, match="1 vectors for 2 texts"):
        service.embed(["a", "b"])

    model.vectors = [[0.0] * BGE_M3_DIMENSION]
    with pytest.raises(EmbeddingBackendError, match="zero norm"):
        service.embed(["a"])

    model.vectors = [[float("nan")] * BGE_M3_DIMENSION]
    with pytest.raises(EmbeddingBackendError, match="non-finite"):
        service.embed(["a"])

    model.vectors = [["not-a-number"] * BGE_M3_DIMENSION]
    with pytest.raises(EmbeddingBackendError, match="not numeric"):
        service.embed(["a"])


def test_blank_and_non_string_inputs_are_rejected_without_loading() -> None:
    """A bare string, non-string item or blank text never reaches the backend."""
    service, model, _ = _service()

    with pytest.raises(EmbeddingInputError, match="single string"):
        service.embed("alpha")  # type: ignore[arg-type]
    with pytest.raises(EmbeddingInputError, match="must be a string"):
        service.embed([1])  # type: ignore[list-item]
    with pytest.raises(EmbeddingInputError, match="must not be blank"):
        service.embed(["   "])
    assert model.calls == []


def test_empty_sequence_returns_empty_without_loading() -> None:
    """An empty batch is a no-op and does not load the model."""
    service, model, factory = _service()
    assert service.embed([]) == []
    assert factory.calls == []
    assert model.calls == []


def test_metadata_records_model_version_dimension_and_dtype() -> None:
    """Index metadata is available before loading and survives JSON."""
    service, _, _ = _service(max_length=1024)
    meta = service.metadata

    assert meta.model_id == "BAAI/bge-m3"
    assert meta.model_version == BGE_M3_AUDITED_REVISION
    assert meta.dimension == BGE_M3_DIMENSION
    assert meta.normalized is True
    assert meta.dtype == "float32"
    assert meta.max_length == 1024
    assert meta.schema_version == "1.0"

    payload = meta.model_dump(mode="json")
    assert EmbeddingIndexMetadata.model_validate(payload) == meta


def test_metadata_compatibility_guards_dimension_model_version_and_normalization() -> None:
    """An index cannot be shared across vector spaces or embedder versions."""
    meta = _service()[0].metadata
    meta.require_compatible(meta.model_copy())

    with pytest.raises(EmbeddingDimensionMismatchError):
        meta.require_compatible(meta.model_copy(update={"dimension": 768}))
    with pytest.raises(EmbeddingMetadataMismatchError, match="model mismatch"):
        meta.require_compatible(meta.model_copy(update={"model_id": "other/model"}))
    with pytest.raises(EmbeddingMetadataMismatchError, match="version mismatch"):
        meta.require_compatible(meta.model_copy(update={"model_version": "other"}))
    with pytest.raises(EmbeddingMetadataMismatchError, match="normalization"):
        meta.require_compatible(meta.model_copy(update={"normalized": False}))
    with pytest.raises(EmbeddingMetadataMismatchError, match="schema"):
        meta.require_compatible(meta.model_copy(update={"schema_version": "2.0"}))


def test_metadata_rejects_blank_identifiers() -> None:
    """Blank model identifiers are invalid metadata, not a usable index record."""
    with pytest.raises(ValidationError):
        EmbeddingIndexMetadata(
            model_id="   ",
            model_version="rev",
            dimension=BGE_M3_DIMENSION,
            normalized=True,
            dtype="float32",
            max_length=512,
        )


def test_configuration_is_validated() -> None:
    """Invalid device, precision, length and identifier combinations fail early."""
    model = _FakeBGEM3Model()
    factory = _FakeFactory(model)

    with pytest.raises(EmbeddingConfigurationError, match="fp16"):
        BGEM3EmbeddingService(device="cpu", use_fp16=True, model_factory=factory)
    with pytest.raises(EmbeddingConfigurationError, match="max_length"):
        BGEM3EmbeddingService(max_length=0, model_factory=factory)
    with pytest.raises(EmbeddingConfigurationError, match="max_length"):
        BGEM3EmbeddingService(max_length=8193, model_factory=factory)
    with pytest.raises(EmbeddingConfigurationError, match="batch_size"):
        BGEM3EmbeddingService(batch_size=0, model_factory=factory)
    with pytest.raises(EmbeddingConfigurationError, match="model_id"):
        BGEM3EmbeddingService(model_id="  ", model_factory=factory)
    with pytest.raises(EmbeddingConfigurationError, match="model_version"):
        BGEM3EmbeddingService(model_version="  ", model_factory=factory)


def test_explicit_cuda_requires_working_torch(monkeypatch: pytest.MonkeyPatch) -> None:
    """An explicit CUDA request fails clearly when PyTorch or CUDA is absent."""
    factory = _FakeFactory(_FakeBGEM3Model())

    monkeypatch.setattr(bge_module, "_torch_cuda_state", lambda: None)
    with pytest.raises(EmbeddingBackendUnavailableError, match="PyTorch"):
        BGEM3EmbeddingService(device="cuda:0", model_factory=factory)

    monkeypatch.setattr(bge_module, "_torch_cuda_state", lambda: False)
    with pytest.raises(EmbeddingConfigurationError, match="torch.cuda"):
        BGEM3EmbeddingService(device="cuda:0", model_factory=factory)


def test_auto_device_selects_cuda_and_fp16_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``auto`` resolves to CUDA with half precision on a working GPU."""
    model = _FakeBGEM3Model()
    factory = _FakeFactory(model)
    monkeypatch.setattr(bge_module, "_torch_cuda_state", lambda: True)

    service = BGEM3EmbeddingService(model_factory=factory)
    assert service.device == "cuda:0"
    assert service.use_fp16 is True
    assert service.metadata.dtype == "float16"

    service.embed(["alpha"])
    assert factory.calls[0]["device"] == "cuda:0"
    assert factory.calls[0]["use_fp16"] is True


@pytest.mark.parametrize("state", [None, False])
def test_auto_device_falls_back_to_cpu(
    monkeypatch: pytest.MonkeyPatch,
    state: bool | None,
) -> None:
    """``auto`` resolves to CPU when PyTorch or CUDA is unavailable."""
    monkeypatch.setattr(bge_module, "_torch_cuda_state", lambda: state)
    service = BGEM3EmbeddingService(model_factory=_FakeFactory(_FakeBGEM3Model()))

    assert service.device == "cpu"
    assert service.use_fp16 is False
    assert service.metadata.dtype == "float32"


def test_missing_flagembedding_raises_actionable_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real default factory explains how to install the optional backend."""
    monkeypatch.setitem(sys.modules, "FlagEmbedding", None)

    with pytest.raises(EmbeddingBackendUnavailableError, match="FlagEmbedding"):
        bge_module._default_model_factory(
            model_id="BAAI/bge-m3",
            device="cpu",
            use_fp16=False,
        )


def test_lazy_loading_unload_and_reload() -> None:
    """The backend loads on first use and can be dropped between stages."""
    service, model, factory = _service()
    assert service.is_loaded is False
    assert factory.calls == []
    assert service.metadata.dimension == BGE_M3_DIMENSION

    service.embed(["alpha"])
    assert service.is_loaded is True
    assert len(factory.calls) == 1

    service.unload()
    assert service.is_loaded is False

    service.embed(["alpha"])
    assert service.is_loaded is True
    assert len(factory.calls) == 2
    assert model.calls[-1]["texts"] == ["alpha"]


def test_context_manager_unloads_on_exit() -> None:
    """A ``with`` block releases the model for the next sequential stage."""
    model = _FakeBGEM3Model()
    factory = _FakeFactory(model)
    with BGEM3EmbeddingService(
        device="cpu",
        use_fp16=False,
        model_factory=factory,
    ) as service:
        service.embed(["alpha"])
        assert service.is_loaded is True
    assert service.is_loaded is False


def test_custom_model_factory_arguments_and_snapshot_metadata_are_recorded() -> None:
    """A local snapshot path and version flow into the factory and metadata."""
    factory = _FakeFactory(_FakeBGEM3Model())
    service = BGEM3EmbeddingService(
        model_id="local/bge-m3-snapshot",
        model_version="snapshot-2026-12",
        device="cpu",
        use_fp16=False,
        model_factory=factory,
    )
    service.embed(["alpha"])

    assert factory.calls == [
        {"model_id": "local/bge-m3-snapshot", "device": "cpu", "use_fp16": False}
    ]
    assert service.metadata.model_id == "local/bge-m3-snapshot"
    assert service.metadata.model_version == "snapshot-2026-12"
