"""Mock-server tests for OpenAICompatProvider (HAR-003)."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from yourguilty.providers import (
    GenerationRequest,
    ImageRef,
    Message,
    ModelProfile,
    OpenAICompatProvider,
    ProviderContentFilterError,
    ProviderError,
    ProviderQuirks,
    ProviderRateLimitError,
    ProviderSchemaError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    StructuredCapabilities,
    StructuredGenerator,
    ToolSpec,
)

SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
    "additionalProperties": False,
}


def _serve(handler_cls: type[BaseHTTPRequestHandler]):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/v1"


def _profile(
    base_url: str,
    *,
    provider: str = "groq",
    native_schema: str = "yes",
    json_mode: str = "yes",
    vision: str = "no",
) -> ModelProfile:
    return ModelProfile(
        id="test-profile",
        provider=provider,
        base_url=base_url,
        model="test-model",
        api_key_env="TEST_API_KEY",
        structured=StructuredCapabilities(
            native_schema=native_schema,  # type: ignore[arg-type]
            json_mode=json_mode,  # type: ignore[arg-type]
        ),
        tools="yes",
        vision=vision,  # type: ignore[arg-type]
    )


def _request(**kwargs: Any) -> GenerationRequest:
    defaults: dict[str, Any] = {
        "messages": (Message(role="user", content="State the fact."),),
        "principal_id": "prin_pros",
        "call_tag": "unit_test",
    }
    defaults.update(kwargs)
    return GenerationRequest(**defaults)


@pytest.mark.parametrize(
    ("native_schema", "json_mode", "expected_mode", "expected_rf_type"),
    [
        ("yes", "yes", "native_schema", "json_schema"),
        ("no", "yes", "json_mode", "json_object"),
        ("no", "no", "prompted", None),
    ],
)
def test_structured_modes_and_usage_normalization(
    native_schema: str,
    json_mode: str,
    expected_mode: str,
    expected_rf_type: str | None,
) -> None:
    seen: list[dict[str, Any]] = []
    seen_ua: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _fmt: str, *_args: Any) -> None:
            return None

        def do_POST(self) -> None:
            seen_ua.append(self.headers.get("User-Agent", ""))
            length = int(self.headers.get("Content-Length", "0"))
            seen.append(json.loads(self.rfile.read(length).decode("utf-8")))
            resp = {
                "id": "chatcmpl_123",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": '{"answer": "verified"}',
                        },
                    }
                ],
                "usage": {"prompt_tokens": 21, "completion_tokens": 7},
            }
            body = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server, base_url = _serve(Handler)
    try:
        adapter = OpenAICompatProvider(
            _profile(base_url, native_schema=native_schema, json_mode=json_mode),
            api_key="dummy-key",
            quirks=ProviderQuirks(user_agent="yg-test/1.0"),
        )
        assert isinstance(adapter, StructuredGenerator)
        result = adapter.generate(_request(response_schema=SCHEMA))
        assert result.structured_mode == expected_mode
        assert result.parsed == {"answer": "verified"}
        assert result.usage.tokens_in == 21
        assert result.usage.tokens_out == 7
        assert result.raw_ref == "chatcmpl_123"
        assert seen_ua == ["yg-test/1.0"]

        rf = seen[0].get("response_format")
        if expected_rf_type is None:
            assert rf is None
        else:
            assert rf["type"] == expected_rf_type
    finally:
        server.shutdown()
        server.server_close()


def test_tool_calls_vision_guard_and_local_only_block() -> None:
    class ToolHandler(BaseHTTPRequestHandler):
        def log_message(self, _fmt: str, *_args: Any) -> None:
            return None

        def do_POST(self) -> None:
            _ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            resp = {
                "id": "chatcmpl_tool",
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {"id": "tc_1", "type": "function", "function": {"name": "search"}}
                            ],
                        },
                    }
                ],
            }
            body = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server, base_url = _serve(ToolHandler)
    try:
        adapter = OpenAICompatProvider(_profile(base_url, vision="no"), api_key="k")
        res = adapter.generate(_request(tools=(ToolSpec(name="search", parameters={}),)))
        assert len(res.tool_calls) == 1
        assert res.tool_calls[0]["id"] == "tc_1"

        with pytest.raises(ProviderError, match="vision"):
            adapter.generate(_request(images=(ImageRef(uri="data:image/png;base64,AA=="),)))

        with pytest.raises(ProviderUnavailableError, match="local_only"):
            adapter.generate(_request(local_only=True))
    finally:
        server.shutdown()
        server.server_close()


def test_error_mapping_and_secret_redaction() -> None:
    sentinel = "sk-TOP-SECRET-KEY-999"
    behavior = {"mode": "429"}

    class ErrorHandler(BaseHTTPRequestHandler):
        def log_message(self, _fmt: str, *_args: Any) -> None:
            return None

        def do_POST(self) -> None:
            _ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            mode = behavior["mode"]
            if mode == "429":
                body = f"quota exceeded {sentinel}".encode()
                self.send_response(429)
                self.send_header("Retry-After", "2.5")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif mode == "503":
                body = f"down {sentinel}".encode()
                self.send_response(503)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif mode == "filter":
                body = json.dumps(
                    {
                        "choices": [
                            {"finish_reason": "content_filter", "message": {"content": ""}}
                        ]
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif mode == "bad_json":
                body = json.dumps(
                    {"choices": [{"finish_reason": "stop", "message": {"content": "not json"}}]}
                ).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif mode == "slow":
                time.sleep(0.4)

    server, base_url = _serve(ErrorHandler)
    try:
        adapter = OpenAICompatProvider(_profile(base_url), api_key=sentinel, timeout_seconds=0.15)

        behavior["mode"] = "429"
        with pytest.raises(ProviderRateLimitError) as exc429:
            adapter.generate(_request())
        assert exc429.value.retry_after_seconds == pytest.approx(2.5)
        assert sentinel not in str(exc429.value)
        assert "***REDACTED***" in str(exc429.value)

        behavior["mode"] = "503"
        with pytest.raises(ProviderUnavailableError) as exc503:
            adapter.generate(_request())
        assert sentinel not in str(exc503.value)

        behavior["mode"] = "filter"
        with pytest.raises(ProviderContentFilterError):
            adapter.generate(_request())

        behavior["mode"] = "bad_json"
        with pytest.raises(ProviderSchemaError):
            adapter.generate(_request(response_schema=SCHEMA))

        behavior["mode"] = "slow"
        with pytest.raises(ProviderTimeoutError):
            adapter.generate(_request())
    finally:
        server.shutdown()
        server.server_close()
