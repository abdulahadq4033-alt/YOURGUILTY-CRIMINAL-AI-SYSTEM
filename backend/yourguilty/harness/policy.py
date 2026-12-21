"""AgentPolicy, ExecutionLimits, and validated policy registry loader (HAR-001).

Policies live as versioned JSON/YAML files under ``config/policies/``.
This module holds schemas and loaders only — it never makes provider calls
or decides authorization (``PermissionService`` remains authoritative).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from yourguilty.domain.enums import ActionType, Phase, Role

POLICY_SCHEMA_VERSION = "1.0"


class PolicyValidationError(ValueError):
    """Raised when a policy file or registry fails schema or invariant validation."""


class ExecutionLimits(BaseModel):
    """Per-turn execution budgets enforced by the shared agent harness."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_attempts: int = Field(default=2, ge=1, le=5)
    max_retrieval_rounds: int = Field(default=3, ge=0, le=10)
    max_tool_calls: int = Field(default=6, ge=0, le=30)
    max_input_tokens: int = Field(default=16_000, ge=128, le=200_000)
    max_output_tokens: int = Field(default=2_048, ge=64, le=32_000)
    timeout_seconds: float = Field(default=30.0, gt=0.0, le=300.0)


class MemoryAccessPolicy(BaseModel):
    """Scoped memory boundary (cross-principal reads are structurally forbidden)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    namespace: str = Field(default="private", min_length=1, max_length=64)
    can_read_own: bool = True
    can_write_own: bool = True
    can_read_other_principals: Literal[False] = False


class AgentPolicy(BaseModel):
    """Declarative policy binding a role to prompts, tools, actions, and budgets."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    schema_version: str = Field(default=POLICY_SCHEMA_VERSION, min_length=1, max_length=32)
    policy_id: str = Field(min_length=1, max_length=64)
    version: str = Field(min_length=1, max_length=32)
    role: Role
    prompt_template_id: str = Field(min_length=1, max_length=128)
    model_profile: str = Field(min_length=1, max_length=64)
    allowed_actions: tuple[ActionType, ...] = ()
    allowed_phases: tuple[Phase, ...] = ()
    allowed_tools: tuple[str, ...] = ()
    local_only: bool = False
    limits: ExecutionLimits = Field(default_factory=ExecutionLimits)
    memory: MemoryAccessPolicy = Field(default_factory=MemoryAccessPolicy)
    description: str = Field(default="", max_length=1000)


class PolicyRegistry:
    """Immutable lookup registry over validated ``AgentPolicy`` entries."""

    def __init__(self, policies: Iterable[AgentPolicy]) -> None:
        by_id: dict[str, AgentPolicy] = {}
        for policy in policies:
            if policy.policy_id in by_id:
                raise PolicyValidationError(
                    f"Duplicate policy_id '{policy.policy_id}' in policy registry"
                )
            by_id[policy.policy_id] = policy
        self._by_id: Mapping[str, AgentPolicy] = dict(by_id)

    def get(self, policy_id: str) -> AgentPolicy | None:
        """Return policy by ID or ``None`` if absent."""
        return self._by_id.get(policy_id)

    def require(self, policy_id: str) -> AgentPolicy:
        """Return policy by ID or raise ``KeyError`` if absent."""
        if policy_id not in self._by_id:
            raise KeyError(f"Unknown policy_id: {policy_id!r}")
        return self._by_id[policy_id]

    def for_role(self, role: Role) -> tuple[AgentPolicy, ...]:
        """Return all policies registered for *role* ordered by ``policy_id``."""
        return tuple(
            policy
            for _, policy in sorted(self._by_id.items())
            if policy.role is role
        )

    def all(self) -> tuple[AgentPolicy, ...]:
        """Return all registered policies ordered by ``policy_id``."""
        return tuple(policy for _, policy in sorted(self._by_id.items()))

    def __len__(self) -> int:
        return len(self._by_id)


def _format_validation_error(source: str, exc: ValidationError) -> str:
    details = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ())) or "<root>"
        details.append(f"{loc}: {err.get('msg', 'invalid value')}")
    return f"Invalid policy '{source}': " + "; ".join(details)


def _parse_policy_payload(raw: str, suffix: str, source: str) -> object:
    lowered = suffix.lower()
    if lowered == ".json":
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise PolicyValidationError(
                f"Malformed JSON in policy '{source}' at line {exc.lineno}: {exc.msg}"
            ) from exc
    if lowered in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore[import-untyped]
        except ImportError as exc:
            raise PolicyValidationError(
                f"YAML policy '{source}' requires PyYAML; use JSON or install PyYAML."
            ) from exc
        try:
            return yaml.safe_load(raw)
        except Exception as exc:
            raise PolicyValidationError(f"Malformed YAML in policy '{source}': {exc}") from exc
    raise PolicyValidationError(
        f"Unsupported policy file extension '{suffix}' for '{source}' (expected .json/.yaml/.yml)"
    )


def load_policy_file(path: Path) -> AgentPolicy:
    """Load and validate a single JSON or YAML ``AgentPolicy`` file."""
    if not path.is_file():
        raise PolicyValidationError(f"Policy file does not exist: {path}")
    raw = path.read_text(encoding="utf-8")
    payload = _parse_policy_payload(raw, path.suffix, str(path))
    if not isinstance(payload, dict):
        raise PolicyValidationError(
            f"Invalid policy '{path}': expected a JSON/YAML object at root"
        )
    try:
        return AgentPolicy.model_validate(payload)
    except ValidationError as exc:
        raise PolicyValidationError(_format_validation_error(str(path), exc)) from exc


def load_policy_directory(directory: Path) -> PolicyRegistry:
    """Load and validate all ``*.json`` / ``*.yaml`` / ``*.yml`` policies in *directory*."""
    if not directory.is_dir():
        raise PolicyValidationError(f"Policy directory does not exist: {directory}")
    files = sorted(
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in {".json", ".yaml", ".yml"}
    )
    if not files:
        raise PolicyValidationError(f"No policy files found in directory: {directory}")
    policies = [load_policy_file(path) for path in files]
    return PolicyRegistry(policies)


__all__ = [
    "POLICY_SCHEMA_VERSION",
    "AgentPolicy",
    "ExecutionLimits",
    "MemoryAccessPolicy",
    "PolicyRegistry",
    "PolicyValidationError",
    "load_policy_directory",
    "load_policy_file",
]
