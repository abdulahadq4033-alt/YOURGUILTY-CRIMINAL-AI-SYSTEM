"""Provider-agnostic generation interface and typed error hierarchy (HAR-002).

Agent and harness modules depend exclusively on ``StructuredGenerator`` and
these models. Provider-specific code must live inside ``yourguilty.providers``.
"""

from __future__ import annotations

from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

StructuredMode = Literal["native_schema", "json_mode", "prompted"]
MessageRole = Literal["system", "user", "assistant", "tool"]


class _StrictModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Message(_StrictModel):
    """Single chat message passed to a ``StructuredGenerator``."""

    role: MessageRole
    content: str
    name: str | None = None
    tool_call_id: str | None = None


class ImageRef(_StrictModel):
    """Reference to an authorized image attachment for multimodal models."""

    uri: str = Field(min_length=1, max_length=2048)
    media_type: str = Field(default="image/png", min_length=1, max_length=64)
    sha256: str | None = Field(default=None, min_length=64, max_length=64)


class ToolSpec(_StrictModel):
    """Declarative tool definition exposed to the model."""

    name: str = Field(min_length=1, max_length=128)
    description: str = Field(default="", max_length=1000)
    parameters: dict[str, Any] = Field(default_factory=dict)


class SamplingParams(_StrictModel):
    """Provider-agnostic sampling controls."""

    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    top_p: float | None = Field(default=None, gt=0.0, le=1.0)
    max_tokens: int = Field(default=1024, ge=1, le=32_768)
    seed: int | None = None


class Budget(_StrictModel):
    """Per-call budget and timeout bounds."""

    timeout_seconds: float = Field(default=30.0, gt=0.0, le=300.0)
    max_cost_usd: float | None = Field(default=None, ge=0.0)
    max_input_tokens: int | None = Field(default=None, ge=1)


class Usage(_StrictModel):
    """Token and cost telemetry returned by a provider call."""

    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cost_est_usd: float | None = Field(default=None, ge=0.0)


class GenerationRequest(_StrictModel):
    """Normalized generation request sent to a ``StructuredGenerator``."""

    messages: tuple[Message, ...] = Field(min_length=1)
    response_schema: dict[str, Any] | None = None
    images: tuple[ImageRef, ...] = ()
    tools: tuple[ToolSpec, ...] = ()
    params: SamplingParams = Field(default_factory=SamplingParams)
    budget: Budget = Field(default_factory=Budget)
    principal_id: str = Field(min_length=1, max_length=64)
    call_tag: str = Field(min_length=1, max_length=128)
    local_only: bool = False


class GenerationResult(_StrictModel):
    """Normalized generation response returned by a ``StructuredGenerator``."""

    parsed: dict[str, Any] | None = None
    text: str | None = None
    tool_calls: tuple[dict[str, Any], ...] = ()
    usage: Usage = Field(default_factory=Usage)
    latency_ms: int = Field(ge=0)
    provider: str = Field(min_length=1, max_length=64)
    model: str = Field(min_length=1, max_length=128)
    raw_ref: str = Field(default="", max_length=256)
    structured_mode: StructuredMode = "prompted"


# --------------------------------------------------------------- typed errors


class ProviderError(RuntimeError):
    """Base error raised by model provider adapters."""

    def __init__(self, message: str, *, provider: str = "unknown", retryable: bool = False) -> None:
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable


class ProviderTimeoutError(ProviderError):
    """Raised when a provider request exceeds its timeout budget."""

    def __init__(self, message: str, *, provider: str = "unknown") -> None:
        super().__init__(message, provider=provider, retryable=True)


class ProviderRateLimitError(ProviderError):
    """Raised on HTTP 429 or token/request rate-limit exhaustion."""

    def __init__(
        self,
        message: str,
        *,
        provider: str = "unknown",
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message, provider=provider, retryable=True)
        self.retry_after_seconds = retry_after_seconds


class ProviderSchemaError(ProviderError):
    """Raised when a provider fails to satisfy the requested JSON/schema format."""

    def __init__(self, message: str, *, provider: str = "unknown") -> None:
        super().__init__(message, provider=provider, retryable=False)


class ProviderContentFilterError(ProviderError):
    """Raised when a provider refuses output due to safety/content filtering."""

    def __init__(self, message: str, *, provider: str = "unknown") -> None:
        super().__init__(message, provider=provider, retryable=False)


class ProviderUnavailableError(ProviderError):
    """Raised when a provider endpoint is unreachable, misconfigured, or returning 5xx."""

    def __init__(self, message: str, *, provider: str = "unknown") -> None:
        super().__init__(message, provider=provider, retryable=True)


@runtime_checkable
class StructuredGenerator(Protocol):
    """Protocol that all agent and harness code depends on."""

    def generate(self, req: GenerationRequest) -> GenerationResult:
        """Execute a structured or text generation request."""
        ...


__all__ = [
    "Budget",
    "GenerationRequest",
    "GenerationResult",
    "ImageRef",
    "Message",
    "MessageRole",
    "ProviderContentFilterError",
    "ProviderError",
    "ProviderRateLimitError",
    "ProviderSchemaError",
    "ProviderTimeoutError",
    "ProviderUnavailableError",
    "SamplingParams",
    "StructuredGenerator",
    "StructuredMode",
    "ToolSpec",
    "Usage",
]
