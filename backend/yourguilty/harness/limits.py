"""Turn execution limits, wall-clock timeouts, and orchestrator error mapping (HAR-011)."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel, ConfigDict

from yourguilty.harness.guardrails import GuardrailViolationError
from yourguilty.harness.policy import ExecutionLimits
from yourguilty.harness.structured import StructuredOutputError
from yourguilty.harness.tools import ToolAuthorizationError, ToolBudgetExceededError
from yourguilty.providers.interface import (
    ProviderContentFilterError,
    ProviderError,
    ProviderRateLimitError,
    ProviderSchemaError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    Usage,
)

OrchestratorSignal = Literal["retry", "pass", "escalate"]


class HarnessLimitExceededError(RuntimeError):
    """Raised when a turn exceeds token, attempt, retrieval, or wall-time budgets."""

    def __init__(self, limit_name: str, detail: str) -> None:
        self.limit_name = limit_name
        super().__init__(f"Execution limit '{limit_name}' exceeded: {detail}")


class ErrorDisposition(BaseModel):
    """Mapping from a harness/provider exception to an orchestrator control signal."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error_type: str
    signal: OrchestratorSignal
    reason: str
    retryable: bool


class TurnBudgetTracker:
    """Tracks per-turn attempts, tokens, retrieval rounds, and elapsed wall time."""

    def __init__(
        self,
        limits: ExecutionLimits,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limits = limits
        self._clock = clock
        self._started_at = clock()
        self.attempts = 0
        self.retrieval_rounds = 0
        self.tokens_in = 0
        self.tokens_out = 0

    @property
    def elapsed_seconds(self) -> float:
        return max(self._clock() - self._started_at, 0.0)

    def check_timeout(self) -> None:
        elapsed = self.elapsed_seconds
        if elapsed > self._limits.timeout_seconds:
            raise HarnessLimitExceededError(
                "timeout_seconds",
                f"elapsed {elapsed:.2f}s > limit {self._limits.timeout_seconds:.2f}s",
            )

    def consume_attempt(self) -> int:
        self.check_timeout()
        if self.attempts >= self._limits.max_attempts:
            raise HarnessLimitExceededError(
                "max_attempts",
                f"attempt count reached limit {self._limits.max_attempts}",
            )
        self.attempts += 1
        return self.attempts

    def consume_retrieval_round(self) -> int:
        self.check_timeout()
        if self.retrieval_rounds >= self._limits.max_retrieval_rounds:
            raise HarnessLimitExceededError(
                "max_retrieval_rounds",
                f"retrieval rounds reached limit {self._limits.max_retrieval_rounds}",
            )
        self.retrieval_rounds += 1
        return self.retrieval_rounds

    def record_usage(self, usage: Usage) -> None:
        self.tokens_in += usage.tokens_in
        self.tokens_out += usage.tokens_out
        if self.tokens_in > self._limits.max_input_tokens:
            raise HarnessLimitExceededError(
                "max_input_tokens",
                f"input tokens {self.tokens_in} > limit {self._limits.max_input_tokens}",
            )
        if self.tokens_out > self._limits.max_output_tokens:
            raise HarnessLimitExceededError(
                "max_output_tokens",
                f"output tokens {self.tokens_out} > limit {self._limits.max_output_tokens}",
            )

    def snapshot(self) -> dict[str, int | float]:
        return {
            "attempts": self.attempts,
            "retrieval_rounds": self.retrieval_rounds,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "elapsed_seconds": round(self.elapsed_seconds, 4),
        }


def map_error_to_signal(exc: Exception) -> ErrorDisposition:
    """Map harness and provider exceptions to deterministic orchestrator signals."""
    err_type = type(exc).__name__
    msg = str(exc)[:300]

    if isinstance(exc, (ProviderTimeoutError, ProviderRateLimitError, ProviderUnavailableError)):
        return ErrorDisposition(error_type=err_type, signal="retry", reason=msg, retryable=True)
    if isinstance(
        exc,
        (
            ProviderSchemaError,
            StructuredOutputError,
            HarnessLimitExceededError,
            ToolBudgetExceededError,
            ProviderContentFilterError,
        ),
    ):
        return ErrorDisposition(error_type=err_type, signal="pass", reason=msg, retryable=False)
    if isinstance(exc, (GuardrailViolationError, ToolAuthorizationError)):
        return ErrorDisposition(
            error_type=err_type,
            signal="escalate",
            reason=msg,
            retryable=False,
        )
    if isinstance(exc, ProviderError):
        return ErrorDisposition(
            error_type=err_type,
            signal="retry" if exc.retryable else "pass",
            reason=msg,
            retryable=exc.retryable,
        )
    return ErrorDisposition(error_type=err_type, signal="escalate", reason=msg, retryable=False)


__all__ = [
    "ErrorDisposition",
    "HarnessLimitExceededError",
    "OrchestratorSignal",
    "TurnBudgetTracker",
    "map_error_to_signal",
]
