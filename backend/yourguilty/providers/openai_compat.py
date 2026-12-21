"""OpenAI-compatible chat completions adapter (HAR-003).

Serves Groq, xAI, and local ``llama-server`` endpoints using one config-driven
implementation of ``StructuredGenerator``. Zero external SDK dependencies:
uses stdlib ``urllib.request``. Secrets stay server-side and are redacted from
every error message.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from yourguilty.providers.interface import (
    GenerationRequest,
    GenerationResult,
    ProviderContentFilterError,
    ProviderError,
    ProviderRateLimitError,
    ProviderSchemaError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    StructuredMode,
    Usage,
)
from yourguilty.providers.registry import ModelProfile

_DEFAULT_USER_AGENT = "yourguilty-client/1.0"


class ProviderQuirks(BaseModel):
    """Config-driven endpoint quirks without hardcoding provider branches."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    user_agent: str = _DEFAULT_USER_AGENT
    extra_headers: dict[str, str] = Field(default_factory=dict)
    supports_strict_schema_flag: bool = True
    omit_temperature_when_zero: bool = False
    schema_name: str = "response_schema"


def _redact(text: str, secret: str | None) -> str:
    if secret and secret in text:
        return text.replace(secret, "***REDACTED***")
    return text


def _select_structured_mode(
    profile: ModelProfile,
    req: GenerationRequest,
) -> StructuredMode:
    if req.response_schema is None:
        return "prompted"
    if profile.structured.native_schema == "yes":
        return "native_schema"
    if profile.structured.json_mode == "yes":
        return "json_mode"
    return "prompted"


def _format_messages(
    req: GenerationRequest,
    *,
    mode: StructuredMode,
) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    for idx, msg in enumerate(req.messages):
        item: dict[str, Any] = {"role": msg.role, "content": msg.content}
        if msg.name is not None:
            item["name"] = msg.name
        if msg.tool_call_id is not None:
            item["tool_call_id"] = msg.tool_call_id
        # Attach images to the last user message when present.
        if req.images and msg.role == "user" and idx == len(req.messages) - 1:
            parts: list[dict[str, Any]] = [{"type": "text", "text": msg.content}]
            for image in req.images:
                parts.append({"type": "image_url", "image_url": {"url": image.uri}})
            item["content"] = parts
        messages.append(item)

    if req.response_schema is not None and mode in {"json_mode", "prompted"}:
        schema_json = json.dumps(req.response_schema, sort_keys=True)
        messages.insert(
            0,
            {
                "role": "system",
                "content": (
                    "Respond with a single valid JSON object matching this schema "
                    f"(no markdown fences, no prose): {schema_json}"
                ),
            },
        )
    return messages


def _extract_json_object(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            stripped = "\n".join(lines[1:-1]).strip()
    try:
        parsed = json.loads(stripped)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(stripped[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _parse_retry_after(headers: Any) -> float | None:
    if headers is None:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if not raw:
        return None
    try:
        value = float(str(raw).strip())
        return value if value >= 0 else None
    except ValueError:
        return None


class OpenAICompatProvider:
    """Config-driven ``StructuredGenerator`` for OpenAI-compatible HTTP endpoints."""

    def __init__(
        self,
        profile: ModelProfile,
        *,
        api_key: str | None = None,
        quirks: ProviderQuirks | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        if not profile.base_url:
            raise ProviderUnavailableError(
                f"Model profile '{profile.id}' has no base_url configured",
                provider=profile.provider,
            )
        if not profile.is_configured:
            raise ProviderUnavailableError(
                f"Model profile '{profile.id}' has no model configured",
                provider=profile.provider,
            )
        self._profile = profile
        self._api_key = api_key
        self._quirks = quirks or ProviderQuirks()
        self._default_timeout = timeout_seconds

    @property
    def profile(self) -> ModelProfile:
        return self._profile

    def _resolve_api_key(self) -> str | None:
        if self._api_key is not None:
            return self._api_key
        if self._profile.api_key_env:
            value = os.environ.get(self._profile.api_key_env, "").strip()
            if not value:
                raise ProviderUnavailableError(
                    f"Missing required environment variable '{self._profile.api_key_env}' "
                    f"for profile '{self._profile.id}'",
                    provider=self._profile.provider,
                )
            return value
        return None

    def _build_payload(self, req: GenerationRequest, mode: StructuredMode) -> dict[str, Any]:
        if req.images and self._profile.vision != "yes":
            raise ProviderError(
                f"Profile '{self._profile.id}' does not have confirmed vision support "
                f"(vision={self._profile.vision!r})",
                provider=self._profile.provider,
                retryable=False,
            )

        payload: dict[str, Any] = {
            "model": self._profile.model,
            "messages": _format_messages(req, mode=mode),
            "max_tokens": req.params.max_tokens,
        }
        if not (self._quirks.omit_temperature_when_zero and req.params.temperature == 0.0):
            payload["temperature"] = req.params.temperature
        if req.params.top_p is not None:
            payload["top_p"] = req.params.top_p
        if req.params.seed is not None:
            payload["seed"] = req.params.seed

        if req.tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.parameters,
                    },
                }
                for tool in req.tools
            ]
            payload["tool_choice"] = "auto"

        if req.response_schema is not None:
            if mode == "native_schema":
                spec: dict[str, Any] = {
                    "name": self._quirks.schema_name,
                    "schema": req.response_schema,
                }
                if self._quirks.supports_strict_schema_flag:
                    spec["strict"] = True
                payload["response_format"] = {"type": "json_schema", "json_schema": spec}
            elif mode == "json_mode":
                payload["response_format"] = {"type": "json_object"}
        return payload

    def generate(self, req: GenerationRequest) -> GenerationResult:
        """Execute a chat completion request and normalize result, usage, and errors."""
        if req.local_only and not self._profile.is_local:
            raise ProviderUnavailableError(
                f"Request requires local_only execution; profile '{self._profile.id}' is external",
                provider=self._profile.provider,
            )

        api_key = self._resolve_api_key()
        mode = _select_structured_mode(self._profile, req)
        payload = self._build_payload(req, mode)

        url = self._profile.base_url.rstrip("/") + "/chat/completions"  # type: ignore[union-attr]
        headers = {
            "Content-Type": "application/json",
            "User-Agent": self._quirks.user_agent,
            **self._quirks.extra_headers,
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        timeout = self._default_timeout or req.budget.timeout_seconds
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            err_body = _redact(exc.read().decode("utf-8", errors="replace")[:500], api_key)
            if exc.code == 429:
                raise ProviderRateLimitError(
                    f"Rate limited by '{self._profile.provider}' (HTTP 429): {err_body}",
                    provider=self._profile.provider,
                    retry_after_seconds=_parse_retry_after(exc.headers),
                ) from exc
            if exc.code >= 500:
                raise ProviderUnavailableError(
                    f"Provider '{self._profile.provider}' unavailable "
                    f"(HTTP {exc.code}): {err_body}",
                    provider=self._profile.provider,
                ) from exc
            raise ProviderError(
                f"Provider '{self._profile.provider}' returned HTTP {exc.code}: {err_body}",
                provider=self._profile.provider,
                retryable=False,
            ) from exc
        except TimeoutError as exc:
            raise ProviderTimeoutError(
                f"Request to '{self._profile.provider}' timed out after {timeout}s",
                provider=self._profile.provider,
            ) from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise ProviderTimeoutError(
                    f"Request to '{self._profile.provider}' timed out after {timeout}s",
                    provider=self._profile.provider,
                ) from exc
            raise ProviderUnavailableError(
                _redact(
                    f"Cannot reach provider '{self._profile.provider}': {exc.reason}",
                    api_key,
                ),
                provider=self._profile.provider,
            ) from exc

        latency_ms = max(int((time.perf_counter() - started) * 1000), 0)
        try:
            data = json.loads(raw_body)
        except json.JSONDecodeError as exc:
            raise ProviderSchemaError(
                f"Provider '{self._profile.provider}' returned non-JSON envelope",
                provider=self._profile.provider,
            ) from exc

        choices = data.get("choices") or []
        if not choices or not isinstance(choices[0], dict):
            raise ProviderSchemaError(
                f"Provider '{self._profile.provider}' returned no choices",
                provider=self._profile.provider,
            )
        choice = choices[0]
        if choice.get("finish_reason") == "content_filter":
            raise ProviderContentFilterError(
                f"Provider '{self._profile.provider}' blocked output (content_filter)",
                provider=self._profile.provider,
            )

        message = choice.get("message") or {}
        text = message.get("content") if isinstance(message.get("content"), str) else None
        raw_calls = message.get("tool_calls")
        tool_calls = tuple(c for c in raw_calls if isinstance(c, dict)) if isinstance(
            raw_calls, list
        ) else ()

        parsed: dict[str, Any] | None = None
        if req.response_schema is not None:
            if not text:
                raise ProviderSchemaError(
                    f"Expected JSON content in mode '{mode}', got empty response",
                    provider=self._profile.provider,
                )
            parsed = _extract_json_object(text)
            if parsed is None:
                raise ProviderSchemaError(
                    f"Failed to parse JSON object from '{self._profile.provider}' response",
                    provider=self._profile.provider,
                )

        raw_usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        usage = Usage(
            tokens_in=max(int(raw_usage.get("prompt_tokens") or 0), 0),
            tokens_out=max(int(raw_usage.get("completion_tokens") or 0), 0),
        )
        raw_ref = str(data.get("id") or "")
        return GenerationResult(
            parsed=parsed,
            text=text,
            tool_calls=tool_calls,
            usage=usage,
            latency_ms=latency_ms,
            provider=self._profile.provider,
            model=str(self._profile.model),
            raw_ref=raw_ref,
            structured_mode=mode,
        )


__all__ = ["OpenAICompatProvider", "ProviderQuirks"]
