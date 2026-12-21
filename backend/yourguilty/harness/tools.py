"""Permission-scoped ToolRegistry with per-turn budget enforcement (HAR-009).

Every tool declares its allowed roles, result kind (``"read"`` or ``"proposal"``
— tools never mutate trial state directly), and optional per-tool call cap.
Each invocation verifies:
1. Tool is registered.
2. Tool name is in ``policy.allowed_tools``.
3. ``policy.role`` is permitted by the tool spec.
4. Per-turn total ``policy.limits.max_tool_calls`` and per-tool call budget.
5. Optional server-side ``authorizer`` check (e.g. ``PermissionService``).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from yourguilty.domain.enums import Role
from yourguilty.harness.policy import AgentPolicy
from yourguilty.providers.interface import ToolSpec

ToolResultKind = Literal["read", "proposal"]


class ToolAuthorizationError(PermissionError):
    """Raised when a tool call violates policy allow-list, role, or server authorization."""


class ToolBudgetExceededError(RuntimeError):
    """Raised when a turn exceeds either the per-tool or total tool-call budget."""


class ToolResult(BaseModel):
    """Normalized tool output (strictly an authorized read or a proposal)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tool_name: str
    kind: ToolResultKind
    data: dict[str, Any] = Field(default_factory=dict)


class ToolCallContext(BaseModel):
    """Server-supplied context bound to every tool invocation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    trial_id: str
    principal_id: str
    policy: AgentPolicy


ToolHandler = Callable[[ToolCallContext, dict[str, Any]], dict[str, Any]]
ToolAuthorizer = Callable[[ToolCallContext, dict[str, Any]], bool]


class RegisteredTool:
    """Declarative tool metadata paired with its handler and optional authorizer."""

    def __init__(
        self,
        *,
        spec: ToolSpec,
        handler: ToolHandler,
        result_kind: ToolResultKind = "read",
        allowed_roles: frozenset[Role] | None = None,
        max_calls_per_turn: int | None = None,
        authorizer: ToolAuthorizer | None = None,
    ) -> None:
        if max_calls_per_turn is not None and max_calls_per_turn < 1:
            raise ValueError("max_calls_per_turn must be >= 1")
        self.spec = spec
        self.handler = handler
        self.result_kind = result_kind
        self.allowed_roles = allowed_roles
        self.max_calls_per_turn = max_calls_per_turn
        self.authorizer = authorizer


class ToolBudgetTracker:
    """Tracks per-turn total and per-tool invocation counts."""

    def __init__(self, max_total_calls: int) -> None:
        if max_total_calls < 0:
            raise ValueError("max_total_calls must be >= 0")
        self._max_total = max_total_calls
        self._total = 0
        self._by_tool: dict[str, int] = {}

    @property
    def total_calls(self) -> int:
        return self._total

    def calls_for(self, tool_name: str) -> int:
        return self._by_tool.get(tool_name, 0)

    def check_and_increment(self, tool_name: str, per_tool_cap: int | None) -> None:
        if self._total >= self._max_total:
            raise ToolBudgetExceededError(
                f"Turn tool-call budget exceeded ({self._max_total})"
            )
        used = self._by_tool.get(tool_name, 0)
        if per_tool_cap is not None and used >= per_tool_cap:
            raise ToolBudgetExceededError(
                f"Per-tool budget exceeded for '{tool_name}' ({per_tool_cap})"
            )
        self._total += 1
        self._by_tool[tool_name] = used + 1


class ToolRegistry:
    """Registry enforcing policy scoping, server-side authorization, and budgets."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(self, tool: RegisteredTool) -> None:
        """Register a tool by its ``spec.name`` (rejects duplicates)."""
        if tool.spec.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.spec.name!r}")
        self._tools[tool.spec.name] = tool

    def specs_for_policy(self, policy: AgentPolicy) -> tuple[ToolSpec, ...]:
        """Return ``ToolSpec`` entries authorized for *policy*."""
        allowed = set(policy.allowed_tools)
        specs: list[ToolSpec] = []
        for name in sorted(allowed):
            tool = self._tools.get(name)
            if tool is None:
                continue
            if tool.allowed_roles is not None and policy.role not in tool.allowed_roles:
                continue
            specs.append(tool.spec)
        return tuple(specs)

    def invoke(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        *,
        ctx: ToolCallContext,
        budget: ToolBudgetTracker,
    ) -> ToolResult:
        """Authorize and execute one tool call within *budget*."""
        tool = self._tools.get(tool_name)
        if tool is None:
            raise ToolAuthorizationError(f"Unknown tool: {tool_name!r}")
        if tool_name not in ctx.policy.allowed_tools:
            raise ToolAuthorizationError(
                f"Tool '{tool_name}' is not allowed by policy '{ctx.policy.policy_id}'"
            )
        if tool.allowed_roles is not None and ctx.policy.role not in tool.allowed_roles:
            raise ToolAuthorizationError(
                f"Role '{ctx.policy.role.value}' cannot invoke tool '{tool_name}'"
            )
        if tool.authorizer is not None and not tool.authorizer(ctx, arguments):
            raise ToolAuthorizationError(
                f"Server authorizer denied tool '{tool_name}' for '{ctx.principal_id}'"
            )

        budget.check_and_increment(tool_name, tool.max_calls_per_turn)
        output = tool.handler(ctx, dict(arguments))
        return ToolResult(tool_name=tool_name, kind=tool.result_kind, data=dict(output))


__all__ = [
    "RegisteredTool",
    "ToolAuthorizationError",
    "ToolAuthorizer",
    "ToolBudgetExceededError",
    "ToolBudgetTracker",
    "ToolCallContext",
    "ToolHandler",
    "ToolRegistry",
    "ToolResult",
    "ToolResultKind",
]
