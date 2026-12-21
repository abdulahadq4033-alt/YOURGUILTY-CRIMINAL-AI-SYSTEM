"""Output guardrails: unauthorized ID scanning and canary detection (HAR-010).

Pairs with ``ContextBuilder`` (INV-10 untrusted-text wrapping) to scan every
agent output before it reaches the ValidationOrchestrator:
- Detects domain identifiers (``ev_``, ``chk_``, ``clm_``, ``evt_``, ``doc_``,
  ``evv_``, ``obs_``, ``sub_``, ``rul_``) absent from the caller's authorized set.
- Invokes optional canary strings/hook to catch leaked hidden-truth or private text.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any

from pydantic import BaseModel, ConfigDict

# Domain ID prefixes that must be authorized before appearing in agent outputs.
_DOMAIN_ID_RE = re.compile(
    r"\b(?:ev|evv|doc|chk|clm|evt|obs|sub|rul)_[A-Za-z0-9][A-Za-z0-9_-]{0,127}\b"
)


class GuardrailViolation(BaseModel):
    """Single finding produced by ``OutputGuard.scan``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: str
    detail: str
    offending_value: str


class GuardrailViolationError(RuntimeError):
    """Raised when ``OutputGuard.assert_clean`` detects one or more violations."""

    def __init__(self, violations: tuple[GuardrailViolation, ...]) -> None:
        self.violations = violations
        summary = "; ".join(f"{v.kind}: {v.detail}" for v in violations)
        super().__init__(f"Output guardrail blocked response ({len(violations)}): {summary}")


def _to_text(output: Any) -> str:
    if isinstance(output, str):
        return output
    if isinstance(output, BaseModel):
        return output.model_dump_json()
    try:
        return json.dumps(output, sort_keys=True, default=str)
    except TypeError:
        return str(output)


def extract_domain_ids(output: Any) -> frozenset[str]:
    """Return every domain-prefixed identifier referenced inside *output*."""
    return frozenset(_DOMAIN_ID_RE.findall(_to_text(output)))


CanaryHook = Callable[[str], Iterable[str]]


class OutputGuard:
    """Scans model outputs for unauthorized domain IDs and canary leaks."""

    def __init__(
        self,
        *,
        canaries: Iterable[str] = (),
        canary_hook: CanaryHook | None = None,
    ) -> None:
        self._canaries = tuple(c for c in canaries if c)
        self._canary_hook = canary_hook

    def scan(
        self,
        output: Any,
        *,
        authorized_ids: Iterable[str] = (),
        extra_canaries: Iterable[str] = (),
    ) -> tuple[GuardrailViolation, ...]:
        """Return all unauthorized-ID and canary violations found in *output*."""
        text = _to_text(output)
        allowed = set(authorized_ids)
        violations: list[GuardrailViolation] = []

        for found_id in sorted(extract_domain_ids(text)):
            if found_id not in allowed:
                violations.append(
                    GuardrailViolation(
                        kind="unauthorized_id",
                        detail=f"Referenced ID '{found_id}' is not in authorized set",
                        offending_value=found_id,
                    )
                )

        all_canaries = list(self._canaries)
        all_canaries.extend(c for c in extra_canaries if c)
        if self._canary_hook is not None:
            all_canaries.extend(c for c in self._canary_hook(text) if c)

        seen_canaries: set[str] = set()
        for canary in all_canaries:
            if canary in seen_canaries:
                continue
            seen_canaries.add(canary)
            if canary in text:
                violations.append(
                    GuardrailViolation(
                        kind="canary_leak",
                        detail="Output contained a forbidden canary token",
                        offending_value="[REDACTED_CANARY]",
                    )
                )
        return tuple(violations)

    def assert_clean(
        self,
        output: Any,
        *,
        authorized_ids: Iterable[str] = (),
        extra_canaries: Iterable[str] = (),
    ) -> None:
        """Raise ``GuardrailViolationError`` if any violation is detected."""
        violations = self.scan(
            output,
            authorized_ids=authorized_ids,
            extra_canaries=extra_canaries,
        )
        if violations:
            raise GuardrailViolationError(violations)


__all__ = [
    "CanaryHook",
    "GuardrailViolation",
    "GuardrailViolationError",
    "OutputGuard",
    "extract_domain_ids",
]
