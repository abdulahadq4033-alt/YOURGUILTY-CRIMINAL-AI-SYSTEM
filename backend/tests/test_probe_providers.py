"""Mock-server tests for scripts/probe_providers.py (TASK-AUD-007)."""

from __future__ import annotations

import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "probe_providers.py"


def _load_probe_module():
    spec = importlib.util.spec_from_file_location("probe_providers", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    import sys

    sys.modules["probe_providers"] = module
    spec.loader.exec_module(module)
    return module


def _start_mock_server(handler_cls: type[BaseHTTPRequestHandler]):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/v1"


def test_probe_full_capability_mock_server() -> None:
    mod = _load_probe_module()

    class FullHandler(BaseHTTPRequestHandler):
        def log_message(self, _fmt: str, *_args: Any) -> None:
            return None

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if "tools" in payload:
                resp = {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {"name": "ping"},
                                    }
                                ],
                            }
                        }
                    ]
                }
            elif isinstance(payload["messages"][0]["content"], list):
                resp = {"choices": [{"message": {"role": "assistant", "content": "ok"}}]}
            else:
                resp = {"choices": [{"message": {"role": "assistant", "content": '{"ok": true}'}}]}

            body = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("x-ratelimit-remaining-requests", "99")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server, base_url = _start_mock_server(FullHandler)
    try:
        report = mod.probe_target(
            mod.ProviderTarget(
                profile_id="mock-full",
                provider="mock",
                base_url=base_url,
                model="mock-model-1",
                api_key_env="MOCK_KEY",
            ),
            env={"MOCK_KEY": "super-secret-mock-key"},
        )
        assert report.configured is True
        assert report.capabilities["json_mode"].status == "yes"
        assert report.capabilities["native_schema"].status == "yes"
        assert report.capabilities["tools"].status == "yes"
        assert report.capabilities["vision"].status == "yes"
        assert report.rate_limit_headers["x-ratelimit-remaining-requests"] == "99"
    finally:
        server.shutdown()
        server.server_close()


def test_probe_records_failures_and_redacts_secrets() -> None:
    mod = _load_probe_module()
    sentinel = "sk-NEVER-LEAK-THIS-987654"

    class PartialHandler(BaseHTTPRequestHandler):
        def log_message(self, _fmt: str, *_args: Any) -> None:
            return None

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            rf_type = (payload.get("response_format") or {}).get("type")
            if rf_type == "json_schema" or isinstance(payload["messages"][0]["content"], list):
                body = f"unsupported feature; echoed key={sentinel}".encode()
                self.send_response(400)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            resp = {"choices": [{"message": {"role": "assistant", "content": '{"ok": true}'}}]}
            body = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server, base_url = _start_mock_server(PartialHandler)
    try:
        report = mod.probe_target(
            mod.ProviderTarget(
                profile_id="mock-partial",
                provider="mock",
                base_url=base_url,
                model="mock-partial-1",
                api_key_env="MOCK_KEY",
            ),
            env={"MOCK_KEY": sentinel},
        )
        assert report.capabilities["json_mode"].status == "yes"
        assert report.capabilities["native_schema"].status == "no"
        assert report.capabilities["vision"].status == "no"
        assert report.capabilities["tools"].status == "partial"
        assert sentinel not in repr(report)
        assert "***REDACTED***" in (report.capabilities["native_schema"].error or "")
    finally:
        server.shutdown()
        server.server_close()


def test_probe_skips_missing_env_key_cleanly() -> None:
    mod = _load_probe_module()
    report = mod.probe_target(
        mod.ProviderTarget(
            profile_id="groq-main",
            provider="groq",
            base_url="https://api.groq.com/openai/v1",
            model="UNVERIFIED",
            api_key_env="GROQ_API_KEY",
        ),
        env={},
    )
    assert report.configured is False
    assert report.skipped_reason == "missing env var GROQ_API_KEY"
    assert all(cap.status == "unknown" for cap in report.capabilities.values())
