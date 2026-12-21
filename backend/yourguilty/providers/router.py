"""Model router with static benchmark mode and interactive fallback chains (HAR-005).

- ``mode="benchmark"`` strictly uses the assigned primary profile and **never**
  falls back (failures propagate directly so benchmark arms stay pure).
- ``mode="interactive"`` executes the ordered fallback chain on retryable
  provider errors or schema failures and logs every ``FallbackEvent``.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from yourguilty.providers.interface import (
    GenerationRequest,
    GenerationResult,
    ProviderError,
    ProviderRateLimitError,
    ProviderSchemaError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    StructuredGenerator,
)
from yourguilty.providers.registry import ModelProfile, ModelRegistry

RoutingMode = Literal["benchmark", "interactive"]
_FALLBACK_ERRORS = (
    ProviderTimeoutError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    ProviderSchemaError,
)


class FallbackEvent(BaseModel):
    """Audit record emitted whenever interactive routing switches profiles."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_key: str
    principal_id: str
    from_profile_id: str
    to_profile_id: str
    error_type: str
    error_message: str
    occurred_at: datetime


class RoutingConfig(BaseModel):
    """Per-task profile assignment and optional interactive fallback chain."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    primary_profile_id: str
    fallback_profile_ids: tuple[str, ...] = ()
    require_native_schema: bool = False
    require_json_mode: bool = False
    require_tools: bool = False
    require_vision: bool = False


class ModelRouter:
    """Routes ``GenerationRequest`` objects to configured ``StructuredGenerator`` adapters."""

    def __init__(
        self,
        registry: ModelRegistry,
        adapters: Mapping[str, StructuredGenerator],
        routes: Mapping[str, RoutingConfig],
        *,
        mode: RoutingMode = "interactive",
        on_fallback: Callable[[FallbackEvent], None] | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._registry = registry
        self._adapters = dict(adapters)
        self._routes = dict(routes)
        self._mode = mode
        self._on_fallback = on_fallback
        self._logger = logger or logging.getLogger(__name__)
        self.fallback_events: list[FallbackEvent] = []

    @property
    def mode(self) -> RoutingMode:
        return self._mode

    def resolve_chain(
        self,
        task_key: str,
        *,
        req: GenerationRequest | None = None,
    ) -> tuple[ModelProfile, ...]:
        """Return the ordered eligible ``ModelProfile`` chain for *task_key*."""
        if task_key not in self._routes:
            raise KeyError(f"No routing config registered for task_key={task_key!r}")
        route = self._routes[task_key]
        candidates: list[str] = [route.primary_profile_id]
        if self._mode == "interactive":
            candidates.extend(route.fallback_profile_ids)

        resolved: list[ModelProfile] = []
        seen: set[str] = set()
        need_vision = route.require_vision or bool(req and req.images)
        need_tools = route.require_tools or bool(req and req.tools)
        local_only = bool(req and req.local_only)

        for profile_id in candidates:
            if profile_id in seen:
                continue
            seen.add(profile_id)
            profile = self._registry.require(profile_id)
            if local_only and not profile.is_local:
                continue
            if not profile.supports(
                native_schema=route.require_native_schema,
                json_mode=route.require_json_mode,
                tools=need_tools,
                vision=need_vision,
            ):
                continue
            if profile_id not in self._adapters:
                continue
            resolved.append(profile)

        if not resolved:
            raise ProviderUnavailableError(
                f"No eligible adapter available for task_key={task_key!r} (mode={self._mode})",
                provider="router",
            )
        return tuple(resolved)

    def _record_fallback(
        self,
        *,
        task_key: str,
        principal_id: str,
        from_profile_id: str,
        to_profile_id: str,
        exc: Exception,
    ) -> None:
        event = FallbackEvent(
            task_key=task_key,
            principal_id=principal_id,
            from_profile_id=from_profile_id,
            to_profile_id=to_profile_id,
            error_type=type(exc).__name__,
            error_message=str(exc)[:300],
            occurred_at=datetime.now(UTC),
        )
        self.fallback_events.append(event)
        self._logger.warning(
            "model_router_fallback task=%s from=%s to=%s error=%s",
            task_key,
            from_profile_id,
            to_profile_id,
            event.error_type,
        )
        if self._on_fallback is not None:
            self._on_fallback(event)

    def generate(self, task_key: str, req: GenerationRequest) -> GenerationResult:
        """Route *req* according to *task_key* and router ``mode``."""
        chain = self.resolve_chain(task_key, req=req)
        last_exc: Exception | None = None
        for idx, profile in enumerate(chain):
            adapter = self._adapters[profile.id]
            try:
                return adapter.generate(req)
            except _FALLBACK_ERRORS as exc:
                last_exc = exc
                if self._mode == "benchmark" or idx == len(chain) - 1:
                    raise
                next_profile = chain[idx + 1]
                self._record_fallback(
                    task_key=task_key,
                    principal_id=req.principal_id,
                    from_profile_id=profile.id,
                    to_profile_id=next_profile.id,
                    exc=exc,
                )
            except ProviderError:
                raise
        assert last_exc is not None
        raise last_exc

    def route_keys(self) -> Sequence[str]:
        return tuple(sorted(self._routes.keys()))


__all__ = [
    "FallbackEvent",
    "ModelRouter",
    "RoutingConfig",
    "RoutingMode",
]
