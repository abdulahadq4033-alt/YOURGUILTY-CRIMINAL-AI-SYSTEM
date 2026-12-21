"""ModelRouter benchmark purity and interactive fallback tests (HAR-005)."""

from __future__ import annotations

import pytest

from yourguilty.providers import (
    FallbackEvent,
    GenerationRequest,
    GenerationResult,
    ImageRef,
    Message,
    ModelProfile,
    ModelRegistry,
    ModelRouter,
    ProviderContentFilterError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    RoutingConfig,
    StructuredCapabilities,
)


class _StubAdapter:
    def __init__(self, name: str, exc: Exception | None = None) -> None:
        self.name = name
        self.exc = exc
        self.calls = 0

    def generate(self, req: GenerationRequest) -> GenerationResult:
        self.calls += 1
        if self.exc is not None:
            raise self.exc
        return GenerationResult(
            parsed={"by": self.name},
            text="ok",
            latency_ms=10,
            provider="stub",
            model=self.name,
            structured_mode="native_schema",
        )


def _registry() -> ModelRegistry:
    return ModelRegistry(
        [
            ModelProfile(
                id="primary",
                provider="groq",
                model="m1",
                structured=StructuredCapabilities(native_schema="yes", json_mode="yes"),
                tools="yes",
                vision="no",
            ),
            ModelProfile(
                id="fallback",
                provider="groq",
                model="m2",
                structured=StructuredCapabilities(native_schema="yes", json_mode="yes"),
                tools="yes",
                vision="yes",
            ),
            ModelProfile(
                id="local_only",
                provider="local",
                model="m3",
                structured=StructuredCapabilities(native_schema="yes", json_mode="yes"),
                tools="yes",
                vision="no",
            ),
        ]
    )


def _req(**kwargs) -> GenerationRequest:
    defaults = {
        "messages": (Message(role="user", content="hello"),),
        "principal_id": "prin_judge",
        "call_tag": "test",
    }
    defaults.update(kwargs)
    return GenerationRequest(**defaults)


def test_benchmark_mode_never_falls_back() -> None:
    primary = _StubAdapter("m1", exc=ProviderTimeoutError("boom", provider="groq"))
    fallback = _StubAdapter("m2")
    router = ModelRouter(
        _registry(),
        {"primary": primary, "fallback": fallback},
        {"judge": RoutingConfig(primary_profile_id="primary", fallback_profile_ids=("fallback",))},
        mode="benchmark",
    )
    with pytest.raises(ProviderTimeoutError):
        router.generate("judge", _req())
    assert primary.calls == 1
    assert fallback.calls == 0
    assert router.fallback_events == []


def test_interactive_mode_falls_back_and_records_event() -> None:
    seen: list[FallbackEvent] = []
    primary = _StubAdapter("m1", exc=ProviderTimeoutError("slow", provider="groq"))
    fallback = _StubAdapter("m2")
    router = ModelRouter(
        _registry(),
        {"primary": primary, "fallback": fallback},
        {"judge": RoutingConfig(primary_profile_id="primary", fallback_profile_ids=("fallback",))},
        mode="interactive",
        on_fallback=seen.append,
    )
    result = router.generate("judge", _req())
    assert result.model == "m2"
    assert primary.calls == 1
    assert fallback.calls == 1
    assert len(seen) == 1
    assert seen[0].from_profile_id == "primary"
    assert seen[0].to_profile_id == "fallback"
    assert seen[0].error_type == "ProviderTimeoutError"


def test_interactive_mode_does_not_fallback_on_non_retryable_filter_error() -> None:
    primary = _StubAdapter("m1", exc=ProviderContentFilterError("blocked", provider="groq"))
    fallback = _StubAdapter("m2")
    router = ModelRouter(
        _registry(),
        {"primary": primary, "fallback": fallback},
        {"judge": RoutingConfig(primary_profile_id="primary", fallback_profile_ids=("fallback",))},
        mode="interactive",
    )
    with pytest.raises(ProviderContentFilterError):
        router.generate("judge", _req())
    assert fallback.calls == 0


def test_capability_and_local_only_filtering() -> None:
    primary = _StubAdapter("m1")
    fallback = _StubAdapter("m2")
    local = _StubAdapter("m3")
    router = ModelRouter(
        _registry(),
        {"primary": primary, "fallback": fallback, "local_only": local},
        {
            "vision_task": RoutingConfig(
                primary_profile_id="primary",
                fallback_profile_ids=("fallback",),
            ),
            "private_task": RoutingConfig(
                primary_profile_id="primary",
                fallback_profile_ids=("local_only",),
            ),
        },
        mode="interactive",
    )
    # Image request skips non-vision primary and routes directly to multimodal fallback.
    res = router.generate("vision_task", _req(images=(ImageRef(uri="data:image/png;base64,AA=="),)))
    assert res.model == "m2"
    assert primary.calls == 0

    # local_only skips external profiles and selects local_only.
    res_local = router.generate("private_task", _req(local_only=True))
    assert res_local.model == "m3"

    # Benchmark mode with local_only and external-only primary fails closed.
    bench = ModelRouter(
        _registry(),
        {"primary": primary},
        {"private_task": RoutingConfig(primary_profile_id="primary")},
        mode="benchmark",
    )
    with pytest.raises(ProviderUnavailableError):
        bench.generate("private_task", _req(local_only=True))
