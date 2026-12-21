"""Schema-constrained generation with Pydantic validation and bounded repair loop (HAR-006).

Depends strictly on ``StructuredGenerator`` (never on concrete providers).
Validates every response against the target Pydantic model and performs at most
``max_repairs`` targeted repair turns (default 2) before raising a typed
``StructuredOutputError``.
"""

from __future__ import annotations

import json
from typing import TypeVar

from pydantic import BaseModel, ConfigDict, ValidationError

from yourguilty.providers.interface import (
    Budget,
    GenerationRequest,
    GenerationResult,
    ImageRef,
    Message,
    ProviderSchemaError,
    SamplingParams,
    StructuredGenerator,
)

ModelT = TypeVar("ModelT", bound=BaseModel)
DEFAULT_MAX_REPAIRS = 2


class StructuredOutputError(RuntimeError):
    """Raised when output still fails Pydantic validation after bounded repairs."""

    def __init__(
        self,
        message: str,
        *,
        schema_name: str,
        attempts: int,
        errors: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.schema_name = schema_name
        self.attempts = attempts
        self.errors = errors


class StructuredGenerationOutcome[ModelT: BaseModel](BaseModel):
    """Validated structured output paired with attempt count and last result metadata."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    value: ModelT
    attempts: int
    repairs_used: int
    result: GenerationResult


def _format_validation_errors(exc: ValidationError) -> tuple[str, ...]:
    formatted: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ())) or "<root>"
        formatted.append(f"{loc}: {err.get('msg', 'invalid value')}")
    return tuple(formatted)


def _extract_candidate(result: GenerationResult) -> dict | str | None:
    if result.parsed is not None:
        return result.parsed
    if result.text is not None:
        return result.text
    return None


class StructuredOutputEngine:
    """Executes schema-constrained generation with Pydantic validation and ≤2 repairs."""

    def __init__(
        self,
        generator: StructuredGenerator,
        *,
        max_repairs: int = DEFAULT_MAX_REPAIRS,
    ) -> None:
        if max_repairs < 0 or max_repairs > 5:
            raise ValueError("max_repairs must be between 0 and 5")
        self._generator = generator
        self._max_repairs = max_repairs

    @property
    def max_repairs(self) -> int:
        return self._max_repairs

    def generate(
        self,
        *,
        response_model: type[ModelT],
        messages: tuple[Message, ...] | list[Message],
        principal_id: str,
        call_tag: str,
        images: tuple[ImageRef, ...] = (),
        params: SamplingParams | None = None,
        budget: Budget | None = None,
        local_only: bool = False,
        max_repairs: int | None = None,
    ) -> StructuredGenerationOutcome[ModelT]:
        """Generate and validate an instance of *response_model* with bounded repair."""
        allowed_repairs = self._max_repairs if max_repairs is None else max_repairs
        if allowed_repairs < 0 or allowed_repairs > 5:
            raise ValueError("max_repairs must be between 0 and 5")

        schema = response_model.model_json_schema()
        schema_name = response_model.__name__
        conversation = list(messages)
        last_errors: tuple[str, ...] = ()
        effective_params = params or SamplingParams()
        effective_budget = budget or Budget()

        for attempt in range(1, allowed_repairs + 2):
            req = GenerationRequest(
                messages=tuple(conversation),
                response_schema=schema,
                images=images,
                params=effective_params,
                budget=effective_budget,
                principal_id=principal_id,
                call_tag=f"{call_tag}:attempt_{attempt}",
                local_only=local_only,
            )
            try:
                result = self._generator.generate(req)
            except ProviderSchemaError as exc:
                last_errors = (str(exc),)
                if attempt > allowed_repairs:
                    break
                conversation.append(
                    Message(
                        role="user",
                        content=(
                            f"Your previous output could not be parsed as JSON ({exc}). "
                            f"Return ONLY a valid JSON object matching schema '{schema_name}'."
                        ),
                    )
                )
                continue

            candidate = _extract_candidate(result)
            if candidate is None:
                last_errors = ("response contained neither parsed JSON nor text",)
            else:
                try:
                    if isinstance(candidate, dict):
                        validated = response_model.model_validate(candidate)
                    else:
                        validated = response_model.model_validate_json(candidate)
                    return StructuredGenerationOutcome(
                        value=validated,
                        attempts=attempt,
                        repairs_used=attempt - 1,
                        result=result,
                    )
                except ValidationError as exc:
                    last_errors = _format_validation_errors(exc)

            if attempt > allowed_repairs:
                break

            bad_preview = (
                json.dumps(candidate, sort_keys=True)
                if isinstance(candidate, dict)
                else str(candidate or "")
            )[:1200]
            if bad_preview:
                conversation.append(Message(role="assistant", content=bad_preview))
            error_lines = "\n".join(f"- {line}" for line in last_errors)
            conversation.append(
                Message(
                    role="user",
                    content=(
                        f"Validation failed for schema '{schema_name}':\n{error_lines}\n"
                        "Fix every error and return ONLY a valid JSON object matching the schema."
                    ),
                )
            )

        raise StructuredOutputError(
            f"Failed to produce valid '{schema_name}' after {allowed_repairs + 1} attempt(s): "
            + "; ".join(last_errors),
            schema_name=schema_name,
            attempts=allowed_repairs + 1,
            errors=last_errors,
        )


__all__ = [
    "DEFAULT_MAX_REPAIRS",
    "StructuredGenerationOutcome",
    "StructuredOutputEngine",
    "StructuredOutputError",
]
