"""OpenAI-compatible model provider capability probe (TASK-AUD-007).

Reads credentials strictly from environment variables (never CLI flags, never
logged, never written to output). Records every capability as ``yes``,
``partial``, ``no``, or ``unknown`` with concrete evidence and failure details.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

CapabilityStatus = Literal["yes", "partial", "no", "unknown"]

# Minimal valid 32x32 PNG (gray) for vision capability probes (some providers require >=32px).
_TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAAJklEQVR42u3NMQ0AAAwDoMqu/"
    "KrYsQQMkB6LQCAQCAQCgUAg+BIMC8SgTOkTvY4AAAAASUVORK5CYII="
)


@dataclass(frozen=True)
class ProviderTarget:
    """One OpenAI-compatible provider endpoint to probe."""

    profile_id: str
    provider: str
    base_url: str
    model: str
    api_key_env: str | None = None


@dataclass(frozen=True)
class CapabilityResult:
    """Measured outcome of a single capability probe."""

    status: CapabilityStatus
    http_status: int | None = None
    latency_ms: int | None = None
    evidence: str = ""
    error: str | None = None


@dataclass(frozen=True)
class ProviderProbeReport:
    """Aggregated probe result for one provider target."""

    profile_id: str
    provider: str
    model: str
    base_url: str
    configured: bool
    skipped_reason: str | None = None
    capabilities: dict[str, CapabilityResult] = field(default_factory=dict)
    rate_limit_headers: dict[str, str] = field(default_factory=dict)


def _redact(text: str, secret: str | None) -> str:
    if secret and secret in text:
        return text.replace(secret, "***REDACTED***")
    return text


def _extract_rate_limit_headers(headers: Any) -> dict[str, str]:
    found: dict[str, str] = {}
    if headers is None:
        return found
    for key, value in headers.items():
        lowered = key.lower()
        if lowered.startswith("x-ratelimit-") or lowered == "retry-after":
            found[lowered] = str(value)
    return found


def _post_chat_completions(
    *,
    base_url: str,
    api_key: str | None,
    payload: dict[str, Any],
    timeout_seconds: float,
) -> tuple[int, dict[str, Any] | None, dict[str, str], int, str | None]:
    url = base_url.rstrip("/") + "/chat/completions"
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": "yourguilty-probe/1.0"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as resp:
            latency_ms = int((time.perf_counter() - started) * 1000)
            raw = resp.read().decode("utf-8", errors="replace")
            rl_headers = _extract_rate_limit_headers(resp.headers)
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, None, rl_headers, latency_ms, "non-JSON response body"
            return resp.status, parsed, rl_headers, latency_ms, None
    except urllib.error.HTTPError as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        raw_err = exc.read().decode("utf-8", errors="replace")[:300]
        rl_headers = _extract_rate_limit_headers(exc.headers)
        return exc.code, None, rl_headers, latency_ms, _redact(raw_err, api_key)
    except Exception as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return 0, None, {}, latency_ms, _redact(str(exc), api_key)


def _message_content(data: dict[str, Any] | None) -> str:
    if not isinstance(data, dict):
        return ""
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    msg = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
    content = msg.get("content")
    return content if isinstance(content, str) else ""


def _tool_calls(data: dict[str, Any] | None) -> list[Any]:
    if not isinstance(data, dict):
        return []
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return []
    msg = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
    calls = msg.get("tool_calls")
    return calls if isinstance(calls, list) else []


def probe_target(
    target: ProviderTarget,
    *,
    env: dict[str, str] | None = None,
    timeout_seconds: float = 15.0,
) -> ProviderProbeReport:
    """Probe JSON mode, native schema, tool calls, and vision for one target."""
    source_env = os.environ if env is None else env
    api_key: str | None = None
    if target.api_key_env is not None:
        raw_key = source_env.get(target.api_key_env, "").strip()
        if not raw_key:
            return ProviderProbeReport(
                profile_id=target.profile_id,
                provider=target.provider,
                model=target.model,
                base_url=target.base_url,
                configured=False,
                skipped_reason=f"missing env var {target.api_key_env}",
                capabilities={
                    name: CapabilityResult(status="unknown", evidence="not probed (missing key)")
                    for name in ("json_mode", "native_schema", "tools", "vision")
                },
            )
        api_key = raw_key

    rate_headers: dict[str, str] = {}
    capabilities: dict[str, CapabilityResult] = {}

    # 1. JSON mode
    code, data, rl, lat, err = _post_chat_completions(
        base_url=target.base_url,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
        payload={
            "model": target.model,
            "messages": [{"role": "user", "content": 'Return JSON: {"ok": true}'}],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        },
    )
    rate_headers.update(rl)
    if code == 200 and err is None:
        try:
            obj = json.loads(_message_content(data))
            if isinstance(obj, dict) and obj.get("ok") is True:
                capabilities["json_mode"] = CapabilityResult("yes", code, lat, "valid JSON object")
            else:
                capabilities["json_mode"] = CapabilityResult(
                    "partial", code, lat, "JSON returned without expected key"
                )
        except json.JSONDecodeError:
            capabilities["json_mode"] = CapabilityResult(
                "no", code, lat, error="response content was not valid JSON"
            )
    else:
        capabilities["json_mode"] = CapabilityResult("no", code or None, lat, error=err)

    # 2. Native JSON schema
    schema = {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}},
        "required": ["ok"],
        "additionalProperties": False,
    }
    code, data, rl, lat, err = _post_chat_completions(
        base_url=target.base_url,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
        payload={
            "model": target.model,
            "messages": [{"role": "user", "content": "Return ok=true"}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "probe_ok", "strict": True, "schema": schema},
            },
            "temperature": 0,
        },
    )
    rate_headers.update(rl)
    if code == 200 and err is None:
        try:
            obj = json.loads(_message_content(data))
            if isinstance(obj, dict) and obj == {"ok": True}:
                capabilities["native_schema"] = CapabilityResult(
                    "yes", code, lat, "strict schema satisfied"
                )
            else:
                capabilities["native_schema"] = CapabilityResult(
                    "partial", code, lat, "200 OK but content deviated from strict schema"
                )
        except json.JSONDecodeError:
            capabilities["native_schema"] = CapabilityResult(
                "no", code, lat, error="response content was not valid JSON"
            )
    else:
        capabilities["native_schema"] = CapabilityResult("no", code or None, lat, error=err)

    # 3. Tool calls
    code, data, rl, lat, err = _post_chat_completions(
        base_url=target.base_url,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
        payload={
            "model": target.model,
            "messages": [{"role": "user", "content": "Call ping tool with value hello."}],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "ping",
                        "description": "Echo probe",
                        "parameters": {
                            "type": "object",
                            "properties": {"value": {"type": "string"}},
                            "required": ["value"],
                        },
                    },
                }
            ],
            "tool_choice": "auto",
            "temperature": 0,
        },
    )
    rate_headers.update(rl)
    if code == 200 and err is None:
        calls = _tool_calls(data)
        if calls:
            capabilities["tools"] = CapabilityResult(
                "yes", code, lat, f"returned {len(calls)} tool call(s)"
            )
        else:
            capabilities["tools"] = CapabilityResult(
                "partial", code, lat, "endpoint accepted tools but returned no tool_calls"
            )
    else:
        capabilities["tools"] = CapabilityResult("no", code or None, lat, error=err)

    # 4. Vision (data URI PNG)
    base64.b64decode(_TINY_PNG_B64)  # sanity check constant is valid base64
    code, data, rl, lat, err = _post_chat_completions(
        base_url=target.base_url,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
        payload={
            "model": target.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Reply with one word: ok"},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{_TINY_PNG_B64}"},
                        },
                    ],
                }
            ],
            "temperature": 0,
        },
    )
    rate_headers.update(rl)
    if code == 200 and err is None and _message_content(data):
        capabilities["vision"] = CapabilityResult("yes", code, lat, "image_url accepted")
    elif code == 200 and err is None:
        capabilities["vision"] = CapabilityResult("partial", code, lat, "200 OK with empty text")
    else:
        capabilities["vision"] = CapabilityResult("no", code or None, lat, error=err)

    return ProviderProbeReport(
        profile_id=target.profile_id,
        provider=target.provider,
        model=target.model,
        base_url=target.base_url,
        configured=True,
        capabilities=capabilities,
        rate_limit_headers=rate_headers,
    )


def default_targets() -> tuple[ProviderTarget, ...]:
    """Default targets matching config/models.yaml (endpoints UNVERIFIED until probed)."""
    local_url = os.environ.get("LOCAL_LLM_BASE_URL", "").strip()
    targets: list[ProviderTarget] = [
        ProviderTarget(
            profile_id="groq-main",
            provider="groq",
            base_url=os.environ.get("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
            model=os.environ.get("GROQ_MODEL", "UNVERIFIED"),
            api_key_env="GROQ_API_KEY",
        ),
        ProviderTarget(
            profile_id="xai-main",
            provider="xai",
            base_url=os.environ.get("XAI_BASE_URL", "https://api.x.ai/v1"),
            model=os.environ.get("XAI_MODEL", "UNVERIFIED"),
            api_key_env="XAI_API_KEY",
        ),
    ]
    if local_url:
        targets.append(
            ProviderTarget(
                profile_id="local-llama",
                provider="local",
                base_url=local_url,
                model=os.environ.get("LOCAL_LLM_MODEL", "UNVERIFIED"),
                api_key_env=None,
            )
        )
    return tuple(targets)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe OpenAI-compatible model providers.")
    parser.add_argument("--output", help="Optional JSON report path.")
    parser.add_argument("--timeout", type=float, default=15.0)
    args = parser.parse_args(argv)

    reports = [asdict(probe_target(t, timeout_seconds=args.timeout)) for t in default_targets()]
    rendered = json.dumps({"reports": reports}, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
