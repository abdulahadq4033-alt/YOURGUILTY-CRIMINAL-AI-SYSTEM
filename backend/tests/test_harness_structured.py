"""StructuredOutputEngine bounded repair and error tests (HAR-006)."""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ConfigDict, Field

from yourguilty.harness import StructuredOutputEngine, StructuredOutputError
from yourguilty.providers import (
    GenerationRequest,
    GenerationResult,
    Message,
    ProviderSchemaError,
)


class _ClaimDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str = Field(min_length=3)
    confidence: float = Field(ge=0.0, le=1.0)


class _ScriptedGenerator:
    def __init__(self, responses: list[GenerationResult | Exception]) -> None:
        self._responses = list(responses)
        self.requests: list[GenerationRequest] = []

    def generate(self, req: GenerationRequest) -> GenerationResult:
        self.requests.append(req)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _res(parsed: dict | None = None, text: str | None = None) -> GenerationResult:
    return GenerationResult(
        parsed=parsed,
        text=text,
        latency_ms=5,
        provider="fake",
        model="fake-1",
        structured_mode="native_schema",
    )


def test_valid_first_attempt_uses_zero_repairs() -> None:
    gen = _ScriptedGenerator([_res(parsed={"claim": "Key missing", "confidence": 0.9})])
    engine = StructuredOutputEngine(gen)
    outcome = engine.generate(
        response_model=_ClaimDraft,
        messages=(Message(role="user", content="Draft claim."),),
        principal_id="prin_pros",
        call_tag="draft",
    )
    assert outcome.value.claim == "Key missing"
    assert outcome.attempts == 1
    assert outcome.repairs_used == 0


def test_repairs_validation_and_schema_errors_within_limit() -> None:
    gen = _ScriptedGenerator(
        [
            ProviderSchemaError("invalid json", provider="fake"),
            _res(parsed={"claim": "x", "confidence": 1.8}),  # fails min_length + le=1.0
            _res(parsed={"claim": "Gate opened at 21:27", "confidence": 0.85}),
        ]
    )
    engine = StructuredOutputEngine(gen, max_repairs=2)
    outcome = engine.generate(
        response_model=_ClaimDraft,
        messages=(Message(role="user", content="Draft claim."),),
        principal_id="prin_pros",
        call_tag="draft",
    )
    assert outcome.attempts == 3
    assert outcome.repairs_used == 2
    assert outcome.value.confidence == pytest.approx(0.85)
    # Repair prompt includes exact Pydantic field names.
    assert "confidence" in gen.requests[2].messages[-1].content


def test_exhausted_repairs_raises_typed_error() -> None:
    gen = _ScriptedGenerator(
        [
            _res(parsed={"claim": "ok claim", "confidence": 2.0}),
            _res(parsed={"claim": "ok claim", "confidence": 3.0}),
            _res(parsed={"claim": "ok claim", "confidence": 4.0}),
        ]
    )
    engine = StructuredOutputEngine(gen, max_repairs=2)
    with pytest.raises(StructuredOutputError) as exc_info:
        engine.generate(
            response_model=_ClaimDraft,
            messages=(Message(role="user", content="Draft claim."),),
            principal_id="prin_pros",
            call_tag="draft",
        )
    assert exc_info.value.schema_name == "_ClaimDraft"
    assert exc_info.value.attempts == 3
    assert any("confidence" in err for err in exc_info.value.errors)
