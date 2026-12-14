"""Tests for structured JSON logging, secret redaction, and correlation IDs."""

from __future__ import annotations

import io
import json
import logging

from fastapi.testclient import TestClient

from yourguilty.api.app import create_app
from yourguilty.core.config import AppSettings
from yourguilty.core.logging import (
    CORRELATION_HEADER,
    REDACTED_VALUE,
    JsonLogFormatter,
    RedactingFilter,
    bind_log_context,
    collect_secret_literals,
    configure_logging,
)


def _make_settings() -> AppSettings:
    """Build deterministic AppSettings with sample secrets for redaction tests."""
    return AppSettings(
        _env_file=None,
        environment="test",
        log_level="INFO",
        database_url="postgresql://app:db_secret_pw@localhost:5432/yourguilty",  # type: ignore[arg-type]
        qdrant_url="http://localhost:6333",
        groq_api_key="gsk_sample_secret_key_1234567890",  # type: ignore[arg-type]
        xai_api_key="xai-sample_secret_key_1234567890",  # type: ignore[arg-type]
        hf_token="hf_sample_secret_token_1234567890",  # type: ignore[arg-type]
    )


def test_redacting_filter_scrubs_secrets_and_private_fields() -> None:
    """Literal secrets, DSN passwords, bearer tokens, and private keys must be redacted."""
    settings = _make_settings()
    stream = io.StringIO()
    logger = logging.getLogger("yourguilty.test.redact")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.handlers.clear()

    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter())
    handler.addFilter(RedactingFilter(collect_secret_literals(settings)))
    logger.addHandler(handler)

    with bind_log_context(
        correlation_id="corr-123",
        trial_id="trial_001",
        principal_id="prosecutor",
    ):
        logger.info(
            "Provider failed with Bearer abcdefghijklmnop and db=%s",
            settings.database_url.get_secret_value(),
            extra={
                "api_key": "raw_api_key_value",
                "private_prompt": "secret prosecutor prompt text",
                "nested": {
                    "groq_api_key": settings.groq_api_key.get_secret_value(),  # type: ignore[union-attr]
                    "safe_field": "visible_value",
                    "dsn_text": "postgresql+psycopg://truth_rw:hidden_pw@db:5432/yg",
                },
            },
        )

    raw_output = stream.getvalue()
    assert "db_secret_pw" not in raw_output
    assert "gsk_sample_secret_key_1234567890" not in raw_output
    assert "abcdefghijklmnop" not in raw_output
    assert "raw_api_key_value" not in raw_output
    assert "secret prosecutor prompt text" not in raw_output
    assert "hidden_pw" not in raw_output

    parsed = json.loads(raw_output.strip())
    assert parsed["correlation_id"] == "corr-123"
    assert parsed["trial_id"] == "trial_001"
    assert parsed["principal_id"] == "prosecutor"
    assert parsed["extra"]["api_key"] == REDACTED_VALUE
    assert parsed["extra"]["private_prompt"] == REDACTED_VALUE
    assert parsed["extra"]["nested"]["groq_api_key"] == REDACTED_VALUE
    assert parsed["extra"]["nested"]["safe_field"] == "visible_value"
    assert REDACTED_VALUE in parsed["extra"]["nested"]["dsn_text"]


def test_correlation_middleware_emits_correlation_id_in_logs_and_headers() -> None:
    """Every HTTP request log must carry correlation_id and echo X-Correlation-ID."""
    settings = _make_settings()
    app = create_app(settings=settings)

    root_logger = configure_logging(level="INFO", settings=settings)
    stream = io.StringIO()
    root_logger.handlers[0].setStream(stream)  # type: ignore[attr-defined]

    client = TestClient(app)
    resp_auto = client.get("/health")
    assert resp_auto.status_code == 200
    generated_cid = resp_auto.headers.get(CORRELATION_HEADER)
    assert generated_cid and len(generated_cid) == 32

    resp_custom = client.get(
        "/api/v1/health",
        headers={
            CORRELATION_HEADER: "req-custom-99",
            "X-Trial-ID": "trial_42",
            "X-Principal-ID": "spectator",
        },
    )
    assert resp_custom.status_code == 200
    assert resp_custom.headers.get(CORRELATION_HEADER) == "req-custom-99"

    lines = [json.loads(line) for line in stream.getvalue().strip().splitlines()]
    assert len(lines) == 2
    assert lines[0]["correlation_id"] == generated_cid
    assert lines[0]["extra"]["path"] == "/health"
    assert lines[1]["correlation_id"] == "req-custom-99"
    assert lines[1]["trial_id"] == "trial_42"
    assert lines[1]["principal_id"] == "spectator"
    assert lines[1]["extra"]["status_code"] == 200
